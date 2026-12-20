# Functional validation · 18 December 2026

Windows x64, Node 24.22.1, Angular 22, Chrome 158.0.8127.108, local NestJS/PostGIS. Android 15 API 35 Google APIs x86_64 emulator, Pixel 5 profile, WHPX, software GPU and Android System WebView 124.0.6367.219. Debug APK, com.colmaps.app, version 1.0, min API 26 and target API 37. No physical device, macOS or Xcode. BLOCKED means an unmet dependency prevented execution. NOT TESTED means there was no corresponding check. The Android result is from a native emulator, never extrapolated from Chrome.

| Feature | Web | Android | iOS |
|---|---|---|---|
| Startup | PASS | PASS | BLOCKED |
| Navigation and history | PASS | PASS | BLOCKED |
| Home | PASS | PASS | BLOCKED |
| Search and category selection | PASS | PASS | BLOCKED |
| MapLibre initialization and attribution | PASS | PASS | BLOCKED |
| Map pan | PASS | PASS | BLOCKED |
| Pinch zoom and two-finger rotation | NOT TESTED | PASS | BLOCKED |
| POI filter controls | PASS | PASS | BLOCKED |
| POI selection with local API | PASS | PASS (relay) | BLOCKED |
| POI details with local API | PASS | PASS (relay) | BLOCKED |
| API connectivity using configured origin | PASS (local proxy) | FAIL (public endpoint) | BLOCKED |
| Accessibility drawer, scaling, spacing | PASS | PASS | BLOCKED |
| High-contrast basemap | NOT TESTED | FAIL | BLOCKED |
| Portrait and landscape | PASS | PASS | BLOCKED |
| Rate limit and retry | PASS (injected 429) | PASS (relay, injected 429) | BLOCKED |
| Background and resume | NOT TESTED | PASS | BLOCKED |
| System insets | NOT TESTED | PASS (tested profile only) | BLOCKED |
| Virtual keyboard | NOT TESTED | NOT TESTED | BLOCKED |

## Browser evidence

[Run output](../../experiments/rq1/results/browser-results.json). From frontend run `npm run lint`, `npm test -- --watch=false`, `npm run build` and `npm run build:mobile`. Lint passed, 189/189 tests passed in 20 files, both builds passed. npm ci --dry-run --offline validated the lockfile. npm warned about four dependency install scripts, Vitest reported Taiga chart source map warnings, and Gradle warned about future deprecations. No script approval policy was changed. Before the explicit API targets replaced the override, a build with COLMAPS_API_URL=https://mobile-test.invalid/api/ placed that URL in the mobile JS. Sync then rebuilt the default bundle.

Start the production SSR output locally from frontend in PowerShell:

```powershell
$env:NG_ALLOWED_HOSTS='localhost'
$env:PORT='4272'
node dist/frontend/server/server.mjs
```

Without the local host allowance Angular rejected requests with 400. Retesting with the same permitted host as the existing reverse proxy setup passed. The runner starts a second, temporary static file server on 4273. From another terminal at the repository root with the existing API on 3000, Chrome installed and Playwright available:

```powershell
$env:PLAYWRIGHT_PATH=(Resolve-Path experiments/rq3-ci/node_modules/playwright).Path
node experiments/rq1/scripts/verify-browser.mjs
node experiments/rq1/scripts/inventory.mjs
```

PLAYWRIGHT_PATH may point to any existing Playwright module. Only the installed library was read. No RQ3 test, threshold or report was used or changed. The earlier responsive script was absent from this checkout. The new runner checks all five SSR routes for hydration markers and document overflow at 360×800, 390×844, 430×932, 768×1024, 1024×768, 1440×900 and 800×360, at defaults and 130% text with increased spacing and high contrast. It checks navigation, drawer controls, the About heading and contact action, Search cards, the short landscape panel, the quality success state and the canvas. It forwards same-origin web API calls to the local backend, including real marker and detail responses. It separately serves the browser-only output without SSR and verifies Home → Map, canvas and category URL changes. That smoke check does not establish native API access.

## Android evidence

