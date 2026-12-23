# JODIVK Android real-device acceptance checklist

This checklist is the final functional gate before calling the Android app release-ready.

## Latest automated build under test

- PR: [#47 — Complete secure account email verification flow](https://github.com/OsanDev/flexy-ai/pull/47)
- Branch: `feature/complete-email-verification`
- Verified source commit: `6a1572bc3bb480fdb7bc4d5295a6169411c593b3`
- Android emulator workflow: [run 51094094552](https://github.com/OsanDev/flexy-ai/actions/runs/51094094552) — debug build, install, launch, and sign-in screen rendering passed.
- Package ID: `com.flexyai.editor`
- Build type: debug APK (not a signed Play Store release).

An emulator pass is not physical-device evidence.

## Test on a physical Android device

1. Open the Android workflow run and download its APK artifact from the Artifacts section. GitHub may require you to sign in.
2. Extract the downloaded artifact ZIP and locate the APK.
3. Install the APK on the Android device. If Android blocks installation, use the device's normal permission flow for installing an app from the browser or file manager you used. Do not disable device security globally.
4. Launch JODIVK.
5. Create a dedicated test account using an email inbox you can access.
6. Confirm registration shows a pending-verification state and does not sign you in before verification.
7. Open the received verification email on the device and follow its link. Confirm the app reports successful verification and removes the token from the visible URL.
8. Sign in with the verified test account.
9. Confirm the session remains active after navigating between screens and reopening the app.
10. Create a project and confirm it appears in the project list after restarting the app.
11. Import a short video that you own or have permission to use.
12. Confirm the imported media appears in the project and its duration/preview load.
13. Make a simple timeline edit, such as trimming a clip or moving it.
14. Save the project, leave the editor, reopen it, and confirm the edit remains.
15. Export an MP4 using a modest resolution suitable for the device.
16. Play the exported MP4 on the device and confirm picture, duration, and audio.
17. Sign out and confirm protected project/media screens require authentication.

## Record each result

For each step, record **PASS**, **FAIL**, or **NOT TESTED**. For a failure, include:
- Android version and device model.
- Step number and the action immediately before the failure.
- Exact error text, if any.
- Whether retrying changes the result.

Do not include passwords, session cookies, CSRF tokens, API keys, verification tokens, or private media in bug reports.

## Release gates still separate from this checklist

- A successful emulator build/install/launch is not proof of physical-device compatibility.
- The debug APK is not a signed Play Store release artifact.
- Release signing must use protected CI secrets or a secure local keystore workflow. Never commit keystores or paste signing passwords into chat.
- Live email delivery requires a verified sender domain and production Resend configuration.
- Production security, privacy, accessibility, and operational review remains necessary before public release.
