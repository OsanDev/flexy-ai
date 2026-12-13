# FLEXY AI Production Readiness

**Status: Not approved for public production release.** The last fully verified feature commit is `76e9bc975f1ee74e7b4d097bae637a392af60e66`. Follow-up changes now make the production backend proxy hostname configurable and validate it at container startup; fresh CI and Android checks are required before treating those changes as verified. Secure email verification and password recovery are covered by automated tests; real SMTP delivery remains unverified.

## Latest automated baseline

The last verified feature-branch commit is `76e9bc975f1ee74e7b4d097bae637a392af60e66` (readiness documentation refresh).

- Full CI: [run 49114969710](https://github.com/OsanDev/flexy-ai/actions/runs/49114969710) — frontend typecheck, timeline tests, production build, backend tests including real FFmpeg MP4 smoke tests, Playwright workflows, and Docker Compose/reverse-proxy integration passed.
- Android emulator: [run 49114969682](https://github.com/OsanDev/flexy-ai/actions/runs/49114969682) — debug APK assembled, installed, and launched successfully.
- Android debug artifact: `flexy-ai-android-debug` (artifact ID `16677185068`), SHA-256 `6c13362995af9fa86885d650805c4d85dfa49d8b583be2abbd92d5e98c8e4bf4`; expires 2026-12-27.

The proxy-hostname configurability and invalid-host startup tests are the next changes under verification.

These results establish automated build and emulator coverage only. They do not establish physical-device acceptance, production deployment readiness, real email delivery, or release signing.

## Release gates

| Gate | Status | Required evidence |
|---|---|---|
| Physical Android acceptance | Open | Install on a real supported phone; verify sign-in, import, timeline edits, save/reopen, MP4 export and playback, and sign-out. |
| Release signing | Open | Configure protected signing credentials outside the repository; produce and verify a signed release APK/AAB. Never commit keystores or passwords. |
| Email verification | Automated implementation passed; staging open | PR #34 adds hashed, expiring, single-use verification tokens, resend limits, confirmation endpoint, and `email_verified` account state exposed by `/api/auth/me`, login, and registration. Backend and browser tests pass. Configure a real SMTP provider in staging and verify delivery, link expiry/reuse, and the end-to-end flow. Email verification is not enforced at login; decide and implement an explicit product policy before requiring it. |
| Password recovery | Automated implementation passed; staging open | PR #34 adds hashed, expiring, single-use reset tokens, IP/email rate limits, generic non-enumerating responses, Argon2 password updates, and revocation of active sessions. Backend and browser tests pass. Configure real SMTP in staging and verify actual delivery and full reset flow. |
| Production proxy configuration | Implementation added; verification pending | `FLEXY_BACKEND_HOST` now supplies the NGINX upstream hostname; container startup validates it as a DNS hostname. CI now checks rendered NGINX TLS configuration and rejects an invalid URL-form hostname. Configure the actual backend hostname in the hosting environment and verify staging routing before release. |
| Trusted proxy secret | Open | Provision a high-entropy `FLEXY_TRUSTED_PROXY_SECRET` through the deployment secret manager, never source control; verify trusted client-IP relay end to end. |
| Persistent data backup and restore | Open | Define automated backups for SQLite data and uploaded media/render files, retention, encryption, recovery objectives, and complete restore drills. A persistent Docker volume alone is not a backup. |
| Production secrets and cookie policy | Open | Verify all production secrets are managed outside source control, HTTPS is enforced, secure cookies and exact allowed origins are configured, and no development HTTP settings are used. |
| Real AI provider validation | Open | With approved provider credentials, test transcription, vision, AI edit planning, rate limits, failure handling, latency, and cost controls in a production-like environment. |
| Capacity and storage architecture | Open | Load-test uploads, concurrent renders, disk growth, and job recovery; determine when to move beyond single-instance SQLite/local disk. |
| Privacy, retention, and deletion | Open | Publish accurate privacy/retention terms and verify account deletion removes associated projects, media, renders, and backups according to the retention policy. |

## Deployment configuration notes

- `docker-compose.yml` is a local integration setup: it uses local HTTP origins and disables secure cookies for local testing. Do not copy those values into a public deployment.
- `frontend-reference/apps/web/nginx.conf` uses the runtime `FLEXY_BACKEND_HOST` hostname and injects the trusted-proxy secret from runtime environment. Set `FLEXY_BACKEND_HOST` to the backend DNS hostname (without scheme, path, or port) and supply the matching `FLEXY_TRUSTED_PROXY_SECRET` in the deployment secret manager. The Docker image no longer supplies a production backend-host default.
- The backend stores SQLite data, uploaded media, and render outputs under `FLEXY_DATA_DIR`. Production operations must back up and restore the database and media together consistently.

## Release decision

Keep PR #33 and PR #34 in draft. Do not merge, deploy, or publish until the open release gates are completed and reviewed. A green CI run or successful emulator launch is not a substitute for the real-device, security, operational, and signing evidence above.
