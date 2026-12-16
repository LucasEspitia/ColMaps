# RQ3 Phase 4A protocol

## Scope and controls

Compare the existing baseline workflow with the advanced workflow at the same pull-request revision. The unit of analysis is a workflow attempt, paired by scenario and repetition block. The three Lighthouse samples are repeated measurements inside one advanced attempt. The advanced browser job remains downstream of both shared baseline jobs.

Freeze the protocol commit, base SHA, exact scenario diffs, runner labels, fixture files, and application checkout SHA before official attempts. Use the default map-only input and the existing 99-POI Lighthouse fixture after Playwright's three-POI checks. Preserve the shared basemap interception, browser versions, software WebGL, the 1280 × 900 desktop profile, 40 ms simulated RTT, 10,240 Kbps throughput, 1× CPU, and the 25-second post-load observation window. Keep Chrome and Compose setup, job dependencies, and artifact policy fixed. Use isolated scenario branches from the protocol commit. Restoration is a return to the clean protocol commit via a fresh checkout or an exact revert of the single mutation commit. Verify the diff against clean before every submission. Use the same base SHA for all scenario PRs and leave them unmerged.

## Scenario definitions

These are the controlled mutations for official sampling. The [Phase 4B.1 qualification report](QUALIFICATION-4B1.md) records the pilot evidence and superseded proposals. No mutation belongs on the RQ3 feature branch.

| ID | Exact mutation | Expected observation and detector |
| --- | --- | --- |
| S0 | Unmodified protocol commit. | Both workflows succeed. Collect observed clean variability and check for false alarms. |
| S1 | In `backend/src/poi/pipes/parse-categories.pipe.ts`, replace `const categories = value.split(',').map((category) => category.trim());` with `const categories = value.split(',');`. | A valid category list with whitespace is rejected. The backend **Unit tests** step should fail in both arms at the test named “should parse, trim and deduplicate categories while preserving order.” Lint and typing can accept the mutation. Frontend results may complete independently. The advanced browser job is skipped by its dependency gate. |
| S2 | In `frontend/src/app/features/map/components/map-canvas/map-canvas.html`, insert the native `inert` attribute immediately after `#mapContainer` on the canvas host div. | The canvas and data still load, but the browser cannot select a rendered POI. The Playwright map journey should fail while waiting for the POI preview and the corresponding detail request should be absent after the click. The direct API smoke detail check remains valid. The map unit suite invokes mocked MapLibre events and does not exercise browser interaction with an inert subtree. Lighthouse is skipped after the Playwright failure. |
| S3 | In the same map canvas template, insert `aria-hidden="true"` immediately after `#mapContainer` on the canvas host div. | Display and pointer input remain present, so Playwright should still open the POI. The canvas and injected MapLibre controls remain keyboard-focusable under an aria-hidden ancestor. The candidate detector is the blocking `aria-hidden-focus` assertion in **Assert Lighthouse scores**. Browser qualification confirms the keyboard-accessible hidden subtree. Lighthouse marked the target for manual review locally, and the hosted qualification recorded no failing nodes. Retain S3 to measure this detector limitation. Record any attributable finding or block if it occurs during official sampling. Static lint does not see the focusable descendants created by MapLibre at runtime. |
| S4 | In `frontend/src/server.ts`, insert `app.get('/map/colombia-region.geojson', (_request, _response, next) => { setTimeout(next, 8000); });` immediately before the existing `app.use(express.static(...))` block. | Adds an 8,000 ms server hold to the real boundary file response while preserving its body, status and route. The map should render later but within the existing Playwright readiness budget and Lighthouse observation window. Baseline builds SSR and does not start this entry point or enforce map timings. The advanced **Assert map canvas readiness** step should block when the median exceeds 9,000 ms. Compare the boundary request waterfall and the canvas mark. |

For S2, S3 and S4, require a passing baseline pilot before admitting the scenario. Confirm S2 reaches the canvas and filter assertions before the preview failure. For S3, confirm the original DOM mutation, the browser keyboard and accessibility-tree evidence, and successful Lighthouse collection. A valid report with no attributable signal is an undetected regression. Record a finding only when the audit evidence identifies the mutated subtree. Confirm S4 passes Playwright and all three map evidence checks. Compare its canvas median with a nearby clean hosted pilot and require a shift of at least 3,000 ms with the delayed boundary request visible in the waterfall. Reject a candidate that only trips a collection deadline or an unrelated detector. For S1 require the named backend test failure and inspect its assertion message. The initial S0 pilot must pass all checks. If source qualification disproves a prediction, amend and recommit the protocol before official sampling. Do not use pilot attempts as observations.

