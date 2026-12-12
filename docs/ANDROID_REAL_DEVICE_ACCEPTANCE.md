# FLEXY AI Android real-device acceptance checklist

This checklist is the final functional gate before calling the Android app release-ready.

## Build under test

- Branch: `integration/release-candidate`
- Source commit: `190ebaabf825641b566915f757f6ca0b6fa96761`
- Workflow run: https://github.com/OsanDev/flexy-ai/actions/runs/48961426879
- Artifact: `flexy-ai-android-debug` (artifact ID `16610982907`)
- Artifact download: https://github.com/OsanDev/flexy-ai/actions/runs/48961426879/artifacts/16610982907
- Artifact expiry: 2026-12-26
- SHA-256: `4cdd8f9d89bcb8dcde47d00cb2a06d16c4828fc16018270a55a3e6bf918546fd`
- Package ID: `com.flexyai.editor`
- Build type: debug APK (not a Play Store release)

## Test on a physical Android device

1. Download the APK artifact from the workflow run above. GitHub may require you to sign in.
2. Extract the downloaded artifact ZIP and locate `app-debug.apk`.
3. Install the APK on the Android device. If Android blocks installation, use the device's normal permission flow for installing an app from the browser or file manager you used. Do not disable device security globally.
4. Launch FLEXY AI.
5. Register a test account or sign in with an account created for testing.
6. Confirm the session remains active after navigating between screens and reopening the app.
7. Create a project and confirm it appears in the project list after restarting the app.
8. Import a short video that you own or have permission to use.
9. Confirm the imported media appears in the project and its duration/preview load.
10. Make a simple timeline edit, such as trimming a clip or moving it.
11. Save the project, leave the editor, reopen it, and confirm the edit remains.
12. Export an MP4 using a modest resolution suitable for the device.
13. Play the exported MP4 on the device and confirm picture, duration, and audio.
14. Sign out and confirm protected project/media screens require authentication.

## Record each result

For each step, record **PASS**, **FAIL**, or **NOT TESTED**. For a failure, include:
- Android version and device model.
- Step number and the action immediately before the failure.
- Exact error text, if any.
- Whether retrying changes the result.

Do not include passwords, session cookies, CSRF tokens, API keys, or private media in bug reports.

## Release gates still separate from this checklist

- A successful emulator build/install/launch is not proof of physical-device compatibility.
- This debug APK is not a signed Play Store release artifact.
- Release signing must use protected CI secrets or a secure local keystore workflow. Never commit keystores or paste signing passwords into chat.
- A production security, privacy, accessibility, and operational review remains necessary before public release.
