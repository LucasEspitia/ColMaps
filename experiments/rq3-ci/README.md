# RQ3 isolated CI stack

This stack builds the production Angular SSR and NestJS images using the deployment Dockerfiles. It reuses the deployment Nginx HTTP configuration to serve SSR and forward `/api` on the same origin. Only Nginx publishes a port, bound to loopback. The API and PostGIS use private Compose networks, and the database uses a project-scoped disposable volume and test-only credentials.

## Start, verify, and clean up

Run from the repository root with Docker Compose v2 or newer and the Node version in `.nvmrc`.

```sh
docker compose -f experiments/rq3-ci/compose.yml up --build --wait --wait-timeout 120
node experiments/rq3-ci/smoke.mjs
docker compose -f experiments/rq3-ci/compose.yml down --volumes
```

The smoke check verifies the raw server-rendered home heading, PostGIS-backed API health, viewport and category filtering, and the museum detail with metadata read from `osm_features`. All requests go through `http://127.0.0.1:18080`. If that port is in use, set `RQ3_HTTP_PORT` and pass the matching loopback URL as the argument to `smoke.mjs`. Before teardown, use `docker compose -f experiments/rq3-ci/compose.yml logs --no-color` to diagnose a failure.

## Playwright

After starting the stack and running the HTTP smoke checks, install the locked test dependencies and their matching Chromium headless shell from this directory.

```sh
npm ci
npx playwright install --only-shell chromium
npm run test:e2e
```

On Linux, add `--with-deps` to install browser system dependencies. Set `RQ3_BASE_URL` if you selected a different loopback port. The exact Playwright version in the lockfile selects Chromium Headless Shell 145.0.7632.6 (revision 1208). Tests use one worker, no retries, a fixed viewport and locale, and software WebGL.

The navigation test checks the raw SSR HTML and follows the home CTA to discovery. The map test supplies a minimal background style for the OpenFreeMap style request, then exercises the real MapLibre canvas, local boundary data, Nginx, NestJS, and PostGIS. It checks the mainland viewport, applies the museum filter, clicks the rendered museum to read joined OSM metadata, and verifies that moving to the islands produces an empty filtered viewport. Only the external basemap style is supplied by the test.

The HTML report is in `playwright-report/`. The JSON report and retained failure traces are in `test-results/`.

## Lighthouse CI

Lighthouse CI 0.16.1 uses Lighthouse 13.6.0 from the lockfile and full Chrome for Testing 145.0.7632.6 (Playwright Chromium revision 1208). The collector selects the executable from the pinned Playwright package. It verifies the SSR title and HTTP response for `/` and `/about` through Nginx before starting the audits. The map route and its external tiles are outside this audit.

Run from this directory with the isolated stack healthy. Keep browser workloads sequential. On Linux use `--with-deps` when installing Chromium if the system browser dependencies are missing.

```sh
npx playwright install chromium
npm run test:e2e
npm run lighthouse:collect
npm run lighthouse:assert
```

[Lighthouse configuration](lighthouserc.cjs) collects three cold navigation samples per URL with the desktop preset, a 1280 × 900 CSS-pixel viewport, DPR 1, and locale `en-US`. Simulated throttling uses 40 ms RTT, 10,240 Kbps throughput, and a 1× CPU multiplier. Lighthouse CI launches headless Chrome with `--no-sandbox` on the isolated runner. The four reported categories are Performance, Accessibility, Best Practices, and SEO.

The preliminary assertions evaluate the median score per URL. Local calibration observed minimum route medians of 96 Performance, 95 Accessibility, 100 Best Practices, and 82 SEO. The corresponding floors are 85 (warning), 90, 95, and 75 (errors). The headroom allows for clean-run variation. Recalibrate from clean hosted evidence before scoring RQ3.

The `.lighthouseci/` artifact contains the raw JSON and HTML for every sample, the assertion results, and `summary.json` with category scores, FCP, LCP, Speed Index, TBT, CLS, and timing and host metadata. The raw JSON also records effective Lighthouse settings and request-level details. Scores and timing can vary with runner CPU, browser startup and rendering, operating system, and loopback SSR response time. These are desktop lab navigations. They do not measure production networking, real-user responsiveness, or map performance.

## GitHub Actions

`ColMaps Advanced CI` runs the baseline frontend and backend checks, then installs the pinned browser, builds and starts this stack, and runs HTTP smoke checks, Playwright, and Lighthouse CI sequentially. Cleanup and artifact uploads run after failures. The workflow uploads Playwright reports, available failure traces, and Compose logs separately from Lighthouse reports and assertion results. The baseline workflow is independent.

For a smoke-only job, use the following Bash block after checkout and setup-node using `.nvmrc`. Set a job timeout to bound image builds as well as stack startup. The block preserves the failure exit code, prints Compose logs on error, and removes only the resources belonging to that run's Compose project.

```bash
set -euo pipefail
project="colmaps-rq3-${GITHUB_RUN_ID}-${GITHUB_RUN_ATTEMPT}"
compose=(docker compose -f experiments/rq3-ci/compose.yml -p "$project")

cleanup() {
  status=$?
  if (( status != 0 )); then
    "${compose[@]}" logs --no-color || true
  fi
  "${compose[@]}" down --volumes || { if (( status == 0 )); then status=1; fi; }
  exit "$status"
}
trap cleanup EXIT

"${compose[@]}" up --build --wait --wait-timeout 120
node experiments/rq3-ci/smoke.mjs
```

## Fixture and scope

On a fresh volume, the PostGIS image enables the extension, runs the repository's two POI SQL migrations, then loads `fixture.sql`. Initialization scripts run once per volume. Use `down --volumes` before recreating the stack after fixture or schema changes.

| Synthetic identity | Category | Location |
| --- | --- | --- |
| `N/900001` RQ3 Museum | `museums_culture` | Inside the smoke-test viewport, with joined description, address, and wheelchair metadata |
| `N/900002` RQ3 Cafe | `food_drink` | Inside the viewport, excluded by the museum category filter |
| `N/900003` RQ3 Outside Museum | `museums_culture` | Outside the viewport |

This fixture covers the POI read path. The quality-dashboard schema and seed are outside Phase 1. The stack uses no PBF download, production credentials, production volumes, or RQ2 fixtures. Image tags follow the existing deployment configuration and can resolve to newer image builds over time. Record resolved image digests before timed RQ3 runs.
