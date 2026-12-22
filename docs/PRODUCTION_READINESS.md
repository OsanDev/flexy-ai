# FLEXY AI Production Readiness

**Status: Not approved for public production release.** Account verification and password recovery are implemented on `feature/account-security-lifecycle` and pass automated tests. Resend rate-limit, reset-token expiry, and provider-failure behavior have additional regression tests in the current change set. Real provider delivery, physical-device acceptance, signed release, and operational gates remain open.

## Current verification

- PR #44: [Fail closed on production CORS origin defaults](https://github.com/OsanDev/flexy-ai/pull/44) — open, draft, unmerged. It adds a production-only explicit CORS allowlist, aligned authentication Origin checks, and regression tests.
- On the preceding PR #44 commit, frontend typecheck/timeline tests/build, backend tests/real MP4 smoke tests, and Playwright passed. Docker integration and Android emulator verification were still running when the dependency audit failed.
- The audit exposed a critical Vite advisory affecting 6.4.5 and a temporary Pillow advisory on 13.0.0. Vite was upgraded to 6.4.6. Pillow 13.1.0 is scheduled for 2027-01-02 and is not yet published on PyPI; CI therefore carries a narrowly scoped, documented exception for CVE-2026-137940 until the fixed release is available.
- The Vite and Pillow audit changes are committed to PR #44; their new CI results are pending. Do not treat the earlier partial results as verification of the latest commit.

Automated checks do not establish physical-device acceptance, production deployment readiness, release signing, or live third-party AI/email provider operation. Account lifecycle tests use a mocked email sender; real Resend delivery remains unverified.

## Release gates

| Gate | Status | Required evidence |
|---|---|---|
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

- Set `FLEXY_ENV=production` (or `prod`) in the production backend and provide the exact public frontend origin(s) in `FLEXY_CORS_ORIGINS`, comma-separated. Production now fails closed when this allowlist is missing; localhost development origins are not added automatically. Keep `https://localhost` only in non-production/test environments for the Android WebView acceptance flow.
- `docker-compose.yml` is a local integration setup: it uses local HTTP origins and disables secure cookies for local testing. Do not copy those values into a public deployment.
- `frontend-reference/apps/web/nginx.conf` uses `FLEXY_BACKEND_HOST` for the TLS upstream and injects `FLEXY_TRUSTED_PROXY_SECRET` from runtime environment. Production must supply a real backend DNS hostname and a high-entropy matching secret.
- The backend stores SQLite data, uploaded media, and render outputs under `FLEXY_DATA_DIR`. Production operations must back up and restore the database and media together consistently.

## Release decision

Keep [PR #43](https://github.com/OsanDev/flexy-ai/pull/43) and [PR #44](https://github.com/OsanDev/flexy-ai/pull/44) in draft. Do not merge, deploy, or publish until all open release gates are completed and reviewed. Green CI or a successful emulator launch is not a substitute for physical-device, security, operational, and signing evidence.
