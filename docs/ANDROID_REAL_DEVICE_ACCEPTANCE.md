# FLEXY AI Android real-device acceptance checklist

This checklist is the final functional gate before calling the Android app release-ready.

## Latest automated build under test

- Branch: `feature/production-editor-shell`
- Application source commit reviewed: `4ac5d24e04d0ce969ca09f1036efb9bed03219e4` (2026-12-22 verification commit; PR remains draft and unmerged).
- Android emulator workflow: https://github.com/OsanDev/flexy-ai/actions/runs/51069162208 (push) and https://github.com/OsanDev/flexy-ai/actions/runs/51069170733 (pull request) — build, install, launch, and sign-in screen rendering passed on that exact commit.
- Package ID: `com.flexyai.editor`
- Build type: debug APK (not a signed Play Store release).
- Emulator evidence: Android debug build, emulator installation and launch checks passed. This is not physical-device evidence.

## Test on a physical Android device

1. Open the Android workflow run and download its APK artifact from the Artifacts section. GitHub may require you to sign in.
2. Extract the downloaded artifact ZIP and locate the APK.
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
- Production security, privacy, accessibility, and operational review remains necessary before public release.
