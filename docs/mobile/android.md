# Android setup and validation

Use the [official Android environment](https://capacitorjs.com/docs/android). The Android build uses Gradle 9.8.2, AGP 9.4.1, SDK 37.0 and Build Tools 36.0.0. The generated project targets 37 and supports API 26+. The wrapper uses the smaller official bin archive, its published SHA-256 and a 120s timeout after the all archive timed out.

The checked-in `android/gradle/gradle-daemon-jvm.properties` selects JDK 25 for the Gradle daemon. Capacitor keeps Java source and bytecode compatibility at 21. From `frontend/` on Windows, use a JDK 25 installation and your SDK directory. The example uses the JDK bundled with Android Studio. Adjust the paths if needed.

```powershell
$env:JAVA_HOME = "C:\Program Files\Android\Android Studio\jbr"
$env:ANDROID_HOME = "$env:LOCALAPPDATA\Android\Sdk"
& "$env:JAVA_HOME/bin/java.exe" -version
& "$env:ANDROID_HOME/platform-tools/adb.exe" devices
& "$env:ANDROID_HOME/emulator/emulator.exe" -list-avds
npm ci
npm run sync:android
npx cap doctor android
Set-Location android
.\gradlew.bat --version
.\gradlew.bat assembleDebug --no-daemon
Set-Location ..
```

The initial scaffold used `npm run build:mobile` and `npx cap add android` once. Do not repeat add on checkout. The pre-sync script uses system tar to restore the wrapper JAR from the lockfile-pinned official CLI archive. PNG resources are template assets. Gradle caches, signing material, SDK paths, APKs, synced assets and that JAR are ignored. On macOS or Linux use `./gradlew assembleDebug`. Where a managed Windows machine requires the system trust store, this run used `NODE_USE_SYSTEM_CA=1` for npm and `JAVA_TOOL_OPTIONS=-Djavax.net.ssl.trustStoreType=Windows-ROOT -Djavax.net.ssl.trustStore=NONE` for Gradle. No TLS validation was disabled.

## Emulator

For the local Docker API, run `npm run build:mobile:dev` followed by `npx cap sync android` in frontend and run the debug variant again from Android Studio. A web asset refresh alone cannot update Android permissions.

On Android 17 (API 37) and later, allow local network access when the emulator build prompts you. The WebView inherits the app permission. Only the emulator debug manifest declares ACCESS_LOCAL_NETWORK. If previously denied, check ColMaps permissions in Android Settings and reopen the map. A WebView error of ERR_LOCAL_NETWORK_PERMISSION_MISSING indicates that Android blocked the request before NestJS could respond. See [Android local network protections](https://developer.android.com/privacy-and-security/local-network-permission).

The host had a Google APIs x86_64 API 35 image, WHPX and no AVD. Google's command-line tools were extracted under the SDK's cmdline-tools/latest after checksum verification. The test used a temporary AVD directory. Set the same ANDROID_AVD_HOME in both terminals if overriding the default. Use a fresh name, a free port and an isolated emulator.

```powershell
$env:ANDROID_AVD_HOME = Join-Path $env:TEMP 'colmaps-rq1-tools/avd'
New-Item -ItemType Directory -Force $env:ANDROID_AVD_HOME
'no' | & "$env:ANDROID_HOME/cmdline-tools/latest/bin/avdmanager.bat" create avd -n ColMapsRQ1 -k 'system-images;android-35;google_apis;x86_64' -d pixel_5
& "$env:ANDROID_HOME/emulator/emulator.exe" -avd ColMapsRQ1 -no-window -no-audio -no-snapshot -gpu swiftshader_indirect -port 5580 -memory 2048
```

From the repository root in another terminal, wait for sys.boot_completed = 1.

```powershell
$adb = "$env:ANDROID_HOME/platform-tools/adb.exe"
& $adb -s emulator-5580 shell getprop sys.boot_completed
& $adb -s emulator-5580 install -r frontend/android/app/build/outputs/apk/debug/app-debug.apk
& $adb -s emulator-5580 shell am start -W -n com.colmaps.app/.MainActivity
$webpid = & $adb -s emulator-5580 shell pidof com.colmaps.app
& $adb -s emulator-5580 forward tcp:9228 "localabstract:webview_devtools_remote_$webpid"
```

## Device checks

In Chrome device inspection select the debug WebView on this emulator. Check Home → Try It → Android Back (KEYCODE_BACK), then open Map from Home. Inspect direct network errors **before** enabling the relay. Test at default preferences, north up, portrait, with no POI selected. Wait for the map to finish rendering. The local NestJS API must run on port 3000 with Colombia data. From root run:

```powershell
node experiments/rq1/scripts/verify-android.mjs
```

The script attaches to this debug WebView via CDP. It redirects only matching POI GETs to localhost:3000 in the host test process, simulates the exact allowed origin on responses and injects one 429. The app still uses its normal HTTP client. This isolates gestures, filters and selection from external connectivity. It is excluded from the app. Compare the recorded bounding boxes, counts and detail response in [the result](../../experiments/rq1/results/android-relay-results.json). Reopen Map with a fresh camera before each run.

Rotate and open filters, switch back to portrait and test Menu → Accessibility → 130%, Increased, High contrast. Background and resume. Check that the canvas context still responds, then reset preferences.

```powershell
& $adb -s emulator-5580 shell settings put system accelerometer_rotation 0
& $adb -s emulator-5580 shell settings put system user_rotation 1
& $adb -s emulator-5580 shell settings put system user_rotation 0
& $adb -s emulator-5580 shell settings put system accelerometer_rotation 1
& $adb -s emulator-5580 shell input keyevent KEYCODE_HOME
& $adb -s emulator-5580 shell am start -W -n com.colmaps.app/.MainActivity
& $adb -s emulator-5580 forward --remove tcp:9228
& $adb -s emulator-5580 emu kill
```

The original activity left the app on Back after client navigation. MainActivity now delegates to WebView history when available and Android otherwise. No custom lifecycle hook or extra plugin was needed for resume.
