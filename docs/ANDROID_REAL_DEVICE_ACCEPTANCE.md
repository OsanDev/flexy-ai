# FLEXY AI Android real-device acceptance checklist

This checklist is the final functional gate before calling the Android app release-ready.

## Build under test

- Branch: `build/complete-project`
- Source commit: `cf2a01fc38bb8c74d169689b4923160a3b523185`
- Artifact: `flexy-ai-android-debug`
- Package ID: `com.flexyai.editor`
- Build type: debug APK (not a Play Store release)

## Test on a physical Android device

1. Install the APK and launch FLEXY AI.
2. Register a test account or sign in with an account created for testing.
3. Confirm the session remains active after navigating between screens and reopening the app.
4. Create a project and confirm it appears in the project list after restarting the app.
5. Import a short video that you own or have permission to use.
6. Confirm the imported media appears in the project and its duration/preview load.
7. Make a simple timeline edit, such as trimming a clip or moving it.
8. Save the project, leave the editor, reopen it, and confirm the edit remains.
9. Export an MP4 using a modest resolution suitable for the device.
10. Play the exported MP4 on the device and confirm picture, duration, and audio.
11. Sign out and confirm protected project/media screens require authentication.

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
