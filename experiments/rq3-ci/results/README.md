# ColMaps RQ3 Phase 5 results

The official evidence covers 30 valid baseline–advanced pairs and four additional executions from two invalid pairs. Start with [Results](RESULTS.md) and the [evidence audit](EVIDENCE.md). See [discussion notes](DISCUSSION-NOTES.md) for limits to interpretation.

## Reproduce

From the repository root, run `node experiments/rq3-ci/results/analyse.mjs experiments/rq3-ci/results` with Node.js 24. The script recalculates the statistics and regenerates four LaTeX tables in `tables/`. All required structured inputs are here. When the portable archive has been extracted, pass its `official` directory as a third argument for raw-evidence verification. The script writes results only in its first directory argument after the audit succeeds.

The portable ZIP contains `official/` with the original raw reports and collector outputs, `pilot-qualification/` with supporting qualification documents, `protocol/` with the frozen protocol and collector, and `results/` with this reproducibility package. Its archive digest is in [ARCHIVE.md](ARCHIVE.md). The archive includes a standalone checksum verifier. The pilot qualification files contribute zero observations to the results.

Use `\\input{.../tables/a-detection.tex}` and the other three table paths in the thesis. All four are standard LaTeX table environments. Values in the browser table summarize six attempt-level medians per scenario. IQR uses linearly interpolated sample quartiles.
