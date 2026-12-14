# FLEXY AI Production Readiness

**Status: Not approved for public production release.** The latest automated web/backend CI and Android emulator workflows passed, but this is not full product acceptance.

## Latest automated baseline

- Branch: `feature/production-editor-shell`
- Latest branch commit: `282245d1d52055404133026ced48c3b62c65a4ee` (documentation-only; PR #36 remains draft and unmerged). Application source baseline: `290e6300b212b5f1ca78df5a059cdd553b6f68e5`.
- Full CI: [run 49304221117](https://github.com/OsanDev/flexy-ai/actions/runs/49304221117) — all four jobs passed on the latest documentation commit: backend tests and MP4 smoke tests, frontend typecheck/timeline tests/production build, Playwright browser workflow, and Docker Compose/reverse-proxy integration. Earlier application-source baseline: [run 49300347475](https://github.com/OsanDev/flexy-ai/actions/runs/49300347475), also passed.
- Android emulator: [run 49304220785](https://github.com/OsanDev/flexy-ai/actions/runs/49304220785) — debug build, emulator installation and launch passed on the latest branch commit.
- Follow-up Android emulator verification after the documentation refresh: [run 49305816403](https://github.com/OsanDev/flexy-ai/actions/runs/49305816403) — build, install, and launch passed.
- Second Android emulator run: [49304206056](https://github.com/OsanDev/flexy-ai/actions/runs/49304206056) — also passed. Earlier source-baseline run [49300347455](https://github.com/OsanDev/flexy-ai/actions/runs/49300347455) passed as well.

These results establish automated build, backend/media, browser workflow, Docker integration, and emulator coverage. They do not establish physical-device acceptance, production deployment readiness, release signing, or live third-party AI/email provider operation.

## Release gates

| Gate | Status | Required evidence |
|---|---|---|
| Physical Android acceptance | Open | Install on a real supported phone; verify sign-in, import, timeline edits, save/reopen, MP4 export and playback, and sign-out. |
| Release signing | Open | Configure protected signing credentials outside the repository; produce and verify a signed release APK/AAB. Never commit keystores or passwords. |
| Email verification | Open | Implement and test verified-email lifecycle, expiring single-use tokens, resend limits, delivery, and account state enforcement. The inspected authentication router exposes registration, login, session, CSRF, and logout; no email-verification endpoint exists. The users table has `email_verified_at`, but registration currently creates an authenticated session without verifying the address. |
| Password recovery | Open | Implement and test expiring single-use reset tokens, abuse/rate limits, session revocation after reset, delivery, and non-enumerating responses. No password-reset endpoint was found in the inspected authentication router. |
| Production proxy configuration | Open | Replace the fixed Railway backend hostname in `frontend-reference/apps/web/nginx.conf` with a deployment-configurable and validated origin; verify TLS hostname validation and proxy routing. |
| Trusted proxy secret | Open | Provision a high-entropy `FLEXY_TRUSTED_PROXY_SECRET` through the deployment secret manager, never source control; verify trusted client-IP relay end to end. |
| Persistent data backup and restore | Open | Define automated backups for SQLite data and uploaded media/render files, retention, encryption, recovery objectives, and complete restore drills. A persistent volume alone is not a backup. |
| Production secrets and cookie policy | Open | Verify production secrets are managed outside source control, HTTPS is enforced, secure cookies and exact allowed origins are configured, and no development HTTP settings are used. |
| Real AI provider validation | Open | With approved provider credentials, test transcription, vision, AI edit planning, rate limits, failure handling, latency, and cost controls in a production-like environment. |
| Capacity and storage architecture | Open | Load-test uploads, concurrent renders, disk growth, and job recovery; determine when to move beyond single-instance SQLite/local disk. |
| Privacy, retention, and deletion | Open | Publish accurate privacy/retention terms and verify account deletion removes associated projects, media, renders, and backups according to the retention policy. |

## Deployment configuration notes

- `docker-compose.yml` is a local integration setup: it uses local HTTP origins and disables secure cookies for local testing. Do not copy those values into a public deployment.
- `frontend-reference/apps/web/nginx.conf` currently targets a fixed Railway backend hostname and injects the trusted-proxy secret from runtime environment. The deployment must supply the matching secret and a reviewed backend origin.
- The backend stores SQLite data, uploaded media, and render outputs under `FLEXY_DATA_DIR`. Production operations must back up and restore the database and media together consistently.

## Release decision

Keep [PR #36](https://github.com/OsanDev/flexy-ai/pull/36) in draft and do not merge, deploy, or publish until all open release gates are completed and reviewed. Green CI or a successful emulator launch is not a substitute for physical-device, security, operational, and signing evidence.
