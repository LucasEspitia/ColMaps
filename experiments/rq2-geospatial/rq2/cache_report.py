"""Report only verified batches. Separate failed and unattempted observations."""
from collections import defaultdict
from statistics import median

from .reproduction import describe, emit, RULE


def report(directory, meta, samples):
    groups = defaultdict(list)
    for row in samples:
        groups[row["window"], row["workload"], row["dataset"], row["condition"]].append(row)
    meta["successful"] = len(samples)
    meta["failed"] = sum(b.get("failed", 0) for b in meta["blocks"])
    meta["unattempted"] = meta["scheduled"] - meta["failed"] - len(samples)
    emit(directory, "metadata.json", meta)
    rows, comparisons = [], []
    lines = ["# RQ2 shared-buffer sensitivity", "",
             f"Status {meta['status']}. Successful {len(samples)}, failed {meta['failed']}, "
             f"unattempted {meta['unattempted']}. A failed block invalidates its scheduled samples.",
             "", "Buffer-cold requires a new isolated PostgreSQL process and zero observed target "
             "heap, TOAST and index pages before execution. Repeat-warm follows five executions "
             "and a positive target page count. Pages can still be evicted during sequential scans. "
             "OS, WSL2 and storage caches were uncontrolled. Shared reads do not prove physical I/O.",
             "", "Instrumented EXPLAIN execution times in ms exclude planning and client time. "
             "Warm observations share a process per case. Differences are descriptive. " + RULE,
             "", "|Region|Query|Dataset|Condition|n|Mean|Median|SD|IQR|Flagged iterations|",
             "|---|---|---|---|---:|---:|---:|---:|---:|---|"]
    if meta.get("error"):
        lines.insert(3, meta["error"])
    tex = [r"\begin{table}[htbp]\centering\scriptsize",
           r"\caption{RQ2 instrumented SQL execution time (ms). Cold denotes verified empty target buffers. Warm follows five executions. OS caches were uncontrolled.}",
           r"\label{tab:rq2-cache}",r"\begin{tabular}{llllrrrrr}\hline",
           r"Region & Query & Input & State & $n$ & Mean & Median & SD & IQR \\ \hline"]
    for (city, query, dataset, condition), batch in sorted(groups.items()):
        metrics = {k: describe((s["iteration"], s[k]) for s in batch)
                   for k in ("execution_ms", "planning_ms", "shared_hits", "shared_reads")}
        rows.append(dict(window=city, workload=query, dataset=dataset, condition=condition, **metrics))
        t = metrics["execution_ms"]
        cols = [city.replace("_", " ").title(), "Viewport" if query=="viewport_200" else "Detail",
                dataset.upper(), condition.split("-")[-1], str(t["n"])]
        cols += ["--" if t[k] is None else f"{t[k]:.3f}" for k in ("mean","median","sample_sd","iqr")]
        lines.append("|"+"|".join(cols+[str(t["outliers"])])+"|")
        tex.append(" & ".join(cols)+r" \\")
        warm = groups.get((city, query, dataset, "repeat-warm"))
        if condition == "buffer-cold" and len(batch)==5 and warm and len(warm)==30:
            delta = t["median"] - median(x["execution_ms"] for x in warm)
            comparisons.append(dict(window=city, workload=query, dataset=dataset, cold_minus_warm_median_ms=delta))
    lines += ["", "## Cold minus warm median (ms)", ""]
    for c in comparisons:
        lines.append("- {window} {workload} {dataset} {cold_minus_warm_median_ms:+.3f}".format(**c))
    emit(directory, "summary.json", dict(rule=RULE, groups=rows, comparisons=comparisons))
    emit(directory, "report.md", "\n".join(lines))
    if meta["status"] == "complete":
        emit(directory, "table.tex", "\n".join(tex+[r"\hline\end{tabular}\end{table}"]))
