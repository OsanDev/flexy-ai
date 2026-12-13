# FLEXY AI Production Readiness

**Status: Not approved for public production release.** The latest full CI and Android emulator checks are green on feature commit `b2bf1ea008c0400ed5a2604653491fb16844797f`. Secure email verification and password recovery are implemented in draft PR #34 and covered by automated tests; real SMTP delivery and production configuration remain unverified.

## Latest automated baseline

The latest verified feature-branch commit is `b2bf1ea008c0400ed5a2604653491fb16844797f` (exclusive SMTP TLS-mode validation and tests).

- Full CI: [run 49114572967](https://github.com/OsanDev/flexy-ai/actions/runs/49114572967) — frontend typecheck, timeline tests, production build, backend tests including real FFmpeg MP4 smoke tests, Playwright workflows, and Docker Compose/reverse-proxy integration passed.
- Android emulator: [run 49114572971](https://github.com/OsanDev/flexy-ai/actions/runs/49114572971) — debug APK assembled, installed, and launched successfully.
- Android debug artifact: `flexy-ai-android-debug` (artifact ID `16676781450`), SHA-256 `89a49d19902ca4be90bf9dbb8fdf856926b4499364d462b72f2407748a41b099`; expires 2026-12-27.

These results establish automated build and emulator coverage only. They do not establish physical-device acceptance, production deployment readiness, real email delivery, or release signing.

## Release gates

| Gate | Status | Required evidence |
|---|---|---|
| Physical Android acceptance | Open | Install on a real supported phone; verify sign-in, import, timeline edits, save/reopen, MP4 export and playback, and sign-out. |
| Release signing | Open | Configure protected signing credentials outside the repository; produce and verify a signed release APK/AAB. Never commit keystores or passwords. |
| Email verification | Automated implementation passed; staging open | PR #34 adds hashed, expiring, single-use verification tokens, resend limits, confirmation endpoint, and `email_verified` account state exposed by `/api/auth/me`, login, and registration. Backend and browser tests pass. Configure a real SMTP provider in staging and verify delivery, link expiry/reuse, and the end-to-end flow. Email verification is not enforced at login; decide and implement an explicit product policy before requiring it. |
| Password recovery | Automated implementation passed; staging open | PR #34 adds hashed, expiring, single-use reset tokens, IP/email rate limits, generic non-enumerating responses, Argon2 password updates, and revocation of active sessions. Backend and browser tests pass. Configure real SMTP in staging and verify actual delivery and full reset flow. |
| Production proxy configuration | Open | Replace the fixed Railway backend hostname in `frontend-reference/apps/web/nginx.conf` with a deployment-configurable and validated origin; verify TLS hostname validation and proxy routing. |
| Trusted proxy secret | Open | Provision a high-entropy `FLEXY_TRUSTED_PROXY_SECRET` through the deployment secret manager, never source control; verify trusted client-IP relay end to end. |
| Persistent data backup and restore | Open | Define automated backups for SQLite data and uploaded media/render files, retention, encryption, recovery objectives, and complete restore drills. A persistent Docker volume alone is not a backup. |
| Production secrets and cookie policy | Open | Verify all production secrets are managed outside source control, HTTPS is enforced, secure cookies and exact allowed origins are configured, and no development HTTP settings are used. |
| Real AI provider validation | Open | With approved provider credentials, test transcription, vision, AI edit planning, rate limits, failure handling, latency, and cost controls in a production-like environment. |
| Capacity and storage architecture | Open | Load-test uploads, concurrent renders, disk growth, and job recovery; determine when to move beyond single-instance SQLite/local disk. |
| Privacy, retention, and deletion | Open | Publish accurate privacy/retention terms and verify account deletion removes associated projects, media, renders, and backups according to the retention policy. |

## Deployment configuration notes

- `docker-compose.yml` is a local integration setup: it uses local HTTP origins and disables secure cookies for local testing. Do not copy those values into a public deployment.
- `frontend-reference/apps/web/nginx.conf` currently targets a fixed Railway backend hostname and injects the trusted-proxy secret from runtime environment. The deployment must supply the matching secret and a reviewed backend origin.
- The backend stores SQLite data, uploaded media, and render outputs under `FLEXY_DATA_DIR`. Production operations must back up and restore the database and media together consistently.

## Release decision

Keep PR #33 and PR #34 in draft. Do not merge, deploy, or publish until the open release gates are completed and reviewed. A green CI run or successful emulator launch is not a substitute for the real-device, security, operational, and signing evidence above.
