# FLEXY AI Production Readiness

**Status: Not approved for public production release.** Account verification and password recovery are implemented on `feature/account-security-lifecycle` and pass automated tests. Resend rate-limit, reset-token expiry, and provider-failure behavior have additional regression tests in the current change set. Real provider delivery, physical-device acceptance, signed release, and operational gates remain open.

## Current verification

- Latest PR #44 head `49b6f9985b930e5ea9f6d144d51dc263d58c350d`: full CI [51721303789](https://github.com/OsanDev/flexy-ai/actions/runs/51721303789), Android emulator [51721303754](https://github.com/OsanDev/flexy-ai/actions/runs/51721303754), and backup/restore [51721303732](https://github.com/OsanDev/flexy-ai/actions/runs/51721303732) all completed successfully on both PR and push triggers. The backup test uses disposable synthetic SQLite/media/render fixtures and verifies archive checksum validation, rejection of a tampered checksum, safe extraction, and restoration. This is CI evidence only; it does not prove an encrypted off-site backup, production data recovery, or retention enforcement.
- PR #44: [Fail closed on production CORS origin defaults](https://github.com/OsanDev/flexy-ai/pull/44) — open, draft, unmerged. It adds a production-only explicit CORS allowlist, aligned authentication Origin checks, and regression tests.
- On current PR #44 head `59307f4d74f79bba0c0bce41ac32befb90e83468`, all five full-CI jobs passed on both push and PR runs. The checks include backend tests/real MP4 smoke tests, frontend typecheck/timeline tests/production build, Playwright browser workflows, dependency audit, and Docker/reverse-proxy integration. Both Android workflows also passed debug APK assembly, emulator install/launch, and artifact upload. Run links: [push full CI](https://github.com/OsanDev/flexy-ai/actions/runs/51023277387), [PR full CI](https://github.com/OsanDev/flexy-ai/actions/runs/51023287748), [Android push](https://github.com/OsanDev/flexy-ai/actions/runs/51023277403), and [Android PR](https://github.com/OsanDev/flexy-ai/actions/runs/51023287632).
- The dependency audit passed with one explicitly ignored Pillow finding, so it is not a clean audit. The Vite advisory affecting 6.4.5 was addressed by upgrading Vite to 6.4.6.
- Pillow's upstream [GHSA-rr9w-vmjp-9cg9](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9) was publicly published on Dec 21, 2026. It identifies versions through 13.0.0 as affected and 13.1.0 as patched. The official [PyPI project page](https://pypi.org/project/pillow/) still lists 13.0.0 as the latest published release as of Dec 22, 2026; therefore the patched release is not yet installable from the official package index.
- Until the official patched package is available, CI has one narrowly scoped exception for `CVE-2026-137940`. A backend AST regression test blocks direct and dynamic imports of `PIL.ImageMath` in production app code, the specific vulnerable API surface. This is a compensating control, not a clean dependency audit. Remove the exception immediately after upgrading to the official patched release and rerunning the audit without ignores.
- The ImageMath guard and updated audit rationale are committed to PR #44. The Pillow exception remains temporary and must be removed only after the official patched package is published and installed.

Automated checks do not establish physical-device acceptance, production deployment readiness, release signing, or live third-party AI/email provider operation. Account lifecycle tests use a mocked email sender; real Resend delivery remains unverified.

- Android CI can build and launch the debug app without a staging backend by using a reserved `.invalid` API hostname. This safely exercises APK assembly and the WebView entry/recovery UI without contacting production. Live registration, media upload, API integration, and backend CORS checks are skipped unless both `VITE_TEST_API_BASE_URL` and `FLEXY_ANDROID_TEST_BACKEND_ACK=isolated-non-production-backend` are configured for a separately provisioned, verified non-production backend over HTTPS. Never point this workflow at production or weaken the isolation gate.

### Latest CI status (Dec 22, 2026)

