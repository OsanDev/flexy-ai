# FLEXY AI Production Readiness

**Status: Not approved for public production release.** Account verification and password recovery are implemented on `feature/account-security-lifecycle` and pass automated tests. Resend rate-limit, reset-token expiry, and provider-failure behavior have additional regression tests in the current change set. Real provider delivery, physical-device acceptance, signed release, and operational gates remain open.

## Current verification

- PR #44: [Fail closed on production CORS origin defaults](https://github.com/OsanDev/flexy-ai/pull/44) — open, draft, unmerged. It adds a production-only explicit CORS allowlist, aligned authentication Origin checks, and regression tests.
- On commit `72422a9786a4474da6bb706f53aef0398afdf09f`, all five PR CI jobs passed: backend tests/real MP4 smoke tests (610 tests), frontend typecheck/timeline tests/production build, Playwright, dependency audit, and Docker/reverse-proxy integration. The Android emulator workflow also completed successfully, including debug APK assembly, emulator install/launch, and artifact upload. Run links: [main CI](https://github.com/OsanDev/flexy-ai/actions/runs/51010787124) and [Android emulator](https://github.com/OsanDev/flexy-ai/actions/runs/51010787138).
- The dependency audit passed with one explicitly ignored Pillow finding, so it is not a clean audit. The Vite advisory affecting 6.4.5 was addressed by upgrading Vite to 6.4.6.
- Pillow's upstream [GHSA-rr9w-vmjp-9cg9](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9) was publicly published on Dec 21, 2026. It identifies versions through 13.0.0 as affected and 13.1.0 as patched. The official [PyPI project page](https://pypi.org/project/pillow/) still lists 13.0.0 as the latest published release as of Dec 22, 2026; therefore the patched release is not yet installable from the official package index.
- Until the official patched package is available, CI has one narrowly scoped exception for `CVE-2026-137940`. A backend AST regression test blocks direct and dynamic imports of `PIL.ImageMath` in production app code, the specific vulnerable API surface. This is a compensating control, not a clean dependency audit. Remove the exception immediately after upgrading to the official patched release and rerunning the audit without ignores.
- The ImageMath guard and updated audit rationale are committed to PR #44. The Pillow exception remains temporary and must be removed only after the official patched package is published and installed.

Automated checks do not establish physical-device acceptance, production deployment readiness, release signing, or live third-party AI/email provider operation. Account lifecycle tests use a mocked email sender; real Resend delivery remains unverified.

- Android verification builds now require the GitHub Actions repository variables `VITE_TEST_API_BASE_URL` and `FLEXY_ANDROID_TEST_BACKEND_ACK`. The first must point to a separately provisioned isolated test/staging backend over HTTPS; the second must equal `isolated-non-production-backend` only after an operator confirms that isolation. The known production Railway hostname is explicitly rejected. The workflow no longer falls back to the production backend. Configure these variables in repository Settings → Secrets and variables → Actions → Variables before the Android workflow can pass. Do not put credentials in either variable.

### Latest Android CI status (Dec 22, 2026)

- Latest PR #44 head: `75e5d4123462ee19eb0e9c877f9e7076d66346eb`.
- Main verification run [51014603636](https://github.com/OsanDev/flexy-ai/actions/runs/51014603636) passed.
- Android emulator run [51014603606](https://github.com/OsanDev/flexy-ai/actions/runs/51014603606) stopped at the intentional fail-closed configuration gate. The log confirms both `VITE_TEST_API_BASE_URL` and `FLEXY_ANDROID_TEST_BACKEND_ACK` were unset. No APK was built or uploaded in this run.
- This is a configuration blocker, not evidence of an Android compile or emulator failure. Do not weaken the guard or point it at production to make CI green. Provision and verify an isolated backend first, then configure the two repository Actions variables described above and rerun the workflow.
- The last successful Android emulator run was an earlier commit and does not validate the current PR head's staging-only workflow. Emulator launch also does not prove physical-device acceptance or app-level registration/upload/export flows.

## Release gates

| Gate | Status | Required evidence |
|---|---|---|
| Physical Android acceptance | Open; deliberately deferred until automated and release preparation work is complete | Install on a real supported phone; verify sign-in, import, timeline edits, save/reopen, MP4 export and playback, and sign-out. |
| Release signing | Open | Configure protected signing credentials outside the repository; produce and verify a signed release APK/AAB. Never commit keystores or passwords. |
| Email verification | Implemented; live delivery open | Registration requires verification before sign-in; hashed, expiring, single-use tokens and resend rate limits are covered by backend tests. Real Resend delivery still needs verified sender/domain and production credentials. |
| Password recovery | Implemented; live delivery open | Hashed, expiring, single-use reset tokens, non-enumerating responses, rate limits, and revocation of existing sessions are covered by backend tests. Real email delivery remains unverified. |
| Production proxy configuration | Implemented; production validation open | `FLEXY_BACKEND_HOST` configures the TLS upstream at runtime and is validated before NGINX starts. Latest CI Docker/reverse-proxy integration passed. A real deployment hostname and end-to-end TLS/proxy test are still required. |
| Trusted proxy secret | Runtime validation implemented; deployment provisioning open | NGINX startup now rejects a missing secret, secrets shorter than 32 characters, and characters unsafe for template substitution. CI includes negative tests for missing/weak secrets. Provision a unique high-entropy `FLEXY_TRUSTED_PROXY_SECRET` through the deployment secret manager, never source control, and verify trusted client-IP relay end to end. |
| Persistent data backup and restore | Open | Define automated backups for SQLite data and uploaded media/render files, retention, encryption, recovery objectives, and complete restore drills. A persistent volume alone is not a backup. |
| Production secrets and cookie policy | Open | Verify production secrets are managed outside source control, HTTPS is enforced, secure cookies and exact allowed origins are configured, and no development HTTP settings are used. |
| Real AI provider validation | Open | With approved provider credentials, test transcription, vision, AI edit planning, rate limits, failure handling, latency, and cost controls in a production-like environment. |
| Capacity and storage architecture | Open | Load-test uploads, concurrent renders, disk growth, and job recovery; determine when to move beyond single-instance SQLite/local disk. |
| Privacy, retention, and deletion | Open | Publish accurate privacy/retention terms and verify account deletion removes associated projects, media, renders, and backups according to the retention policy. |

## Deployment configuration notes

- Set `FLEXY_ENV=production` (or `prod`) in the production backend and provide the exact public frontend origin(s) in `FLEXY_CORS_ORIGINS`, comma-separated. Production now fails closed when this allowlist is missing; localhost development origins are not added automatically. Keep `https://localhost` only in non-production/test environments for the Android WebView acceptance flow.
- Android CI requires a dedicated isolated backend configured through `VITE_TEST_API_BASE_URL` and the explicit isolation acknowledgement `FLEXY_ANDROID_TEST_BACKEND_ACK=isolated-non-production-backend`. The Android workflow rejects the known production Railway hostname and has no production fallback. The backend itself must be separately provisioned and verified as non-production; the acknowledgement is an operator assertion, not automatic proof of isolation.
- `docker-compose.yml` is a local integration setup: it uses local HTTP origins and disables secure cookies for local testing. Do not copy those values into a public deployment.
- `frontend-reference/apps/web/nginx.conf` uses `FLEXY_BACKEND_HOST` for the TLS upstream and injects `FLEXY_TRUSTED_PROXY_SECRET` from runtime environment. Production must supply a real backend DNS hostname and a high-entropy matching secret.
- The backend stores SQLite data, uploaded media, and render outputs under `FLEXY_DATA_DIR`. Production operations must back up and restore the database and media together consistently.

## Release decision

Keep [PR #43](https://github.com/OsanDev/flexy-ai/pull/43) and [PR #44](https://github.com/OsanDev/flexy-ai/pull/44) in draft. Do not merge, deploy, or publish until all open release gates are completed and reviewed. Green CI or a successful emulator launch is not a substitute for physical-device, security, operational, and signing evidence.
