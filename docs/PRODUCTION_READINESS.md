# FLEXY AI Production Readiness

**Status: Not approved for public production release.** The automated CI and Android emulator checks are green, but several operational and account-lifecycle requirements remain open.

## Latest automated baseline

The latest reviewed feature-branch commit for this checklist is `c7183f63909a62e9281c2e88b9c14cd3f4ed5eb8` (PR #36).

- Full CI: [run 49251360089](https://github.com/OsanDev/flexy-ai/actions/runs/49251360089) — backend tests and real MP4 smoke tests, frontend typecheck/timeline tests/production build, Playwright browser workflow, and Docker Compose/reverse-proxy integration all passed for `c7183f6`.
- Android PR emulator: [run 49251360004](https://github.com/OsanDev/flexy-ai/actions/runs/49251360004) — debug APK built, installed, launched, and the sign-in screen was detected in the emulator WebView for `c7183f6`.

These results establish automated build and emulator coverage only. They do not establish physical-device acceptance, production deployment readiness, or release signing.

## Release gates

| Gate | Status | Required evidence |
|---|---|---|
| Physical Android acceptance | Open | Install on a real supported phone; verify sign-in, import, timeline edits, save/reopen, MP4 export and playback, and sign-out. |
| Release signing | Open | Configure protected signing credentials outside the repository; produce and verify a signed release APK/AAB. Never commit keystores or passwords. |
| Email verification | Open | Implement and test verified-email lifecycle, expiring single-use tokens, resend limits, and account state enforcement. The inspected authentication router exposes registration, login, session, CSRF, and logout flows; no email-verification endpoint exists. The users table already has an `email_verified_at` column, but registration does not currently verify email or enforce verified status. |
| Password recovery | Open | Implement and test expiring single-use reset tokens, abuse/rate limits, session revocation after reset, and non-enumerating responses. No password-reset endpoint was found in the inspected authentication router. |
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

Keep [PR #36](https://github.com/OsanDev/flexy-ai/pull/36) in draft and do not merge, deploy, or publish until the open release gates are completed and reviewed. A green CI run or successful emulator launch is not a substitute for the real-device, security, operational, and signing evidence above.
