# FLEXY AI Production Readiness

**Status: Not approved for public production release.** Account verification and password recovery are implemented on `feature/account-security-lifecycle` and pass automated tests. Real provider delivery, physical-device acceptance, signed release, and operational gates remain open.

## Latest automated baseline

- Branch: `feature/account-security-lifecycle` (PR #38 is draft and unmerged). This branch includes the editor workspace work from PR #36; neither PR is approved for merge or deployment.
- Verified commit: `950f40b205d5124a326eb9ffd115b9880b97724c`.
- Latest full CI: [run 49548412689](https://github.com/OsanDev/flexy-ai/actions/runs/49548412689) — all five jobs passed: frontend typecheck/timeline tests/production build, backend tests and real MP4 smoke tests, Playwright browser workflow, Docker Compose/reverse-proxy integration, and frontend/backend dependency vulnerability audits.
- Latest Android emulator: [run 49548412887](https://github.com/OsanDev/flexy-ai/actions/runs/49548412887) — debug APK build, emulator installation, launch, and artifact upload passed.

The Playwright suite includes a live browser workflow that registers a test account, creates a project, uploads media, edits and reopens a timeline, exercises preview playback, runs a real MP4 export, downloads it, and validates the resulting video with FFprobe. The Android workflow proves debug APK build, emulator installation, and launch; it does not yet exercise that complete editor workflow inside the packaged Android WebView.

These results establish automated build, backend/media, browser workflow, Docker integration, dependency-audit, and emulator launch coverage on the verified commit. Account lifecycle tests use a test-only email path; no real Resend delivery was proven. These runs do not establish physical-device acceptance, production deployment readiness, release signing, or live third-party AI/email provider operation.

## Release gates

| Gate | Status | Required evidence |
|---|---|---|
| Packaged Android editor workflow | Open | Automate sign-in, media import, timeline edit, save/reopen, preview, and MP4 export inside the Android WebView; emulator launch alone is insufficient. |
| Physical Android acceptance | Open; deliberately deferred until automated and release preparation work is complete | Install on a real supported phone; verify sign-in, import, timeline edits, save/reopen, MP4 export and playback, and sign-out. |
| Release signing | Open | Configure protected signing credentials outside the repository; produce and verify a signed release APK/AAB. Never commit keystores or passwords. |
| Email verification | Implemented; live delivery open | Registration requires verification before sign-in; hashed, expiring, single-use tokens and resend rate limits are covered by backend tests. Real Resend delivery still needs verified sender/domain and production credentials. |
| Password recovery | Implemented; live delivery open | Hashed, expiring, single-use reset tokens, non-enumerating responses, rate limits, and revocation of existing sessions are covered by backend tests. Real email delivery remains unverified. |
| Production proxy configuration | Implemented; production validation open | `FLEXY_BACKEND_HOST` configures the TLS upstream at runtime and is validated before NGINX starts. Latest CI Docker/reverse-proxy integration passed. A real deployment hostname and end-to-end TLS/proxy test are still required. |
| Trusted proxy secret | Open | Provision a high-entropy `FLEXY_TRUSTED_PROXY_SECRET` through the deployment secret manager, never source control; verify trusted client-IP relay end to end. |
| Persistent data backup and restore | Open | Define automated backups for SQLite data and uploaded media/render files, retention, encryption, recovery objectives, and complete restore drills. A persistent volume alone is not a backup. |
| Production secrets and cookie policy | Open | Verify production secrets are managed outside source control, HTTPS is enforced, secure cookies and exact allowed origins are configured, and no development HTTP settings are used. |
| Real AI provider validation | Open | With approved provider credentials, test transcription, vision, AI edit planning, rate limits, failure handling, latency, and cost controls in a production-like environment. |
| Capacity and storage architecture | Open | Load-test uploads, concurrent renders, disk growth, and job recovery; determine when to move beyond single-instance SQLite/local disk. |
| Privacy, retention, and deletion | Open | Publish accurate privacy/retention terms and verify account deletion removes associated projects, media, renders, and backups according to the retention policy. |

## Deployment configuration notes

- `docker-compose.yml` is a local integration setup: it uses local HTTP origins and disables secure cookies for local testing. Do not copy those values into a public deployment.
- `frontend-reference/apps/web/nginx.conf` uses `FLEXY_BACKEND_HOST` for the TLS upstream and injects `FLEXY_TRUSTED_PROXY_SECRET` from runtime environment. Production must supply a real backend DNS hostname and a high-entropy matching secret.
- The backend stores SQLite data, uploaded media, and render outputs under `FLEXY_DATA_DIR`. Production operations must back up and restore the database and media together consistently.

## Release decision

Keep [PR #36](https://github.com/OsanDev/flexy-ai/pull/36) and [PR #38](https://github.com/OsanDev/flexy-ai/pull/38) in draft. Do not merge, deploy, or publish until all open release gates are completed and reviewed. Green CI or a successful emulator launch is not a substitute for physical-device, security, operational, and signing evidence.