## Detection policy

Keep median Lighthouse category floors at 30 Performance (warning), 95 Accessibility (error), 95 Best Practices (error) and 75 SEO (error). A Performance score below 30 emits an automated warning and can leave the job green. Add a blocking median `aria-hidden-focus` minScore of 1 so an audit-specific finding can block even when the category floor passes. Lighthouse CI treats a clean not-applicable finding as a pass for this assertion.

Separately block when the median of the three `rq3:map-canvas-visible` timings exceeds 9,000 ms. Exactly 9,000 ms passes. The limit is fixed from the previous hosted clean range of 5.92–6.25 s, with about 2.75 s of headroom above the largest clean observation. Treat a missing mark, incorrect fixture, or missing report as invalid evidence unless the protocol explicitly defines that symptom as the intended detector. The canvas check runs after successful collection even if Lighthouse assertions fail so the outcomes remain separable. Before admitting official data, verify at least three unscored hosted clean validation attempts using the identical application and workflow files. See the qualification report for the clean restorations. Any false block requires a documented pre-official review. Leave all values fixed once official collection starts.

- **Measured degradation** is an adverse captured metric without an attributable warning or failure. For S4, flag a canvas median at least 3,000 ms above this block's valid advanced S0 median. Report the raw difference even below that criterion.
- **Automated warning** is an attributable warning in the assertion artifact or logs without an attributable failing detector.
- **Automated blocking** is an attributable detector failure with a failing workflow. Record all relevant signals, including a category warning alongside a readiness failure.
- **Undetected** means a qualified mutation ran and produced no attributable automated signal or qualifying measured degradation. Use `measured_only` where a qualifying degradation is observed. A skipped detector provides no evidence of having run. A clean passing run is an S0 outcome.

LCP measures the largest eligible content paint, not the MapLibre reveal. In the previous clean hosted validation, LCP was 0.28–0.31 s while the canvas appeared after 5.92–6.25 s. S4's primary endpoint is canvas readiness. Lighthouse Performance and LCP may remain unchanged after a real GIS delay. Record CLS, TBT and the other category scores alongside that direct endpoint.

## Repetition and measurements

Use six blocks of five paired scenarios, 30 pairs or 60 workflow attempts before replacements. This is a descriptive design with three baseline-first and three advanced-first pairs for each scenario. It provides no claim of statistical power for small effects. Use the following deterministic schedule.

| Block | Scenario order |
| --- | --- |
| 1 | S0 S1 S2 S3 S4 |
| 2 | S1 S2 S3 S4 S0 |
| 3 | S2 S3 S4 S0 S1 |
| 4 | S3 S4 S0 S1 S2 |
| 5 | S4 S0 S1 S2 S3 |
| 6 | S0 S4 S3 S2 S1 |

For each scenario create a dedicated draft PR against the same frozen `main` revision. The automatic baseline and advanced runs on PR creation establish the two workflow run IDs. They are unscored and may serve as qualification evidence. For official attempts use **Re-run all jobs** on each original run ID from the same PR event. Run baseline first if block number plus scenario number is odd, advanced first otherwise. Submit the second arm only after the first reaches a terminal state and complete the pair before the next scenario. Record the UTC submission timestamp immediately before the rerun request and the returned attempt number. Record source and merge SHA from both checkout logs, runner image version, npm cache hit state, and links to the full logs and artifacts. Avoid concurrent experimental jobs. A runner label fixes the image family but cannot freeze the host hardware or image revision.

- **Queue/admission time** is first executed job start minus recorded submission time. It includes orchestration before the first runner and is not runner-capacity wait alone. Retain GitHub's attempt `run_started_at` separately.
- **Workflow execution** spans first executed job start to last executed job completion. Job and step elapsed times use their own API timestamps. A skipped job or step has no execution duration. Do not sum parallel durations to estimate wall time.
- **Time to first relevant detection** is first executed job start to completion of the earliest attributable warning or failing step. Preserve its identity and severity. Step completion is a reproducible approximation of detection time. For absence of detection report the elapsed observation window and leave time to detection blank. An early baseline failure in S1 changes which downstream checks can run.
- Preserve every raw Lighthouse report, the three sample values, the per-attempt medians, the assertion files and the map-readiness marks. Compare each scenario against S0 within the same block. Summarize paired duration differences using medians, ranges and IQRs, and report counts by outcome and valid sample size. Report warnings and blocks separately. Do not pool Lighthouse samples as independent workflows.
- Mark infrastructure outages, cancellation, unrelated timeouts or failures, wrong SHA/config, missing required artifacts, wrong profile/POI count and overlapping experimental attempts invalid. Keep genuine scenario-caused failures and normal cache/CPU variation. If either arm is invalid, retain both records for audit and repeat the entire pair in its assigned order after the block. Use a new pair ID and log the replacement relationship. Allow up to two replacements per pair, then report the shortfall. If the host image revision changes within a pair, flag it and show a sensitivity summary with those pairs excluded.

