# One Angular Application, Two Build Targets

ColMaps uses a single Angular application to support web, Android, and iOS platforms.

Both build targets share the same application entry point, routing configuration, Angular components, HTTP services, domain models, Taiga UI components, Tailwind CSS styles, static assets, and MapLibre GL JS integration.

The architecture separates platform-specific build requirements without duplicating application functionality.

## Web and Mobile Builds

### Web Build

The web application preserves its existing Angular Server-Side Rendering (SSR) architecture, including:

- Request-based route rendering.
- Server-side entry points.
- Cookie-based accessibility preferences.
- Client hydration.
- Existing API routing through the development proxy or production reverse proxy.

These capabilities remain available in the corresponding web build configurations.

### Mobile Build

The mobile build produces a browser-only Angular application suitable for packaging with Capacitor.

It:

- Disables SSR and prerendering.
- Excludes server-side entry points.
- Uses the mobile environment configuration.
- Excludes server-specific hydration providers.
- Preserves shared Angular components, routing, services, and application logic.
- Packages the required static assets and MapLibre modules.

Capacitor loads the compiled application from its local WebView origin. No Node.js runtime or remotely hosted frontend is required.

Map initialization continues to use Angular's `afterNextRender` lifecycle mechanism.

Platform-specific behaviors, including WebGL rendering, map gestures, WebView navigation, storage persistence, screen insets, and application lifecycle transitions, require validation on supported devices.

## API Configuration

Angular supplies environment.apiUrl through API_BASE_URL to the shared PoiService and QualityService. Web keeps /api and SSR. The dev proxy uses BACKEND_URL (default http://127.0.0.1:3000, http://backend:3000 in Compose). Mobile disables SSR only for its own browser output. The mobile configuration selects environment.mobile.ts. The additional emulator configuration replaces it with environment.mobile-dev.ts. The [build commands](README.md) check the selected URL in compiled JS and record it with the assets. COLMAPS_API_URL is retired. Client settings are public.

## Cross-Origin Resource Sharing

Local CORS_ALLOWED_ORIGINS=http://localhost:4200,http://localhost allows the Angular origin and the HTTP Android debug origin. The deployment example uses https://localhost,capacitor://localhost for Android and iOS. Web uses the same origin in production. Verify the actual iOS origin in Safari and check the running VPS environment and response headers separately. Examples do not establish live configuration. CORS controls browser access and provides no authentication. Rate limits still apply.

For the [Android emulator](https://developer.android.com/studio/run/emulator-networking-address), Capacitor uses an HTTP local origin for emulator assets to avoid HTTPS mixed content. Gradle includes src/emulator only in debug with those assets. The [network security configuration](https://developer.android.com/privacy-and-security/security-config) allows cleartext only to 10.0.2.2 (host level, all ports). Release preparation rejects emulator or missing target metadata. Rebuild and sync production before release. Changing schemes separates WebView origin storage.

Physical devices and iOS do not use this emulator alias. For future iOS development verify Mac loopback reachability from Simulator or use a trusted HTTPS endpoint reachable over the LAN on hardware. Validate ATS, certificates and CORS on macOS before adding a local target.

## Shared Application Logic

The web and native builds reuse the same:

- POI retrieval and filtering logic.
- Angular HTTP services.
- Domain models and API response contracts.
- GeoJSON processing.
- MapLibre integration.
- Shared application components.
- Error-handling mechanisms.

Platform-specific adaptations should be introduced only when required by functional compatibility or mobile usability.

This separation supports the RQ1 evaluation by enabling the identification and measurement of shared, adapted, and platform-specific application code.

## Validation Requirements

Both builds must be verified independently.

Web validation includes SSR compilation, route rendering, hydration, API connectivity, and existing regression tests.

Mobile validation includes browser-bundle generation, Capacitor synchronization, native compilation where supported, network connectivity, map interactions, and device-specific behavior.

Successful compilation does not establish native functional compatibility. Android and iOS behavior must be reported according to the environments actually tested.

## Adaptive presentation in scenario B

PlatformService checks the browser platform before calling Capacitor.isNativePlatform(). Browser width alone never activates the native shell. The shared navigation model uses Search on web and mobile. The /search route is unchanged. Quality remains unlinked.

The native Angular shell replaces the navbar and footer with four destinations in a bottom bar or landscape rail. Settings reuses the accessibility drawer at full width to preserve the active route and map. The existing compact toolbar also serves tablets. Native handles add touch and button actions to category and style dialogs and the two-state POI preview. Mobile HTML opts into viewport-fit=cover.

Android MainActivity sends a cancelable colmapsback event before navigating WebView history. Settings, map dialogs and selected places can consume Back. iOS uses Angular controls without the Android callback. No new plugin, GPS or notifications are required.
