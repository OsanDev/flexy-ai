# FLEXY AI Production Readiness

**Status: Not approved for public production release.** Account verification and password recovery are implemented on `feature/account-security-lifecycle` and pass automated tests. Resend rate-limit, reset-token expiry, and provider-failure behavior have additional regression tests in the current change set. Real provider delivery, physical-device acceptance, signed release, and operational gates remain open.

## Latest automated baseline

- Latest end-to-end verification branch: `test/android-ephemeral-backend-webview` (PR #43; draft and unmerged).
- Verified commit: `d287f53d425a27bf7278cf60665b6e07fe5dddfe`.
- Full CI: [run 50968169075](https://github.com/OsanDev/flexy-ai/actions/runs/50968169075) — all five jobs passed: frontend typecheck/timeline tests/production build, backend tests and real MP4 smoke tests, Playwright browser workflow, Docker Compose/reverse-proxy integration, and dependency vulnerability audits.
- Android emulator: [PR run 50968169024](https://github.com/OsanDev/flexy-ai/actions/runs/50968169024) — APK build, emulator install/launch, WebView registration, media upload, timeline editing, persistence after reload/reopen, real MP4 export/download/FFprobe, and artifact upload passed. [Push run 50968165668](https://github.com/OsanDev/flexy-ai/actions/runs/50968165668) also passed.
- Debug APK artifact: `flexy-ai-android-debug`, artifact ID `17509903149`, expires 2027-01-05.
- PR #43 uses a disposable isolated backend and temporary HTTPS tunnel. The workflow tears both down after the run; its APK is not a reusable physical-device build.

These results establish automated build, backend/media, browser workflow, Docker integration, dependency-audit, and packaged Android emulator end-to-end coverage on the verified commit. **Security audit caveat:** the backend dependency audit explicitly ignores `CVE-2026-137940` because the upstream fixed Pillow release was not yet available on PyPI; the audit is green with that temporary exception, not clean. Remove the ignore and upgrade Pillow when the fixed release is published. Account lifecycle tests use a mocked email sender; no real Resend delivery was proven. These runs do not establish physical-device acceptance, production deployment readiness, release signing, or live third-party AI/email provider operation.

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

- `docker-compose.yml` is a local integration setup: it uses local HTTP origins and disables secure cookies for local testing. Do not copy those values into a public deployment.
- `frontend-reference/apps/web/nginx.conf` uses `FLEXY_BACKEND_HOST` for the TLS upstream and injects `FLEXY_TRUSTED_PROXY_SECRET` from runtime environment. Production must supply a real backend DNS hostname and a high-entropy matching secret.
- The backend stores SQLite data, uploaded media, and render outputs under `FLEXY_DATA_DIR`. Production operations must back up and restore the database and media together consistently.

## Release decision

Keep [PR #36](https://github.com/OsanDev/flexy-ai/pull/36) and [PR #38](https://github.com/OsanDev/flexy-ai/pull/38) in draft. Do not merge, deploy, or publish until all open release gates are completed and reviewed. Green CI or a successful emulator launch is not a substitute for physical-device, security, operational, and signing evidence.
