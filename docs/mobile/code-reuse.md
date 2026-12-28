# RQ1 source inventory

Run `node experiments/rq1/scripts/inventory.mjs` from the repository root with Git history available. [Machine-readable inventory](../../experiments/rq1/results/inventory.json) records both pinned commits and the file comparison. The target is b307de641d11f2bc4d8798b4f9fa2f37e89a2941, the first Capacitor commit containing the original inventory. Both source trees are read directly from Git, independently of the current checkout.

Baseline 1a2b9d06a9065a1f7728083e84626fe9e8d40381 includes the responsive work, so D1–D6 and the mobile map design are not counted as Capacitor changes. The unit is a source file, not lines, effort or a runtime coverage estimate. Denominator = 71 baseline tracked TS, CSS and HTML files in frontend/src excluding tests, server entries, server-only configuration and environment.dev.ts. Numerator = 69 matching files in the target commit after CRLF and trailing whitespace at EOF normalization. Unchanged share = 69 / 71 × 100 = **97.18%**.

Components are identified by @Component in the baseline. Their same-stem external HTML and CSS must also be unchanged. All 17/17 match. All 4/4 @Service or @Injectable service files match. These ratios each use their own denominators. app.config.ts and environment.ts changed to gate hydration. The added environment.mobile.ts is a shared mobile adaptation outside the baseline denominator. Workspace, build script and Capacitor config are build configuration.

## Fixed comparisons

The original top-level fields retain the historical measurement described above. The separate `comparisons` entries WA, WB and AB use W (1a2b9d0, responsive web), A (2ef6988, Capacitor before the mobile UI changes) and B (ecae2f2, mobile UI adaptation). Full hashes are stored in `revisions`. A includes the later environment configuration and differs from the historical target.

Each entry contains the source file inventory and a `lines` section with totals and per-file counts. The same path filter applies to both snapshots. It excludes suffixes `.spec.ts`, `.server.ts`, `.dev.ts` and files named `server.ts`. The file `environment.mobile-dev.ts` passes this filter.

Physical lines include blanks and comments. Git diff uses Myers with rename detection disabled. Each replacement counts as a deletion and an addition. Shared lines equal source lines minus deletions, or target lines minus additions. Dividing shared lines by the source total measures retention. Dividing by the target total measures reuse. Percentages are stored to six decimal places for lines. Unlike the normalized file check, the line comparison uses raw Git changes. These measures describe textual overlap and cannot establish development effort or semantic equivalence.

## Historical platform notes

There is one Android-specific application adaptation in MainActivity.java. An AndroidX Back callback traverses WebView history before delegating root Back to Android. There are no custom iOS runtime files or extra native plugins. The rest of the generated BridgeActivity subclass, manifest, resources and Gradle wiring are scaffolding. The wrapper download settings and corrected example instrumented test package are configuration and test adjustments. iOS scaffolding is pending. Dependencies, generated native files, copied output, tests and measurement scripts are excluded from application reuse. These are source comparisons only. Consult the validation matrix for actual platform functionality.

## Scenario A to B

The 97.18% above describes the earlier integration only. For the UI comparison use 2ef6988 as the fixed source denominator. From the repository root include new files separately until committed.

    git diff --numstat 2ef6988 -- frontend/src frontend/android/app/src/main/java frontend/scripts
    git ls-files --others --exclude-standard frontend/src

Record the final B SHA. Classify unchanged A files as shared, modified components and styles as adaptive, and new navigation, platform detection and Android Back integration separately. Report additions outside the unchanged-file denominator. Separate tests, generated assets, documentation and build configuration. Record the Search rename as cross-platform. Compare task outcomes alongside source counts. Reuse alone cannot establish usability or effort.

### Preliminary B working tree before Search and Filters corrections, 20 December 2026

Using the inventory rules in memory against 2ef6988, 55 of 73 A source files were unchanged (75.34%). Seven of 17 components were unchanged including templates and styles (41.18%). All four original services matched (100%). Four new source files implement the navigation component and style, shared navigation data and platform service. The 18 modified files include the Search rename. Changed components can still share logic and templates. Counts measure exact matches under the normalization rules, not the fraction of reusable logic or development time saved. Recompute against the final B commit before reporting thesis results.


The Android 17 local network permission is a development connectivity adjustment. Account for it separately from UI work, and use the same network conditions for A and B.
