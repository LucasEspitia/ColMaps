# RQ3 Phase 4B.1 qualification

All executions in this report are unscored pilots. The official 30 pairs have not started.

## S3 remains a genuine accessibility regression

The exact mutation at `7a042b2` adds `aria-hidden="true"` to the MapLibre host in `map-canvas.html`. In the isolated production build, the visible canvas had `tabindex="0"`, `role="region"` and the accessible name ?Map.? Chromium's accessibility tree initially marked the canvas ignored with reason `ariaHiddenSubtree`. One Tab press from ?Explore the islands? reached the canvas. Chromium then exposed the focused region as ?Map.? The focus sequence confirms that the hidden subtree contains a sequentially focusable control. Chromium's focus-time behavior leaves the underlying authoring violation intact.

The pinned local Lighthouse engine reproduced `aria-hidden-focus` score 1 with zero failing elements. Its intermediate accessibility artifact put `.maplibregl-map` in `incomplete`, asking for a manual check that the descendants are tabbable. It identified the canvas, attribution toggle and MapLibre attribution link. It reported no confirmed violation for the rule. Lighthouse converts confirmed violations to failing audit nodes and does not fail the rule on this manual-review entry. Hosted reports expose the final audit result only, so the intermediate classification was verified locally. The native keyboard check supplies the evidence that the automated audit left unresolved. Retain the original S3 mutation and record the observed detector result, including a valid undetected outcome. [W3C rule for aria-hidden and sequential focus](https://www.w3.org/WAI/standards-guidelines/act/rules/6cfa84/)

## S4 measures boundary-limited canvas reveal

The following values are taken from the individual Lighthouse report at the canvas median of each original run. They use time from the navigation start. The sums agree to rounding.

| Original advanced pilot | Request starts | Boundary request duration | Boundary response end to canvas visible | Canvas |
| --- | ---: | ---: | ---: | ---: |
| 5 s mutation, attempt 1 | 0.734 s | 5.141 s | 2.934 s | 8.809 s |
| 5 s mutation, attempt 2 | 1.097 s | 5.162 s | 4.571 s | 10.830 s |
| Clean restoration | 0.873 s | 0.142 s | 3.128 s | 4.143 s |

Of the 2.021 s difference between mutant medians, 0.363 s elapsed before the request, 0.021 s during it, and 1.636 s after the response. Independently taking the median request duration across each run gives 5.156 s and 5.186 s, compared with 0.168 s clean. The waterfall isolates the injected resource delay from the remaining elapsed time. It does not separately identify application processing, worker scheduling and rendering in the post-response interval. The original 5 s effect was measurable twice and blocked once. [Mutation attempt 1](https://github.com/LucasEspitia/ColMaps/actions/runs/49504045282/attempts/1) ? [Mutation attempt 2](https://github.com/LucasEspitia/ColMaps/actions/runs/49504045282/attempts/2) ? [Clean restoration](https://github.com/LucasEspitia/ColMaps/actions/runs/49506732829/attempts/1)

The revised stress mutation holds the real boundary response for 8 s, with the route, payload and response status preserved. This models slow delivery of the boundary asset. The delay was selected before the new pilots and leaves approximately 2.76 s of margin above the fixed 9 s gate if added to the fastest original clean sample of 3.758 s. It fits the existing observation budgets. A paired-relative gate would require a clean reference for every blocking decision. Retain the paired clean delta as a descriptive endpoint and keep the existing standalone gate unchanged. The new variant tests a larger effect and leaves the original 5 s mixed result as a sensitivity limitation.

The custom readiness gate blocks a median above 9 s. Lighthouse's standard Performance floor remains a warning at 30, and standard scores and LCP are separate measurements. The readiness mark concerns canvas visibility in the controlled GIS path. Public tiles, full-dataset load and real-user conditions remain outside the pilot. Three samples on each of a small number of hosted attempts cannot bound the false-positive or false-negative rate.

## GitHub-hosted results

| Pilot | Source | Baseline | Advanced | Canvas samples (s) | Canvas median (s) | Boundary median (s) | Performance median | LCP median (s) | Workflow execution (s), baseline / advanced |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| S3 retained | `7a042b2` | [success](https://github.com/LucasEspitia/ColMaps/actions/runs/49504013086/attempts/2) | [success](https://github.com/LucasEspitia/ColMaps/actions/runs/49504013142/attempts/2) | 4.274, 3.791, 3.860 | 3.860 | 0.118 | 65 | 0.267 | 92 / 404 |
| S3 clean restoration | `cf9b65e` | [success](https://github.com/LucasEspitia/ColMaps/actions/runs/49505222768/attempts/2) | [success](https://github.com/LucasEspitia/ColMaps/actions/runs/49505223229/attempts/2) | 4.413, 4.515, 4.063 | 4.413 | 0.157 | 63 | 0.269 | 108 / 381 |
| S4 8 s | `42b66b2` | [success](https://github.com/LucasEspitia/ColMaps/actions/runs/49696647168/attempts/1) | [failure](https://github.com/LucasEspitia/ColMaps/actions/runs/49696647329/attempts/1) | 11.102, 10.720, 10.749 | 10.749 | 8.096 | 78 | 0.287 | 109 / 391 |
| S4 8 s repeat | `42b66b2` | [success](https://github.com/LucasEspitia/ColMaps/actions/runs/49696647168/attempts/2) | [failure](https://github.com/LucasEspitia/ColMaps/actions/runs/49696647329/attempts/2) | 11.270, 10.802, 10.783 | 10.802 | 8.099 | 77 | 0.269 | 85 / 359 |
| S4 clean restoration | `11bcf91` | [success](https://github.com/LucasEspitia/ColMaps/actions/runs/49698587588/attempts/1) | [success](https://github.com/LucasEspitia/ColMaps/actions/runs/49698587658/attempts/1) | 3.321, 3.233, 3.346 | 3.321 | 0.144 | 69 | 0.265 | 87 / 344 |


Both S4 mutation attempts passed the baseline, HTTP smoke checks, Playwright and standard Lighthouse assertions. Both advanced workflows blocked only at **Assert map canvas readiness**. Their readiness median shifts against the nearby exact S4 restoration were 7.428 and 7.481 s. S3 passed baseline lint, tests and builds in both hosted mutation attempts. Playwright passed and all six hosted Lighthouse samples returned Accessibility 100, `aria-hidden-focus` score 1 and zero failing nodes. This is a reproducible result for this fixture and browser configuration.

The two Phase 4B.1 clean pairs passed, adding to four Phase 4B clean pairs. The observed clean canvas medians from Phase 4B were 3.898?4.725 s. No clean attempt in either qualification phase blocked. No hosted Phase 4B.1 attempt was invalidated by infrastructure. All 15 Lighthouse samples showed the 99-POI fixture, zero external requests, and HTTP 200 for the boundary with identical reported resource size. The small sample leaves uncertainty under slower runners and smaller regressions.

Within each pair both workflows checked out the same merge SHA. Shared baseline jobs matched runner images and versions, and browser jobs ran on pinned Ubuntu 24.04. Hosted runners can still differ in CPU placement and load. Some qualification arms ran in parallel on separate runners. These pilots do not implement the official interleaving and are excluded from estimates of CI overhead.

The raw archives and extracted Playwright and Lighthouse reports, per-job logs, attempt metadata, pilot manifest, collector JSON/CSV, and local accessibility diagnostic are saved under `experiments/rq3-ci/.pilot-evidence/phase4b1/` in the local workspace. GitHub Actions retains the uploaded reports with each attempt. The collector ties both arms to the scenario, source and checkout SHA, workflow ID, attempt, detector and outcome. Cleanup was successful in all five advanced attempts. The S4 pilot draft was restored to the exact clean tree and closed unmerged. GitHub reported zero deployments for either mutation SHA. [S3 pilot draft](https://github.com/LucasEspitia/ColMaps/pull/4) ? [S4 pilot draft](https://github.com/LucasEspitia/ColMaps/pull/6)

## Freeze decision

The protocol is ready to freeze for the stated comparison. S1 and S2 retain their Phase 4B qualification. S3 tests a genuine regression the current checks missed, and will be assessed from the signals actually observed. S4 uses the qualified 8 s boundary hold and the same 9 s gate. Keep the 5 s result as evidence of the detector's lower sensitivity. Record the final protocol and scenario diffs before any official submission. Leave thresholds fixed during official sampling.
