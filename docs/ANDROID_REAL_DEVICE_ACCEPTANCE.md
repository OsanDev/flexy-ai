# FLEXY AI Android real-device acceptance checklist

This checklist is the final functional gate before calling the Android app release-ready. Per the current plan, physical-device testing is deferred until automated verification and release preparation are complete.

## Latest automated build under test

- Branch: `feature/account-deletion-readiness` (PR #45; draft and unmerged).
- Verified commit: `a36dfdcfc794ce067a3df5b1f399c686580e7581`.
- Android push workflow: https://github.com/OsanDev/flexy-ai/actions/runs/51026488036 — passed APK assembly, emulator installation/launch, and artifact upload.
- Full CI push workflow: https://github.com/OsanDev/flexy-ai/actions/runs/51026488152 — all five jobs passed.
- Package ID: `com.flexyai.editor`.
- Build type: debug APK (not a signed Play Store release).
- Emulator smoke test accepted the app's recoverable offline/session-unavailable UI because no isolated staging backend is configured. Live registration, media upload, and backend API integration were not exercised.
- Latest artifact: `flexy-ai-android-debug` (ID `17532772938`), SHA-256 `68cb582b73f38d2c3e798e2d08146c80914f992e8e4526bfb7cac5c41a92d760`; available in the Android Actions run's **Artifacts** section until Jan 5, 2027.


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


## Latest emulator result (Dec 22, 2026)

The account-deletion branch Android workflow [51026488036](https://github.com/OsanDev/flexy-ai/actions/runs/51026488036) completed successfully:
- Debug APK assembly: PASS.
- Emulator install and launch: PASS.
- Artifact archive and upload: PASS.
- Live Android API/CORS integration: SKIPPED because the isolated Android staging backend has not been configured. The workflow intentionally does not use production as a fallback.

Artifact `flexy-ai-android-debug` (ID `17532772938`) SHA-256: `68cb582b73f38d2c3e798e2d08146c80914f992e8e4526bfb7cac5c41a92d760`. Expires Jan 5, 2027.

Physical-device acceptance remains NOT TESTED. The emulator result is not a substitute for installing and exercising the app on the user's phone.
