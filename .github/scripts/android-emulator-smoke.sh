#!/usr/bin/env bash
set -euo pipefail

APK="frontend-reference/apps/web/android/app/build/outputs/apk/debug/app-debug.apk"
PACKAGE="com.flexyai.editor"

if [[ ! -f "$APK" ]]; then
  echo "APK not found: $APK"
  exit 1
fi

echo "Waiting for Android emulator..."
adb wait-for-device

booted=""
for attempt in $(seq 1 120); do
  booted="$(adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r' || true)"
  if [[ "$booted" == "1" ]]; then
    break
  fi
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
installed=false
for attempt in 1 2 3; do
  if adb install -r "$APK"; then
    installed=true
    break
  fi
  echo "APK installation attempt $attempt failed; reconnecting and retrying"
  adb reconnect offline || true
  adb wait-for-device
  sleep 15
done

if [[ "$installed" != "true" ]]; then
  echo "FLEXY AI APK installation failed after retries"
  adb logcat -d -t 2000 || true
  exit 1
fi

echo "Launching FLEXY AI..."
adb shell monkey -p "$PACKAGE" 1

launched=false
for attempt in $(seq 1 60); do
  if adb shell pidof "$PACKAGE" >/dev/null 2>&1; then
    launched=true
    break
  fi
  sleep 2
done

if [[ "$launched" != "true" ]]; then
  echo "FLEXY AI process did not start"
  adb logcat -d -t 2000 || true
  exit 1
fi

if ! adb shell dumpsys activity activities | grep -q "$PACKAGE"; then
  echo "FLEXY AI process started but its activity was not confirmed"
  adb logcat -d -t 2000 || true
  exit 1
fi

echo "PASS: FLEXY AI installed and launched on Android emulator"