- Current PR #44 head: `59307f4d74f79bba0c0bce41ac32befb90e83468`.
- Push full-CI run [51023277387](https://github.com/OsanDev/flexy-ai/actions/runs/51023277387): all five jobs passed.
- PR full-CI run [51023287748](https://github.com/OsanDev/flexy-ai/actions/runs/51023287748): all five jobs passed.
- Android push run [51023277403](https://github.com/OsanDev/flexy-ai/actions/runs/51023277403) and Android PR run [51023287632](https://github.com/OsanDev/flexy-ai/actions/runs/51023287632): both passed APK assembly, emulator installation/launch, artifact archive, and artifact upload.
- Android emulator verification used the expected offline/recovery entry UI because no isolated staging backend is configured. It proves APK build and emulator startup, not live registration, uploads, or API integration.
- The Android debug artifacts are available from each Actions run's **Artifacts** section and expire on Jan 5, 2027.
- The dependency audit still contains one documented, narrowly scoped Pillow CVE exception; a green job does not mean the dependency set is vulnerability-free.


### Latest verification update (Dec 26, 2026)

- PR #44 head `a98e128d4c63042641744bc6348879ac58682e0e`: main CI (PR) [51887845562](https://github.com/OsanDev/flexy-ai/actions/runs/51887845562), main CI (push) [51887842377](https://github.com/OsanDev/flexy-ai/actions/runs/51887842377), Android emulator (PR) [51887845602](https://github.com/OsanDev/flexy-ai/actions/runs/51887845602), Android emulator (push) [51887842376](https://github.com/OsanDev/flexy-ai/actions/runs/51887842376), and synthetic backup/restore (PR) [51887845630](https://github.com/OsanDev/flexy-ai/actions/runs/51887845630) all completed successfully.
- The backup/restore result is limited to synthetic CI fixtures; it is not evidence of encrypted off-site backups or a production restore drill.
- PR #44 remains open, draft, and unmerged. No release-signing workflow has been run because protected signing secrets are not configured; no signed APK/AAB has been verified.

## Release gates

| Gate | Status | Required evidence |
|---|---|---|
| Physical Android acceptance | Open; deliberately deferred until automated and release preparation work is complete | Install on a real supported phone; verify sign-in, import, timeline edits, save/reopen, MP4 export and playback, and sign-out. |
| Release signing | Open | Configure protected signing credentials outside the repository; produce and verify a signed release APK/AAB. Never commit keystores or passwords. |
| Email verification | Implemented; live delivery open | Registration requires verification before sign-in; hashed, expiring, single-use tokens and resend rate limits are covered by backend tests. Real Resend delivery still needs verified sender/domain and production credentials. |
| Password recovery | Implemented; live delivery open | Hashed, expiring, single-use reset tokens, non-enumerating responses, rate limits, and revocation of existing sessions are covered by backend tests. Real email delivery remains unverified. |
| Production proxy configuration | Implemented; production validation open | `FLEXY_BACKEND_HOST` configures the TLS upstream at runtime and is validated before NGINX starts. Latest CI Docker/reverse-proxy integration passed. A real deployment hostname and end-to-end TLS/proxy test are still required. |
| Trusted proxy secret | Runtime validation implemented; deployment provisioning open | NGINX startup now rejects a missing secret, secrets shorter than 32 characters, and characters unsafe for template substitution. CI includes negative tests for missing/weak secrets. Provision a unique high-entropy `FLEXY_TRUSTED_PROXY_SECRET` through the deployment secret manager, never source control, and verify trusted client-IP relay end to end. |
| Persistent data backup and restore | Synthetic CI test passed; production operations open | Disposable backup/restore CI now verifies SQLite, media/render fixtures, checksum integrity and tamper rejection. Still required: choose a private off-host destination, implement encryption and scheduled backups, define retention/RPO/RTO, and complete an isolated restore drill using a real deployment backup. A persistent volume alone is not a backup. |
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


### Latest verification update (Dec 26, 2026 — commit cb57f59a28369ef6e38e183275a97ab44ab854ac)

- PR #44 full CI [51898935118](https://github.com/OsanDev/flexy-ai/actions/runs/51898935118): completed successfully; all five jobs passed, including backend tests/real MP4 smoke tests, frontend typecheck/timeline tests/production build, Playwright, dependency audit, and Docker/reverse-proxy integration.
- PR #44 Android emulator verification [51898935086](https://github.com/OsanDev/flexy-ai/actions/runs/51898935086): completed successfully; APK build, emulator install, and launch passed. Without an explicitly configured isolated staging backend, this is APK/WebView entry-state verification only; live registration and media/API integration are not established.
- PR #44 synthetic backup/restore verification [51898935053](https://github.com/OsanDev/flexy-ai/actions/runs/51898935053): completed successfully. This remains synthetic CI evidence, not a production backup or restore drill.
- Push-triggered Android verification [51898930485](https://github.com/OsanDev/flexy-ai/actions/runs/51898930485): completed successfully.
- Push-triggered full CI [51898930482](https://github.com/OsanDev/flexy-ai/actions/runs/51898930482): still in progress at the time this document was updated; four jobs completed successfully and the backend/MP4 smoke-test job remained running. Do not count this run as passed until GitHub reports a completed success.
- PR #44 head remains `cb57f59a28369ef6e38e183275a97ab44ab854ac`; PR remains open, draft, and unmerged.
- No signed APK/AAB has been produced: the protected Android signing secrets are not configured and the manual signing workflow has not been run.


### Latest verification update (Dec 26, 2026 — commit 66604d5515f61a465b24c30d3209b3f71efa5c8c)

- Push full CI [51899757935](https://github.com/OsanDev/flexy-ai/actions/runs/51899757935): completed successfully; all five jobs passed.
- PR full CI [51899763604](https://github.com/OsanDev/flexy-ai/actions/runs/51899763604): completed successfully; all five jobs passed.
- Push Android emulator verification [51899757921](https://github.com/OsanDev/flexy-ai/actions/runs/51899757921): completed successfully; the `Build, install, and launch FLEXY AI` job passed.
- PR Android emulator verification [51899763601](https://github.com/OsanDev/flexy-ai/actions/runs/51899763601): completed successfully; the `Build, install, and launch FLEXY AI` job passed.
- PR synthetic backup/restore verification [51899763638](https://github.com/OsanDev/flexy-ai/actions/runs/51899763638): completed successfully. This validates only the synthetic CI fixtures and does not establish encrypted off-site backups, production retention, or a production restore drill.
- These runs supersede the earlier in-progress status recorded for the Android workflows. Emulator success does not establish physical-phone acceptance or live backend integration.
- PR #44 remains open, draft, and unmerged. No production deployment or release has been performed.
