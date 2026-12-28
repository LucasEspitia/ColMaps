"""Rebuild import tables from the archived RQ2 measurements without Docker."""
import argparse
import math
from pathlib import Path

from .config import RESULTS, load
from .infrastructure import fingerprint
from .reproduction import allocate, describe, emit, RULE

SOURCE = RESULTS / "repetitions/20261130092345/measurements.json"
METRICS = {"osm2pgsql_seconds": "osm2pgsql", "poi_generation_seconds": "POI build",
           "total_seconds": "Import + POIs"}


def calculate(data):
    rows = data["runs"]
    expected = {(i, d) for i in range(1,5) for d in ("raw", "filtered")}
    if (data["status"] != "complete" or data["versions"]["osm2pgsql"] != "2.3.1"
            or len(rows) != 8 or {(r["round"], r["dataset"]) for r in rows} != expected):
        raise ValueError("Require the complete four paired rounds using osm2pgsql 2.3.1")
    for row in rows:
        if (row["status"] != "complete" or row["osm2pgsql_version"] != "2.3.1"
                or not math.isclose(row["total_seconds"],
                                    row["osm2pgsql_seconds"] + row["poi_generation_seconds"],
                                    rel_tol=1e-12)):
            raise ValueError(f"Inconsistent observation {row['round']} {row['dataset']}")
    result = {}
    for key in METRICS:
        pair = {d: describe((r["round"], r[key]) for r in rows if r["dataset"] == d)
                for d in ("raw", "filtered")}
        raw, filtered = (pair[d]["mean"] for d in ("raw", "filtered"))
        result[key] = dict(**pair, mean_reduction_percent=100*(raw-filtered)/raw,
                           mean_speedup=raw/filtered)
    return dict(metrics=result, observations=len(rows), osm2pgsql=data["versions"]["osm2pgsql"],
                separate_osmium_seconds=data["prior_osmium_filter_seconds"], rule=RULE)


def reproduce(source=SOURCE, root=RESULTS):
    result = calculate(load(source))
    result["input"] = dict(name=source.name, **fingerprint(source))
    directory = allocate("reproduced-import", root)
    emit(directory, "summary.json", result)
    md = ["# RQ2 repeated imports", "", "Four paired rounds with osm2pgsql 2.3.1. Times in seconds. "
          "SD is the sample standard deviation. Flags identify rounds. " + RULE,
          "", "|Stage|Input|n|Mean|Median|SD|IQR|Min|Max|Flags|", "|---|---|---:|---:|---:|---:|---:|---:|---:|---|"]
    tex = [r"\begin{table}[htbp]\centering\scriptsize\setlength{\tabcolsep}{2pt}",
           r"\caption{RQ2 repeated imports with osm2pgsql 2.3.1 (seconds). SD is the sample standard deviation.}",
           r"\label{tab:rq2-import-results}",
           r"\begin{tabular}{llrrrrrrrr}\hline",
           r"Stage & Input & $n$ & Mean & Median & SD & IQR & Min & Max & Flags \\ \hline"]
    notes = []
    for metric, label in METRICS.items():
        pair = result["metrics"][metric]
        for dataset in ("raw", "filtered"):
            t = pair[dataset]
            fields = [label, dataset.upper(), str(t["n"])]
            fields.extend(f"{t[k]:.3f}" for k in ("mean","median","sample_sd","iqr","minimum","maximum"))
            fields.append(",".join(map(str, t["outliers"])) or "--")
            md.append("|"+"|".join(fields)+"|")
            tex.append(" & ".join(fields)+r" \\")
        notes.append(f"{label} mean reduction {pair['mean_reduction_percent']:.2f}%.")
    notes.append(f"Osmium filtering took {result['separate_osmium_seconds']:.2f} s once, outside these totals. "
                 "The single import with osm2pgsql 1.8.0 is excluded.")
    md.extend(["", *notes])
    tex.extend([r"\hline\end{tabular}\par\smallskip",
                r"\begin{minipage}{\linewidth}Flags identify rounds. " + RULE,
                " ".join(notes).replace("%", r"\%"), r"\end{minipage}\end{table}"])
    emit(directory, "report.md", "\n".join(md))
    emit(directory, "table.tex", "\n".join(tex))
    return directory


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("measurements", type=Path, nargs="?", default=SOURCE)
    print(reproduce(parser.parse_args().measurements))
