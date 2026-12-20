# ColMaps mobile integration · RQ1

[Architecture and API](architecture.md) · [Android](android.md) · [iOS](ios.md) · [Validation](validation.md) · [Reuse inventory](code-reuse.md)

## RQ1 comparison

Both scenarios start at 2ef6988c69f346ccd6a1368ac3318f61a927ff40. Keep u/espitia/mobile/only-responsive-ui unchanged for A. Use u/espitia/mobile/native-ui for B. Both run Angular in Capacitor WebViews. Use the same API and dataset. See [comparison method](code-reuse.md) and [device checks](validation.md).

## Select the API

From the repository root, configure the local .env from .env.example and start Docker Desktop with a populated PostGIS database. Run `docker compose up -d db backend`. Check `docker compose port backend 3000` and `docker compose exec backend printenv CORS_ALLOWED_ORIGINS`. Restart with `docker compose up -d backend` after editing .env. PostgreSQL is published on host loopback only. NestJS listens on 0.0.0.0:3000 inside Docker. Keep the host API port behind your development firewall.

Use Node 24.22.1 or later within major 24. Run `npm ci` once in `frontend/`. Run all commands below there.

| Target | Commands in order | API |
| --- | --- | --- |
| Local web | `npm run start` | `/api` via the Angular proxy to local NestJS |
| SSR website | `npm run build` | `/api` via the existing reverse proxy |
| Android emulator, debug | `npm run build:mobile:dev` ? `npx cap sync android` ? `npx cap open android` | `http://10.0.2.2:3000/api` |
| Android production | `npm run build:mobile` ? `npx cap sync android` | `https://colmaps.com/api` |
| iOS production on macOS | `npm run build:mobile` ? `npx cap sync ios` ? `npx cap open ios` | `https://colmaps.com/api` |

On a fresh Android checkout run `npm run presync:android` once to restore the Gradle wrapper before opening Studio. The dev build and `npm run sync:android` already do this.

**Check before generating an APK.** Each mobile build replaces `dist/mobile/browser`. Raw `npx cap sync android` copies the last build, including its API. After syncing, inspect `android/app/src/main/assets/public/api-target.json` and `android/app/src/main/assets/capacitor.config.json`. Production requires the public URL, `emulator: false` and HTTPS. Run `npm run sync:android` or `npm run sync:ios` to rebuild production and sync in one step. A Capacitor pre-copy hook rejects emulator output for iOS. Use a debug build on the emulator and check the POI request in Chrome WebView inspection. See [network restrictions](architecture.md).

The npm registry reported stable 9.2.0 for core, CLI, Android and iOS. All four are pinned. The CLI declares Node >=24, and both platform packages require core ^9.2.0. Recheck with `npm view @capacitor/cli@latest version engines` and `npm ls @capacitor/cli @capacitor/core @capacitor/android @capacitor/ios`. See [official requirements](https://capacitorjs.com/docs/getting-started/environment-setup) and the [9.x migration guide](https://capacitorjs.com/docs/updating/9-0).
