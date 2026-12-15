# FLEXY AI Android real-device acceptance checklist

This checklist is the final functional gate before calling the Android app release-ready. Per the current plan, physical-device testing is deferred until automated verification and release preparation are complete.

## Latest automated build under test

- Branch: `feature/account-security-lifecycle` (PR #38; draft and unmerged).
- Verified commit: `950f40b205d5124a326eb9ffd115b9880b97724c`.
- Latest Android emulator workflow: https://github.com/OsanDev/flexy-ai/actions/runs/49548412887 — debug APK build, emulator installation, launch, and artifact upload passed.
- Latest full CI workflow: https://github.com/OsanDev/flexy-ai/actions/runs/49548412689 — all five jobs passed.
- Package ID: `com.flexyai.editor`
- Build type: debug APK (not a signed Play Store release).
- Emulator evidence: Android debug build, emulator installation and launch checks passed. The live Playwright workflow separately verifies browser-based media import, timeline editing, preview, project reopen, and real MP4 export. That full workflow has not yet been automated inside the packaged Android WebView.

## Packaged Android workflow — open

Before physical-device testing, add automated Android WebView coverage for:
1. Sign in using an isolated test account.
2. Create or reopen a project.
3. Import a supported video, audio, and image asset.
4. Add media to the timeline and make a trim or move edit.
5. Save, close/reload, and verify the edit persists.
6. Preview and scrub the media.
7. Run export preflight, create a render, download the MP4, and verify it is non-empty and decodable.
8. Sign out and verify protected project/media screens require authentication.

Use only isolated CI test data and test credentials. Do not point emulator automation at production services.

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
