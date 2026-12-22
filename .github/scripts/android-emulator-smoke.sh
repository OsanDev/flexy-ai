#!/usr/bin/env bash
set -euo pipefail

APK="frontend-reference/apps/web/android/app/build/outputs/apk/debug/app-debug.apk"
PACKAGE="com.flexyai.editor"
ACTIVITY="$PACKAGE/.MainActivity"

if [[ ! -f "$APK" ]]; then
  echo "APK not found: $APK"
  exit 1
fi

echo "Waiting for Android emulator..."
adb wait-for-device

booted=""
for attempt in $(seq 1 120); do
  booted="$(adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r' || true)"
  if [[ "$booted" == "1" ]]; then break; fi
  sleep 3
done
if [[ "$booted" != "1" ]]; then
  echo "Android emulator did not finish booting"
  adb logcat -d -t 2000 || true
  exit 1
fi

echo "Waiting for Android package manager..."
package_ready=false
for attempt in $(seq 1 120); do
  if adb shell cmd package list packages >/dev/null 2>&1; then
    package_ready=true
    break
  fi
  sleep 3
done
if [[ "$package_ready" != "true" ]]; then
  echo "Android package manager did not become ready"
  adb logcat -d -t 2000 || true
  exit 1
fi

echo "Installing FLEXY AI APK..."
adb install -r "$APK"

echo "Resolving installed app activity..."
adb shell cmd package resolve-activity --brief "$PACKAGE" || true
echo "Launching FLEXY AI activity..."
launch_output=""
for attempt in 1 2 3; do
  if launch_output="$(adb shell am start -W -n "$ACTIVITY" 2>&1)"; then
    printf '%s\n' "$launch_output"
    if grep -q "Status: ok" <<<"$launch_output"; then break; fi
  fi
  echo "Explicit activity launch attempt $attempt did not confirm success"
  sleep 8
done
if ! grep -q "Status: ok" <<<"$launch_output"; then
  echo "FLEXY AI activity did not report a successful launch"
  adb shell dumpsys package "$PACKAGE" | tail -n 100 || true
  adb logcat -d -t 2000 || true
  exit 1
fi

echo "Waiting for FLEXY AI process and foreground activity..."
app_ready=false
for attempt in $(seq 1 120); do
  pid="$(adb shell pidof "$PACKAGE" 2>/dev/null | tr -d '\r' || true)"
  resumed="$(adb shell dumpsys activity activities 2>/dev/null | grep -E 'mResumedActivity|topResumedActivity' | grep -F "$PACKAGE" || true)"
  if [[ -n "$pid" && -n "$resumed" ]]; then
    app_ready=true
    break
  fi
  sleep 2
done
if [[ "$app_ready" != "true" ]]; then
  echo "FLEXY AI did not remain in the foreground"
  adb shell dumpsys activity activities | tail -n 120 || true
  adb logcat -d -t 2000 || true
  exit 1
fi


echo "Verifying the production sign-in screen is rendered inside Android WebView..."
webview_ready=false
for attempt in $(seq 1 30); do
  if adb shell uiautomator dump /sdcard/flexy-window.xml >/dev/null 2>&1; then
    hierarchy="$(adb shell cat /sdcard/flexy-window.xml 2>/dev/null | tr -d '\r' || true)"
    if grep -Fq "Sign in to continue" <<<"$hierarchy"; then
      webview_ready=true
      break
    fi
  fi
  sleep 2
done
if [[ "$webview_ready" != "true" ]]; then
  echo "Expected sign-in screen was not exposed by Android WebView accessibility hierarchy"
  adb shell uiautomator dump /sdcard/flexy-window.xml || true
  adb shell cat /sdcard/flexy-window.xml || true
  adb logcat -d -t 2500 || true
  exit 1
fi

echo "PASS: FLEXY AI sign-in screen rendered in Android WebView"

echo "Connecting to the packaged Android WebView for full editor acceptance..."
adb forward tcp:9222 "localabstract:webview_devtools_remote_$pid"
for attempt in $(seq 1 30); do
  if curl --fail --silent http://127.0.0.1:9222/json >/dev/null; then break; fi
  if [[ "$attempt" -eq 30 ]]; then
    echo "Android WebView DevTools endpoint did not become available"
    adb logcat -d -t 2500 || true
    exit 1
  fi
  sleep 2
done
(
  cd frontend-reference/apps/web
  node scripts/android-webview-editor-smoke.mjs
)

# Preserve lightweight emulator evidence for debugging and review.
mkdir -p artifacts/android-emulator
adb exec-out screencap -p > artifacts/android-emulator/sign-in-screen.png
adb shell cat /sdcard/flexy-window.xml > artifacts/android-emulator/window-hierarchy.xml
printf "package=%s\npid=%s\nactivity=%s\n" "$PACKAGE" "$pid" "$ACTIVITY" > artifacts/android-emulator/launch-summary.txt

echo "PASS: FLEXY AI installed and launched on Android emulator (PID $pid)"
