"""Statistics and a small report shared by all measurement modes."""

import math
from statistics import mean, median, stdev


def summarize(rows):
    groups = {}
    for row in rows:
        if row["sample"] < 1 or not row.get("equivalent", True) or not row.get("valid_count", True):
            continue
        key = (row["window"], row["workload"], row["dataset"], row["unit"])
        groups.setdefault(key, []).append(row["value"])
    return [
        dict(window=window, workload=workload, dataset=dataset, unit=unit, n=len(values),
             median=median(values), mean=mean(values), sample_sd=stdev(values) if len(values) > 1 else None,
             p95=sorted(values)[math.ceil(0.95 * len(values)) - 1])
        for (window, workload, dataset, unit), values in sorted(groups.items())
    ]


def report(directory, metadata, summary):
    lines = [
        f"# RQ2 {metadata['experiment']}", "",
        f"Run {metadata['run_id']} began {metadata['started_utc']}.",
        f"{metadata['warmups']} warm-up pairs and {metadata['repetitions']} measured pairs per case.",
        "", "[Manifest](manifest.json) | [Samples](samples.csv) | [Statistics](summary.json)", "",
        "| Window | Workload | Dataset | Unit | n | Median | Mean | SD | p95 |",
        "|---|---|---|---|---:|---:|---:|---:|---:|",
    ]
    if "filtering_seconds" in metadata:
        lines[5:5] = [f"Osmium filtering (separate) took {metadata['filtering_seconds']:.2f} s.", ""]
    elif metadata.get("prior_filtering_seconds") is not None:
        lines[5:5] = [f"The reused PBF previously took {metadata['prior_filtering_seconds']:.2f} s to filter.", ""]
    for row in summary:
        sd = "-" if row["sample_sd"] is None else f"{row['sample_sd']:.3f}"
        lines.append(f"| {row['window']} | {row['workload']} | {row['dataset']} | {row['unit']} | "
                     f"{row['n']} | {row['median']:.3f} | {row['mean']:.3f} | {sd} | {row['p95']:.3f} |")
    (directory / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
