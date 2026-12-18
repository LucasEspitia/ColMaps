# One Angular application, two builds

The Angular application builder uses the same main.ts, five lazy routes, shared components, HttpClient services, Taiga UI, Tailwind styles, icons, public images and MapLibre worker modules for both targets. The existing SSR entry, request-based route rendering, cookie preferences and web hydration remain enabled for production and development. The server output mode is set on those configurations so it never enters the mobile build.

`npm run build:mobile` selects the mobile configuration. It disables server entry, SSR and prerendering, substitutes environment.mobile.ts and omits hydration providers. The build checks index.html and both MapLibre modules. Capacitor serves the browser directory at the local root. There is no remote server.url or Node runtime in the app. Map initialization still uses afterNextRender. Check WebGL and worker loading on each device. Cookie storage, insets, backgrounding and the WebView history stack require device tests.

## API boundary

Web uses relative /api, routed through the existing development proxy or production reverse proxy. Native builds default to https://colmaps.com/api. To target a different HTTPS installation, set the public URL including the API prefix before building or syncing:

```powershell
$env:COLMAPS_API_URL = 'https://staging.example.org/api'
npm run sync:android
Remove-Item Env:COLMAPS_API_URL
```

The example host is a placeholder. The script rejects plaintext, credentials, query strings and fragments. Never put secrets in the bundle. The endpoint must be reachable with a trusted certificate from the device. Device localhost denotes the WebView origin. Neither the POI nor the quality service changes HTTP client, errors or backend.

The inspected Nest bootstrap and nginx routes do not configure cross-origin access. GET probes to the public POI endpoint returned 200 without Access-Control-Allow-Origin for both default Capacitor origins. A successful curl response alone does not grant WebView access. Recheck both origins after any separately reviewed API change:

```sh
curl -sS -D - -o /dev/null -H 'Origin: https://localhost' 'https://colmaps.com/api/poi?bbox=-74.09,4.58,-74.08,4.6'
curl -sS -D - -o /dev/null -H 'Origin: capacitor://localhost' 'https://colmaps.com/api/poi?bbox=-74.09,4.58,-74.08,4.6'
```

For browser HTTP, authorize only the exact tested origins on the required public read endpoints in **one** layer. Return the matching origin and Vary: Origin on allowed responses, including errors. Support OPTIONS only where needed. Keep existing validation, rate limits and authentication. Avoid wildcard origins, arbitrary reflection and credentialed requests. Origins are not identity. Verify a disallowed origin receives no permission. No production changes were made.
