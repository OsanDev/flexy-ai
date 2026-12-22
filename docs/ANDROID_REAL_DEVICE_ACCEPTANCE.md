# FLEXY AI Android real-device acceptance checklist

This checklist is the final functional gate before calling the Android app release-ready. Per the current plan, physical-device testing is deferred until automated verification and release preparation are complete.

## Latest automated build under test

- Branch: `fix/production-cors-fail-closed` (PR #44; draft and unmerged).
- Verified commit: `59307f4d74f79bba0c0bce41ac32befb90e83468`.
- Android push workflow: https://github.com/OsanDev/flexy-ai/actions/runs/51023277403 — passed APK assembly, emulator installation/launch, and artifact upload.
- Android PR workflow: https://github.com/OsanDev/flexy-ai/actions/runs/51023287632 — passed APK assembly, emulator installation/launch, and artifact upload.
- Full CI push workflow: https://github.com/OsanDev/flexy-ai/actions/runs/51023277387 — all five jobs passed.
- Full CI PR workflow: https://github.com/OsanDev/flexy-ai/actions/runs/51023287748 — all five jobs passed.
- Package ID: `com.flexyai.editor`.
- Build type: debug APK (not a signed Play Store release).
- Emulator smoke test accepted the app's recoverable offline/session-unavailable UI because no isolated staging backend is configured. Live registration, media upload, and backend API integration were not exercised.
- Artifacts are in each Android Actions run's **Artifacts** section and expire on Jan 5, 2027.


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
