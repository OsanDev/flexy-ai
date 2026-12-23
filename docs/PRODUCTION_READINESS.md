# JODIVK Production Readiness

**Status: Not approved for public production release.** The parent baseline passed automated checks. The physical-device error-handling and phone-build changes on `fix/android-device-auth-errors` require fresh CI verification and a real phone test.

## Latest automated baseline

- PR: [#47 — Complete secure account email verification flow](https://github.com/OsanDev/flexy-ai/pull/47)
- Verified parent baseline: `029010f3e6f91362d7405115d190ad5cdd7dad86` on `feature/complete-email-verification`.
- Full verification run: [51227652251](https://github.com/OsanDev/flexy-ai/actions/runs/51227652251) — backend tests/MP4 smoke tests, frontend typecheck/timeline tests/production build, Playwright, and Docker/reverse-proxy integration passed.
- Android emulator run: [51227652148](https://github.com/OsanDev/flexy-ai/actions/runs/51227652148) — build, install, and launch passed.
- New unverified changes: `fix/android-device-auth-errors` adds structured API error rendering and a separate physical-device APK workflow. Fresh checks are required before accepting these changes.

These results establish automated coverage only for the parent baseline. They do not establish acceptance of the new changes, physical-device acceptance, live Resend delivery, release signing, production deployment readiness, or real third-party AI-provider operation.

## Release gates

| Gate | Status | Required evidence |
|---|---|---|
| Parent-baseline backend, frontend, browser, Docker and emulator checks | Passed on `029010f3e6f91362d7405115d190ad5cdd7dad86` | Runs `51227652251` and `51227652148`; new fix branch still needs fresh CI. |
| Physical Android acceptance | Open | Install on a real supported phone; verify registration, email verification, sign-in, import, timeline edits, save/reopen, MP4 export/playback, and sign-out. |
| Live email verification delivery | Open | Verify the sender domain in Resend, configure secrets, deliver a controlled message, and verify the link on a real mailbox/device. CI's test outbox is not live delivery evidence. |
| Release signing | Open | Configure protected signing credentials outside the repository; produce and verify a signed release APK/AAB. Never commit keystores or passwords. |
| Production proxy configuration | Open | Review deployment backend origin, TLS hostname validation, proxy routing, and trusted client-IP relay. |
| Production secrets and cookie policy | Open | Configure secrets in the hosting secret manager, enforce HTTPS, secure cookies, and exact allowed origins. |
| Persistent data backup and restore | Open | Back up SQLite data and uploaded media/render files together; define encryption, retention, recovery objectives, and complete restore drills. A persistent volume alone is not a backup. |
| Real AI provider validation | Open | With approved provider credentials, test transcription, vision, AI edit planning, rate limits, failure handling, latency, and cost controls. |
| Capacity and storage architecture | Open | Load-test uploads, concurrent renders, disk growth, and job recovery; determine when to move beyond single-instance SQLite/local disk. |
| Privacy, retention, and deletion | Open | Publish accurate privacy/retention terms and verify deletion of associated projects, media, renders, and backup copies according to policy. |

## Physical-device APK build

A separate manual workflow, `.github/workflows/android-device-build.yml`, builds a debug APK whose frontend is configured for a backend reachable from a real phone. It deliberately refuses emulator-only/local hosts and does not silently fall back to the production API.

Before running **FLEXY AI physical-device APK** from GitHub Actions:
1. Deploy an isolated test backend with HTTPS and a publicly reachable hostname. Do not use the production database or production media store.
2. Configure backend CORS to allow the Capacitor app origin `https://localhost` with credentials, and use secure cookies with `SameSite=None`.
3. Add the GitHub Actions repository variable `FLEXY_ANDROID_DEVICE_API_BASE_URL` with only the isolated backend origin, for example `https://test-api.example.com` (no path, query, or trailing API route).
4. Run the workflow manually and install its `flexy-ai-physical-device-debug` artifact on the phone.

The workflow only builds the client; it does not provision or deploy the backend. A successful APK build does not prove the API is reachable or that registration/email verification works. Never point this workflow at production for test registrations.

## Email verification implementation

The current branch implements:
- Registration that returns HTTP 202 and sends an email-verification link rather than creating a signed-in session.
- Hashed, expiring, single-use verification tokens.
- Verification and resend endpoints, with resend rate limiting and non-enumerating responses.
- Login and session enforcement for verified accounts.
- Frontend pending-verification, resend, and verification-link handling.
- Automated tests using a CI-only email outbox.

The CI outbox is a test mechanism. It does not prove that Resend credentials, sender-domain DNS, deliverability, or real mailbox behavior are configured correctly.

## Deployment configuration notes

- Configure `RESEND_API_KEY`, `FLEXY_EMAIL_FROM`, and `FLEXY_PUBLIC_APP_URL` only in the backend hosting provider's secret/environment settings.
- Do not paste credentials into chat, source files, issue comments, workflow logs, or screenshots.
- Review production HTTPS, cookie, CORS, proxy, and trusted-proxy settings independently of local Docker integration settings.
- Back up the database and media/render storage consistently.

## Release decision

Keep PR #47 in draft and do not merge, deploy, or publish until the open release gates are completed and reviewed. Green CI or a successful emulator launch is not a substitute for physical-device, live-email, security, operational, and signing evidence.
