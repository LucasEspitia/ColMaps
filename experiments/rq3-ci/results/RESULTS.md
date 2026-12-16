# RQ3 experimental results

The frozen protocol at `69fe943` yielded 30 valid pairs in six interleaved blocks, with six pairs per scenario. The archive retains 64 official workflow attempts, including four runs from two infrastructure-invalid pairs. Each invalid pair has a valid whole-pair replacement. Setup and pilot runs contributed zero observations.

| Scenario | Baseline blocked | Advanced blocked | Responsible check |
| --- | ---: | ---: | --- |
| S0 clean | 0/6 | 0/6 | Both arms passed |
| S1 category normalization | 6/6 | 6/6 | Backend unit test |
| S2 map interaction | 0/6 | 6/6 | Playwright |
| S3 hidden keyboard-focusable map | 0/6 | 0/6 | Both arms passed |
| S4 delayed boundary response | 0/6 | 6/6 | Custom canvas-readiness gate |

For clean S0, median execution was 88.0 s on baseline (77–110 s, IQR 9.50 s) and 393.5 s on advanced (344–435 s, IQR 38.50 s). The median of the six paired differences was 312.0 s (257–346 s, IQR 28.25 s). Subtracting the two workflow medians gives 305.5 s. Clean median queue times were 3.21 s and 2.58 s. Execution spans the first executed job start to the last executed job completion. Queue time spans submission to the first executed job start.

Median time to first relevant detection was 64.5 s for S1 baseline (50–76 s) and 73.5 s for S1 advanced (53–80 s). On advanced CI it was 291.0 s for S2 (240–299 s) and 382.5 s for S4 (357–421 s). Latency starts at the first executed job and ends at completion of the first relevant detection step.

All 18 completed standard Lighthouse assertion steps passed. All 18 S3 samples gave Accessibility 1.00 and `aria-hidden-focus` score 1 with zero failing nodes. Median canvas visibility increased from 4.432 s on S0 to 11.029 s on S4. The median within-block increase was 7.196 s (5.764–7.771 s). Median Lighthouse LCP was 273.23 ms on S0 and 273.54 ms on S4. Performance medians were 0.64 and 0.75. The custom readiness gate blocked every S4 advanced run at its 9 s threshold.

See the [statistics JSON](statistics.json) for full precision, category and lab metrics, and scenario-level duration, queue and latency distributions. The [evidence audit](EVIDENCE.md) documents invalid runs and report completeness.
