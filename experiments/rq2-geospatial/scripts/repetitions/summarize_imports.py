"""Summarize a recorded RQ2 repetition series as JSON and Markdown."""

import argparse
from datetime import datetime
import json
from pathlib import Path
from statistics import mean, median, quantiles, stdev


METRICS = {
    "osm2pgsql_seconds": "osm2pgsql",
    "poi_generation_seconds": "POI generation",
    "total_seconds": "Import + POI generation",
}


def describe(values):
    return {
        "n": len(values), "mean": mean(values), "median": median(values),
        "minimum": min(values), "maximum": max(values),
        "sample_standard_deviation": stdev(values) if len(values) > 1 else None,
    }


def summarize(data):
    completed = [run for run in data["runs"] if run["status"] == "complete"]
    analysis = {}
    for metric in METRICS:
        by_dataset = {}
        for dataset in ("raw", "filtered"):
            runs = [run for run in completed if run["dataset"] == dataset]
            if not runs:
                continue
            values = [run[metric] for run in runs]
            summary = describe(values)
            summary["means_by_position"] = {
                position: mean(items)
                for position in (1, 2)
                if (items := [run[metric] for run in runs if run["position"] == position])
            }
            positions = summary["means_by_position"]
            if len(positions) == 2:
                summary["second_vs_first_percent"] = 100 * (positions[2] / positions[1] - 1)
            summary["potential_outlier_rounds"] = []
            if len(values) >= 4:
                q1, _, q3 = quantiles(values, n=4, method="inclusive")
                iqr = q3 - q1
                summary["potential_outlier_rounds"] = [
                    run["round"] for run in runs
                    if not q1 - 1.5 * iqr <= run[metric] <= q3 + 1.5 * iqr
                ]
            by_dataset[dataset] = summary
        if "raw" in by_dataset and "filtered" in by_dataset:
            raw, filtered = (by_dataset[v]["mean"] for v in ("raw", "filtered"))
            by_dataset["mean_reduction_percent"] = 100 * (raw - filtered) / raw
            by_dataset["mean_speedup"] = raw / filtered
        analysis[metric] = by_dataset
    return analysis


def standby_overlaps(runs, events):
    windows = []
    entered = None
    for event in events:
        if event["id"] in (42, 506):
            entered = datetime.fromisoformat(event["utc"])
        elif event["id"] in (107, 507) and entered is not None:
            windows.append((entered, datetime.fromisoformat(event["utc"])))
            entered = None
    affected = []
    for run in runs:
        if run["status"] != "complete":
            continue
        for stage, metric in (("import", "osm2pgsql_seconds"), ("poi", "poi_generation_seconds")):
            start = datetime.fromisoformat(run[f"{stage}_started_utc"])
            end = datetime.fromisoformat(run[f"{stage}_finished_utc"])
            if any(start < exit_time and end > entry for entry, exit_time in windows):
                affected.append({
                    "round": run["round"], "dataset": run["dataset"], "stage": stage,
                    "recorded_seconds": run[metric], "utc_window_seconds": (end - start).total_seconds(),
                })
    return affected