Before assigning detection, inspect test names and errors, traces, Lighthouse assertions and audit nodes. A red workflow alone is insufficient. An unrelated failure is invalid, while a genuine unexpected cross-detector is recorded. Assessment evidence should identify the causal step or the expected clean/mutation observation.

## Evidence collector

Run from the repository root with Node from `.nvmrc`. Set `GH_TOKEN` for repositories or volume that require authenticated metadata reads. Download and extract the advanced Lighthouse artifact when collection succeeded. Keep the original ZIP, Playwright artifacts and job logs alongside the study manifest. Use a new output directory per collection. All timestamps should be UTC ISO 8601.

```sh
node experiments/rq3-ci/phase4a/collect-results.mjs manifest.json results
```

The manifest is a JSON object with `repository` (owner/repo) and `runs`. Each entry uses the following shape. Replace the example values with recorded ones.

```json
{
  "repository": "OWNER/REPO",
  "runs": [
    {
      "runId": 123456,
      "attempt": 2,
      "pipeline": "advanced",
      "scenario": "S4",
      "pair": "block-01-S4",
      "submittedAt": "2026-12-15T00:00:00Z",
      "checkoutSha": "0123456789abcdef0123456789abcdef01234567",
      "lighthouseDir": "./artifacts/run-123456-attempt-2",
      "assessment": {
        "validity": "valid",
        "evidence": "Checkout and runner evidence recorded. Canvas assertion failed after an 8 s boundary delay.",
        "measuredDegradation": true,
        "signals": [
          {
            "kind": "blocking",
            "job": "Playwright and Lighthouse CI",
            "step": "Assert map canvas readiness",
            "evidence": "canvas-assertion.json and the job step log"
          }
        ]
      }
    }
  ]
}
```

Omit `lighthouseDir` if the audit did not run. For an invalid entry give the infrastructure reason in `evidence`. For each signal give `warning` or `blocking` and the exact job and step names. Set `signals: []` if none apply. Use `measuredDegradation` only with the stated criterion and an evidence reference. The collector verifies attempt numbers, workflow identity, paired head SHA, supplied checkout SHA and event, step conclusions for attributed detections and Lighthouse provenance. It writes `results.json` plus `runs.csv`, `jobs.csv`, `steps.csv` and `lighthouse.csv`. Keep replacement and image markers in the manifest evidence and analysis. The script does not schedule runs or infer causal attribution from status alone.

## Limitations and qualification status

The synthetic viewport and intercept-based style omit production basemap network latency, full-dataset pressure and real-user devices. The study measures the incremental effect of these concrete CI checks, under the selected mutations, thresholds and downstream gating. It does not estimate generic defect sensitivity. Three Lighthouse samples reduce single-sample noise but do not establish distribution tails. Hosted load and caching remain observational covariates. The canvas mark records visibility, not the appearance of every marker.

The previous unscored hosted map artifact anchors the ready-time limit. Small unscored checks during implementation produced the following evidence.

- The isolated S1 category suite passed 9/9 clean and 8/9 under the exact mutation. Only the expected trim-and-deduplicate test failed.
- Angular template lint accepted the exact S2 and S3 substitutions in temporary copies. Browser and Lighthouse detection for these source mutations still require qualification.
- Three saved clean local map reports passed both gates, with a median canvas mark of 8,845 ms. Offline copies verified that Performance 29 warns with exit 0, an `aria-hidden-focus` result of 0 fails, and three canvas marks shifted by 5,000 ms produce a readiness failure at a median of 13,845 ms. These synthetic report checks establish gate behavior. They do not establish the S3 or S4 source-to-detector effect.
- The collector parsed a previous baseline attempt through the GitHub API and generated JSON and CSV. This was an extractor check using a historical run.

See the [hosted source qualification and clean rehearsals](QUALIFICATION-4B1.md) for the evidence behind the final scenario definitions. No scored attempts are part of protocol development.
