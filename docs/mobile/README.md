# ColMaps mobile integration · RQ1

[Architecture and API](architecture.md) · [Android](android.md) · [iOS](ios.md) · [Validation](validation.md) · [Reuse inventory](code-reuse.md)

Use Node 24.22.1 or later within major 24. From `frontend/` run:

```sh
npm ci
npm run build
npm run build:mobile
npm run sync:android
```

Web output is in `dist/frontend`. Mobile output is in `dist/mobile/browser`. Sync rebuilds the mobile output before copying. Public settings are embedded at build time. Review the API origin requirements before distribution. Do not commit the output directories. Use a Mac for iOS.

The npm registry reported stable 9.2.0 for core, CLI, Android and iOS. All four are pinned. The CLI declares Node >=24, and both platform packages require core ^9.2.0. Recheck with `npm view @capacitor/cli@latest version engines` and `npm ls @capacitor/cli @capacitor/core @capacitor/android @capacitor/ios`. See [official requirements](https://capacitorjs.com/docs/getting-started/environment-setup) and the [9.x migration guide](https://capacitorjs.com/docs/updating/9-0).
