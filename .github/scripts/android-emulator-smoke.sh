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
install_succeeded=false
for attempt in 1 2 3; do
  if adb install -r "$APK"; then
    install_succeeded=true
    break
  fi
  echo "APK install attempt $attempt failed; checking emulator and package manager before retry"
  if [[ "$attempt" -lt 3 ]]; then
    # A transient emulator-side Binder/package-service disconnect can break one
    # adb install stream even after boot_completed. Reconnect adb and wait for
    # the package manager to answer before sending the APK again.
    adb reconnect || true
    sleep 10
    package_ready=false
    for recovery_attempt in $(seq 1 30); do
      if adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\\r' | grep -qx "1" \\
        && adb shell cmd package list packages >/dev/null 2>&1; then
        package_ready=true
        break
      fi
      sleep 2
    done
    if [[ "$package_ready" != "true" ]]; then
      echo "Package manager did not recover after install attempt $attempt"
    fi
  fi
done
if [[ "$install_succeeded" != "true" ]]; then
  echo "FLEXY AI APK installation failed after 3 attempts"
  adb logcat -d -t 2000 || true
  exit 1
fi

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

echo "PASS: FLEXY AI installed and launched on Android emulator (PID $pid)"
