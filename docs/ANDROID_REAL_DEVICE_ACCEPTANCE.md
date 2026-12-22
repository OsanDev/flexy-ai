# FLEXY AI Android real-device acceptance checklist

This checklist is the final functional gate before calling the Android app release-ready. Per the current plan, physical-device testing is deferred until automated verification and release preparation are complete.

## Latest automated build under test

- Branch: `test/android-ephemeral-backend-webview` (PR #43; draft and unmerged).
- Verified commit: `d287f53d425a27bf7278cf60665b6e07fe5dddfe`.
- Android PR workflow: https://github.com/OsanDev/flexy-ai/actions/runs/50968169024 — APK build, emulator install/launch, and packaged WebView acceptance passed, including registration, media upload, timeline editing, project persistence after reload/reopen, real MP4 export/download/FFprobe, and debug artifact upload.
- Push-triggered Android workflow: https://github.com/OsanDev/flexy-ai/actions/runs/50968165668 — passed.
- Full CI workflow: https://github.com/OsanDev/flexy-ai/actions/runs/50968169075 — all five jobs passed: dependency audit, frontend typecheck/timeline tests/production build, Docker/reverse-proxy integration, Playwright browser workflow, and backend/real MP4 tests. The backend audit currently has a temporary explicit exception for `CVE-2026-137940`; this is not a fully clean vulnerability audit. Remove the exception and upgrade Pillow once the fixed release is available on PyPI.
- Debug APK artifact: `flexy-ai-android-debug`, artifact ID `17509903149` (expires 2027-01-05).
- Package ID: `com.flexyai.editor`.
- Build type: debug APK (not a signed Play Store release).
- The CI APK is configured to use a disposable HTTPS backend created inside the workflow and shut down at job completion. It is evidence for automated emulator acceptance, not a reusable physical-device test build.

## Physical-device acceptance — deferred

Do not mark this section passed based on emulator results. Run the following only after automated work and release preparation are complete:

1. Install the debug APK on a supported physical Android device.
2. Launch the app and confirm it reaches the expected sign-in/editor entry point.
3. Register a test account or sign in with an account created for testing; verify email delivery must be tested separately with the real configured provider.
4. Confirm the session remains active after navigating between screens and reopening the app.
5. Create a project and confirm it appears in the project list after restarting the app.
6. Import a short video that the tester owns or has permission to use.
7. Confirm the imported media appears in the project and its duration/preview load.
8. Make a simple timeline edit, such as trimming a clip or moving it.
9. Save the project, leave the editor, reopen it, and confirm the edit remains.
10. Export an MP4 using a modest resolution suitable for the device.
11. Play the exported MP4 on the device and confirm picture, duration, and audio.
12. Sign out and confirm protected project/media screens require authentication.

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