def markdown(data, analysis):
    mib = 1024**2
    lines = [
        f"# RQ2 repeated import benchmark with osm2pgsql {data['versions']['osm2pgsql']}",
        "",
        f"Series started {data['started_utc']} and ended {data.get('finished_utc', 'pending')} (UTC).",
        f"Status: **{data['status']}**. Docker project: `{data['project']}`.",
        "",
        "[Measurements](measurements.json) | [Statistics](summary.json) | "
        "[Reproduction instructions](../../../README.md)",
        "",
        "## Individual results",
        "",
        "| Round | Position | Input | osm2pgsql (s) | POI build (s) | Total (s) | "
        "OSM rows | OSM table / indexes (MiB) | POI rows | POI table / indexes (MiB) | Database (MiB) |",
        "|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for run in data["runs"]:
        if run["status"] != "complete":
            continue
        tables = {table["table_name"]: table for table in run["tables"]}
        osm, pois = tables["osm_features"], tables["pois"]
        db_size = f"{run['database_bytes']/mib:.2f}" if "database_bytes" in run else "n/a"
        lines.append(
            f"| {run['round']} | {run['position']} | {run['dataset']} | "
            f"{run['osm2pgsql_seconds']:.2f} | {run['poi_generation_seconds']:.2f} | "
            f"{run['total_seconds']:.2f} | {osm['row_count']:,} | "
            f"{osm['table_bytes']/mib:.2f} / {osm['index_bytes']/mib:.2f} | "
            f"{pois['row_count']:,} | {pois['table_bytes']/mib:.2f} / {pois['index_bytes']/mib:.2f} | {db_size} |"
        )
    lines += [
        "",
        "The prior Osmium filter pass took "
        f"**{data['prior_osmium_filter_seconds']:.2f} s**. Both PBFs were reused, "
        "so the repeated totals cover import and POI build only.",
        "",
        "## Summary statistics",
        "",
        "| Stage | Input | n | Mean (s) | Median (s) | Min (s) | Max (s) | Sample SD (s) |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for metric, label in METRICS.items():
        for dataset in ("raw", "filtered"):
            if dataset not in analysis[metric]:
                continue
            stats = analysis[metric][dataset]
            sd = stats["sample_standard_deviation"]
            sd_display = f"{sd:.2f}" if sd is not None else "n/a"
            lines.append(
                f"| {label} | {dataset} | {stats['n']} | {stats['mean']:.2f} | "
                f"{stats['median']:.2f} | {stats['minimum']:.2f} | {stats['maximum']:.2f} | {sd_display} |"
            )
    lines += [
        "",
        "Reductions and speedups use arithmetic means. The percentage is (raw mean minus "
        "filtered mean) divided by raw mean. Speedup is raw mean divided by filtered mean.",
        "",
    ]
    for key, label in METRICS.items():
        if "mean_speedup" in analysis[key]:
            stats = analysis[key]
            lines.append(
                f"- {label} averaged {stats['mean_reduction_percent']:.2f}% less time "
                f"with the filtered PBF, a {stats['mean_speedup']:.2f}x speedup."
            )
    lines += [
        "",
        "## Pairwise POI verification",
        "",
        "| Round | Matching IDs | Raw only | Filtered only | Name | Classification | Tags | Marker | Source geometry |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for check in data["round_verifications"]:
        lines.append(
            f"| {check['round']} | {check['matched_ids']:,} | {check['raw_only']} | "
            f"{check['filtered_only']} | {check['name_changed']} | {check['categories_changed']} | "
            f"{check['tags_changed']} | {check['marker_changed']} | {check['source_geometry_changed']} |"
        )
    lines += [
        "",
        "## Execution order and variability",
        "",
        "| Stage | Input | Mean first (s) | Mean second (s) | Second vs. first | Candidate outlier rounds |",
        "|---|---|---:|---:|---:|---|",
    ]
    for key, label in METRICS.items():
        for dataset in ("raw", "filtered"):
            stats = analysis[key].get(dataset)
            if not stats:
                continue
            positions = stats["means_by_position"]
            first = f"{positions[1]:.2f}" if 1 in positions else "n/a"
            second = f"{positions[2]:.2f}" if 2 in positions else "n/a"
            flags = ", ".join(map(str, stats["potential_outlier_rounds"])) or "None"
            delta = stats.get("second_vs_first_percent")
            change = f"{delta:+.2f}%" if delta is not None else "n/a"
            lines.append(f"| {label} | {dataset} | {first} | {second} | {change} | {flags} |")
    lines += [
        "",
        "The outlier screen uses the inclusive quartiles and 1.5 IQR fences with four "
        "observations per dataset. Candidate observations remain in the summaries. "
        "Position means use two observations each in a completed series. They can reveal "
        "an imbalance, and time trends or other workloads can also explain it.",
        "",
        "## Environment and limitations",
        "",
        f"Docker {data['docker']['ServerVersion']} allocated {data['docker']['NCPU']} CPUs "
        f"and {data['docker']['MemTotal']/1024**3:.2f} GiB of RAM. PostgreSQL "
        f"{data['versions']['postgres']} used PostGIS {data['versions']['postgis']} and "
        f"osm2pgsql {data['versions']['osm2pgsql']}. Host disk free at preflight was "
        f"{data['preflight']['host_disk_free_bytes']/1024**3:.2f} GiB.",
        "",
        "Every import used a new database in the same benchmark PostgreSQL service. "
        "OS and Docker filesystem caches were neither reset nor measured directly. "
        "Preflight hashing can warm both input files. Other workloads were uncontrolled. "
        "The schedule gives each input two first and two second positions but cannot establish a cache effect "
        "or isolate a round from earlier work. The stopwatch excludes container startup, "
        "database creation, migrations, sizing queries, and POI equivalence checks. "
        "The results apply to this host, snapshot, and software configuration.",
        "",
    ]
    standby = analysis.get("windows_modern_standby_overlaps", [])
    if standby:
        lines += [
            "Windows Kernel-Power events show Modern Standby overlapping these timed "
            "stages. An overlap does not establish that the Docker VM was paused for "
            "the entire interval. UTC windows also include Docker launcher overhead.",
            "",
            "| Round | Input | Stage | In-container stopwatch (s) | UTC start-to-finish (s) |",
            "|---:|---|---|---:|---:|",
        ]
        for item in standby:
            lines.append(
                f"| {item['round']} | {item['dataset']} | {item['stage']} | "
                f"{item['recorded_seconds']:.2f} | {item['utc_window_seconds']:.2f} |"
            )
        lines += [
            "",
            "See [recorded Windows events](environment-events.json). Standby overlaps "
            "are uneven across order positions, which further limits interpretation of "
            "first-versus-second differences. All measurements remain in the statistics.",
            "",
        ]
    if "importer" in data:
        importer = data["importer"]
        lines += [
            f"Container preflight verified {importer['path']} before the compatibility import.",
            f"Executable SHA-256 is {importer['sha256']}. The existing Flex Lua and POI "
            "pipeline passed a PostgreSQL/PostGIS fixture with a node, a polygon way, "
            "and a multipolygon relation.",
            "",
            "The historical 1.8.0 series used the unpinned "
            "Debian APT binary. Its measurements are preserved separately. The two series "
            "also differ in host power conditions and importer dependencies, so their timing "
            "difference cannot be attributed solely to the osm2pgsql version.",
            "",
        ]
    if data["environment"].get("windows_keep_awake"):
        lines += [
            "The benchmark held a Windows system and display idle-sleep prevention request "
            "during every measured stage.",
            "",
        ]
        if analysis.get("windows_power_event_count") == 0:
            lines += [
                "The [Windows System log collection](environment-events.json) recorded "
                "zero sleep or Modern Standby transitions in the benchmark interval.",
                "",
            ]
    failures = data["failures"]
    if data.get("resumes"):
        lines += [
            "The runner resumed after measurement-file errors. Before each resume it "
            "reverified the binary, images, database settings, and input hashes. "
            "The measurement JSON records the failures and resume timestamps.",
            "",
        ]
        if data.get("unmeasured_attempts"):
            attempts = data["unmeasured_attempts"]
            for item in attempts:
                lines.append(
                    f"- Round {item['round']} {item['dataset']} created a database before a "
                    "log-path error prevented recording the duration. That database was "
                    "preserved. The measured retry used a fresh database. The extra attempt "
                    "may have warmed host and database caches."
                )
            lines.append("")
    elif failures:
        lines.append(f"The runner recorded {len(failures)} failure(s). See the measurement JSON.")
    elif data["status"] == "complete":
        lines.append("The runner recorded no failures.")
    passed = all(check["equivalent"] for check in data["round_verifications"])
    if data["status"] == "complete" and len(data["round_verifications"]) == 4 and passed:
        lines += [
            "",
            "## Recommendation",
            "",
            "Proceed to the spatial SQL and HTTP benchmark phase with the verified POI cohorts. "
            "Use the observed range when reporting this host's import performance.",
        ]
        if standby:
            lines.append(
                "Run another balanced block with the host kept awake if the study "
                "needs a reproducible speedup estimate or an execution-order comparison."
            )
        else:
            lines.append(
                "Add repetitions across independent sessions if the study needs a precise "
                "speedup estimate, a cold-cache comparison, or an execution-order comparison."
            )
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("measurements", type=Path)
    source = parser.parse_args().measurements
    data = json.loads(source.read_text(encoding="utf-8"))
    analysis = summarize(data)
    events_path = source.with_name("environment-events.json")
    if events_path.exists():
        events = json.loads(events_path.read_text(encoding="utf-8-sig"))["events"]
        analysis["windows_power_event_count"] = len(events)
        analysis["windows_modern_standby_overlaps"] = standby_overlaps(data["runs"], events)
    source.with_name("summary.json").write_text(json.dumps(analysis, indent=2) + "\n", encoding="utf-8")
    source.with_name("report.md").write_text(markdown(data, analysis), encoding="utf-8")


if __name__ == "__main__":
    main()
