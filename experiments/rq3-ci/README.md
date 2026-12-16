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

## Lighthouse CI on the GIS route

Lighthouse CI 0.16.1 uses Lighthouse 13.6.0 from the lockfile and full Chrome for Testing 145.0.7632.6 (Playwright Chromium revision 1208). The default audit target is the SSR route `/map`. Set `RQ3_LIGHTHOUSE_HOME=1` to include `/` as a secondary reference, or select the home reference input on a manual workflow run. The collector checks the HTTP response and SSR title of each requested route through Nginx.

Run from this directory with the isolated stack healthy. Perform the smoke checks and Playwright on a fresh database before loading the additional Lighthouse fixture. On Linux, add `--with-deps` when installing Chromium if system browser dependencies are missing.

```sh
npx playwright install chromium
node smoke.mjs
npm run test:e2e
docker compose exec -T db psql -X -v ON_ERROR_STOP=1 -U rq3 -d colmaps_rq3 < map-audit-fixture.sql
npm run lighthouse:collect
npm run lighthouse:assert
```

The original three POIs cover exact interaction assertions. They provide limited coverage of GeoJSON serialization and rendering with multiple features. The audit seed adds 96 synthetic POIs across eight mainland clusters and four categories after Playwright, giving the initial viewport 99 known features. This fixture represents a bounded multi-feature viewport. It does not represent nationwide database size, production density, or spatial query scaling.

[Lighthouse configuration](lighthouserc.cjs) retains three navigation samples per URL, the desktop preset, a 1280 × 900 CSS-pixel viewport, DPR 1, locale `en-US`, and simulated throttling at 40 ms RTT, 10,240 Kbps throughput, and 1× CPU. Lighthouse launches the pinned headless browser with software WebGL so the test is independent of a physical GPU. The browser context supplies the same minimal style as Playwright, blocks other external HTTP requests, and disables HTTP caching through request interception. Lighthouse resets storage between navigations and reuses the browser. The 25-second post-load observation window captures the canvas reveal that the default window missed. The four scored categories are Performance, Accessibility, Best Practices, and SEO.

The audit includes SSR, hydration, MapLibre startup and worker loading, the real local boundary and mask (about 23 MB of decoded GeoJSON), and the first unfiltered viewport request through NestJS and PostGIS. Each raw report must contain a successful stylesheet, worker, boundary and viewport request plus the `rq3:map-canvas-visible` User Timing mark. The mark records when the app reveals its canvas after rendering the mask. It is separate from LCP and does not measure when every marker paints. The collector replays the recorded viewport after measurement and checks for 99 features. These checks reject a navigation that ended on a loading screen or missed the fixture.

External vector tiles, glyphs, sprites and their network delays are excluded. Panning, category changes, POI details, and the islands transition are exercised by Playwright outside the Lighthouse measurements. The fixture style cannot represent a fully styled production map. Host CPU, software rendering, and local SSR or database scheduling can still vary. These are desktop lab navigations rather than production or real-user measurements.

Three clean local map samples scored 40–60 Performance, 100 Accessibility, 100 Best Practices, and 82 SEO. The preliminary median floors per URL are 30 (Performance warning), 95, 95, and 75 (errors). The ten-point Performance margin below the local median reflects observed variation, including CLS from 0.002 to 0.445. Carry the raw report distribution forward when freezing the experimental protocol.

The `.lighthouseci/` artifact contains raw JSON and HTML for every sample, assertion results, and `summary.json` with category scores, lab metrics, timing and host metadata, and map evidence.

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

## Experimental protocol

See [Phase 4A](phase4a/PROTOCOL.md) for the scenario definitions, qualification checks, fixed detection policy, and evidence collection commands.
