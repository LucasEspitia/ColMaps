"""Build final audit deliverables from the archived samples and targeted probes."""

from collections import Counter
import csv
import json
import math
from pathlib import Path
from statistics import mean, median, stdev

from .audit import HTTP, QUERY, SQL
from .config import REGIONS, load

LABELS = dict(zip(REGIONS, ("Bogot\u00e1", "Medell\u00edn", "Cartagena", "Villa de Leyva", "Leticia"), strict=True))


def csv_rows(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def stats(values):
    return dict(n=len(values), median_ms=median(values), mean_ms=mean(values),
                sample_sd_ms=stdev(values) if len(values) > 1 else None,
                p95_ms=sorted(values)[math.ceil(len(values) * 0.95) - 1])


def plan_nodes(node):
    yield node
    for child in node.get("Plans", []):
        yield from plan_nodes(child)


def describe_plans(rows, relation):
    nodes = [n for row in rows for n in plan_nodes(row["explain"]["Plan"]) if n.get("Relation Name") == relation]
    if not nodes:
        return None
    return {
        "nodes": dict(Counter(("Parallel " if n.get("Parallel Aware") else "") + n["Node Type"] for n in nodes)),
        "indexes": sorted({n["Index Name"] for row in rows for n in plan_nodes(row["explain"]["Plan"])
                           if "Index Name" in n}),
        "median_rows_examined_estimate": median(
            (n["Actual Rows"] + n.get("Rows Removed by Filter", 0)) * n["Actual Loops"] for n in nodes),
        "median_shared_hits": median(n["Shared Hit Blocks"] for n in nodes),
        "median_shared_reads": median(n["Shared Read Blocks"] for n in nodes),
    }


def baseline():
    measurements = {}
    plans = load(SQL.parent / "plans.json")
    key = lambda row: tuple(str(row[field]) for field in ("window", "workload", "dataset", "sample"))
    plan_times = {key(row): row["explain"]["Execution Time"] for row in plans}
    for mode, source in (("sql", SQL), ("http", HTTP)):
        metadata = load(source)
        rows = csv_rows(source.parent / "samples.csv")
        assert metadata["status"] == "complete" and metadata["repetitions"] == 30 and metadata["warmups"] == 5
        assert metadata["windows"] == REGIONS
        assert len(rows) == (900 if mode == "sql" else 600) and len({key(row) for row in rows}) == len(rows)
        groups = []
        for city, task in dict.fromkeys((r["window"], r["workload"]) for r in rows):
            case = {"window": city, "workload": task}
            for variant in ("raw", "filtered"):
                subset = [r for r in rows if (r["window"], r["workload"], r["dataset"]) == (city, task, variant)]
                assert len(subset) == 30 and Counter(r["position"] for r in subset) == {"1": 15, "2": 15}
                data = stats([float(r["latency_ms"]) for r in subset])
                data["record_counts"] = sorted({int(r["record_count"]) for r in subset})
                if mode == "http":
                    data["body_bytes"] = sorted({int(r["response_bytes"]) for r in subset})
                    data["status_codes"] = dict(Counter(r["status"] for r in subset))
                    data["body_sha256"] = sorted({r["body_sha256"] for r in subset})
                else:
                    selected = [p for p in plans if (p["window"], p["workload"], p["dataset"]) == (city, task, variant)]
                    relation = "osm_features" if task == "detail_join" else "pois"
                    data["plan"] = describe_plans(selected, relation)
                    assert all(float(r["latency_ms"]) == plan_times[key(r)] for r in subset)
                case[variant] = data
            if mode == "http":
                matching = {(r["dataset"], r["sample"]): r for r in rows if (r["window"], r["workload"]) == (city, task)}
                case["exact_pairs"] = sum(matching["raw", str(i)]["body_sha256"] ==
                                          matching["filtered", str(i)]["body_sha256"] for i in range(1, 31))
                case["errors"] = sum(r["status"] != "200" for r in matching.values())
            groups.append(case)
        assert len(plans) == len(plan_times) == 900
        previous = load(source.parent / "summary.json")
        for item in previous:
            recomputed = next(x for x in groups if (x["window"], x["workload"]) ==
                              (item["window"], item["workload"]))[item["dataset"]]
            assert all(math.isclose(recomputed[name], item[name], abs_tol=1e-9)
                       for name in ("median_ms", "mean_ms", "sample_sd_ms", "p95_ms"))
        measurements[mode] = groups
    return measurements


def followups(sql, headers, measurements):
    extra = []
    for phase, city, case in dict.fromkeys((x["phase"],x["window"],x["workload"]) for x in sql["rows"]):
        item = dict(phase=phase, window=city, workload=case)
        for variant in ("raw", "filtered"):
            rows = [x for x in sql["rows"] if (x["phase"],x["window"],x["workload"],x["dataset"]) ==
                    (phase,city,case,variant)]
            item[variant] = stats([x["explain"]["Execution Time"] for x in rows])
            item[variant]["record_count"] = rows[0]["record_count"]
            item[variant]["plan"] = describe_plans(rows, "pois" if phase == "viewport" else "osm_features")
        extra.append(item)
    for case in measurements["http"]:
        probes = {x["dataset"]: x for x in headers["requests"]
                  if (x["window"],x["workload"]) == (case["window"],case["workload"])}
        for variant, probe in probes.items():
            case[variant]["header_probe"] = {k:probe[k] for k in ("type","encoding","status","bytes","sha256")}
            case[variant]["header_probe_matches_baseline_body"] = probe["sha256"] in case[variant]["body_sha256"]
    return extra


def tables(data):
    lines = ["# RQ2 final tables", "",
             "Times are milliseconds. SD is sample standard deviation. p95 uses nearest rank.", "",
             "## Original SQL benchmark", "",
             "| Region | Workload | Dataset | n | Rows or count | Median | Mean | SD | p95 |",
             "|---|---|---|---:|---:|---:|---:|---:|---:|"]
    stat = lambda x: " | ".join(f"{x[k]:.3f}" for k in ("median_ms","mean_ms","sample_sd_ms","p95_ms"))
    for row in data["baseline"]["sql"]:
        for dataset in ("raw","filtered"):
            x = row[dataset]
            lines.append(f"| {LABELS[row['window']]} | {row['workload']} | {dataset.upper()} | "
                         f"{x['n']} | {x['record_counts'][0]:,} | {stat(x)} |")
    lines += ["", "## Original HTTP benchmark", "",
              "All 300 pairs matched byte for byte. In the separate header probes, both endpoints "
              "returned application/json; charset=utf-8 and omitted Content-Encoding.", "",
              "| Region | Endpoint | Dataset | n | Records | Body (bytes) | HTTP 200 | Median | Mean | SD | p95 |",
              "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for row in data["baseline"]["http"]:
        for dataset in ("raw","filtered"):
            x = row[dataset]
            lines.append(f"| {LABELS[row['window']]} | {row['workload']} | {dataset.upper()} | "
                         f"{x['n']} | {x['record_counts'][0]} | {x['body_bytes'][0]:,} | "
                         f"{x['status_codes'].get('200',0)} | {stat(x)} |")
    lines += ["", "## Follow-up SQL", "",
              "Each dataset contributes five samples per cell. Counts are aggregate values for count-only cases.",
              "", "| Region | Phase | Workload | Rows or count | RAW median | FILTERED median |",
              "|---|---|---|---:|---:|---:|"]
    for row in data["followups"]:
        lines.append(f"| {LABELS[row['window']]} | {row['phase']} | {row['workload']} | "
                     f"{row['raw']['record_count']:,} | {row['raw']['median_ms']:.3f} | "
                     f"{row['filtered']['median_ms']:.3f} |")
    return "\n".join(lines) + "\n"


def main():
    import argparse

    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sql", type=Path)
    parser.add_argument("headers", type=Path)
    args=parser.parse_args()
    sql, headers = load(args.sql), load(args.headers)
    assert sql["status"] == headers["status"] == "complete" and sql["index_rollback_verified"]
    earlier=baseline()
    data = {"baseline": earlier, "followups": followups(sql, headers, earlier),
            "regions": REGIONS, "indexes": sql["indexes"], "index_definition": sql["index_definition"],
            "index_rollback_verified": sql["index_rollback_verified"],
            "artifacts": {"baseline_sql": SQL.relative_to(QUERY).as_posix(),
                          "baseline_http": HTTP.relative_to(QUERY).as_posix(),
                          "followup_sql": f"audit/{args.sql.name}", "headers": f"audit/{args.headers.name}"}}
    assert len(data["followups"]) == 30
    assert all(row["exact_pairs"] == 30 and row["errors"] == 0 for row in earlier["http"])
    (QUERY/"final-summary.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    (QUERY/"final-tables.md").write_text(tables(data), encoding="utf-8")


if __name__ == "__main__":
    main()