See [reproduction commands](android.md) and [request trace](../../experiments/rq1/results/android-relay-results.json). Gradle assembleDebug succeeded, then succeeded again offline after the Back fix. ADB installed the debug app and the final cold launch returned Status ok in 3718 ms. The first emulator startup had timed out while the emulator was initializing. The final app title was Home | ColMaps. Android returned from Search to Home with scrollY 0 instead of exiting. The test profile displayed the header below the status bar and attribution above the gesture bar. Portrait WebView 393×778, canvas 393×722. After rotation 802×345, canvas width 802, dialog Done bottom 326. Both orientations fit horizontally.

WebView debugging showed https://localhost, platform android, the packaged worker and shared module, WebGL2, OpenFreeMap Liberty tiles, attribution and category URL changes. The floating action targets measured 57px at 130%. Accessibility controls set scale 1.3, Increased spacing and High contrast. Scale persisted across relaunch. Home key and resume preserved the selected route and an active WebGL context, then filters responded to touch.

Direct public POI requests failed to fetch. A separate native HTTP diagnostic reported a missing certificate trust anchor in this emulator. Neither this diagnostic nor the missing CORS headers proves the cause on every network. The app contains no TLS bypass, HTTP patch or test relay. The dark style failed to load and Liberty was restored. The packaged favicon also produced a non-blocking 404. Recheck certificate chain and origin rules on a clean device and verify the external dark style separately before distribution.

The debug-only relay delivered local PostGIS data and an explicit response origin. With 200 points the test tapped N/113195014, opened Boca Caño La Mesa, expanded and closed its details. The relay test clears the filter before projecting the marker because the first attempt to select a point from the filtered sample missed. Touch pan, pinch and rotation each changed the requested bounds. Longitude span narrowed from about 14.81° to 4.32° on pinch. A simulated 429 exposed Retry, followed by a real 200. In a separate synthetic long-content check, substitute a single point at [-73, 4.2] and 25 repetitions of a sample museum description. Tap its center, expand, swipe upward and close. The card ended at y766 within 778px, internal scrollTop reached 272 and Close removed it.

## Remaining work

Do not treat the relay results as end-to-end public API success. Resolve and retest [API access](architecture.md) without interception. Test real Android hardware, cutouts, system keyboard with an editable field, offline cold start, additional WebView versions, and the entire matrix on iOS. The current search destination fields are disabled. No iOS compatibility is inferred.

## Scenario B device protocol

Repeat on A and B with the same device, OS, WebView, backend snapshot and preferences. Record revision, viewport, orientation, task completion, taps, errors and screenshots separately.

- Check web navigation, footer, SSR and Search at phone and desktop widths.
- On Android and iOS check four destinations, rotation, insets and enlarged text with spacing and contrast enabled.
- Enter Settings from Home and Map. Change a preference, close and verify map position and persistence after relaunch.
- Filter categories, switch styles, select a POI and expand and collapse details by touch and button. Check marker visibility and attribution.
- Check Android Back with each overlay and at the root. Test iOS dismissal separately.

Browser simulations do not establish device success.

### Preliminary local checks, 20 December 2026

Chrome ran the mobile bundle with a simulated Android bridge and external HTTPS requests blocked. Home, Search and About were checked for horizontal overflow at widths 360, 390, 430, 768, 844, 1024 and 1440 with default and 130% root font size. Navigation switched from bottom to side, and Settings filled 390 ? 844. Map layout and filter opening were exercised without live tile or POI validation. Unit tests cover the POI gesture and accessible toggle. Android debug Java compilation used JDK 25. Physical devices, actual WebView gestures, Back, system insets, live marker positioning and iOS remain pending.
### Android emulator follow-up, 20 December 2026

On API 37 with target SDK 37, Docker returned 200 POIs over HTTP from the emulator shell while the installed WebView reported ERR_LOCAL_NETWORK_PERMISSION_MISSING. After installing the updated emulator debug build and accepting the local network permission, the WebView returned 200 features for the test bounding box and the map issued successful HTTP 200 requests to 10.0.2.2:3000. This verifies local API access only. At 411 × 914 the category sheet displayed all 12 choices and Done. Chrome simulation checked Search and Filters at 360, 411, 430, 768 and 844 px with 100% and 130% root font sizes. These checks do not establish physical-device, production API or iOS behavior.
