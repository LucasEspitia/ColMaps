# iOS handoff

Windows has no supported Xcode environment. The pinned iOS npm package and shared config are ready. No native iOS files were generated here. On a Mac with Xcode 27+, command line tools and an iOS 16+ target, run these commands from frontend. See [Capacitor iOS](https://capacitorjs.com/docs/ios).

```sh
npm ci
npm run build:mobile
npx cap add ios
npm run sync:ios
npx cap doctor ios
npx cap open ios
npx cap run ios --list
```

Run add only once, when ios/ does not exist. Use the App scheme and an installed simulator in Xcode, or run `npx cap run ios --target <simulator-id>`. For hardware use an authorized signing team and confirm com.colmaps.app is available. Commit the generated source project and shared dependency metadata after review. Exclude derived data, signing files, local settings and synced web assets. Repeat sync after changes.

Run the [validation matrix](validation.md) independently, including WKWebView worker and tile requests, capacitor://localhost API policy, gesture areas, rotation, focus and resume. No iOS build or execution is claimed.
