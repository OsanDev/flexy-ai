# FLEXY AI Roadmap: 10 Milestones

This is the shared delivery plan for FLEXY AI. A milestone is complete only after its acceptance evidence is recorded. Code presence alone is not proof of readiness.

## Foundation milestones

- [ ] **1. Project Library & Timeline** — Project creation, organization, timeline editing, undo/redo, autosave and recovery. Verify with unit, API and browser tests.
- [ ] **2. Audio Engine** — Multi-track audio, mixing, automation, waveform/beat analysis and export. Verify audible output and timing in rendered media.
- [ ] **3. AI Director** — Scene understanding, shot selection, recommendations and actionable edit plans. Verify provider-independent behavior and graceful fallback.
- [ ] **4. Speech & Caption Intelligence** — Transcription, dialogue-aware edits, subtitle timing and animated captions. Verify timestamps and rendered subtitle output.
- [ ] **5. Export & Recovery** — Render preflight, job lifecycle, cancellation, restart recovery and valid MP4 downloads. Verify with FFmpeg/ffprobe and owner-isolation tests.

## Product and release milestones

- [ ] **6. Backend health and reliability** — Production API health, database startup/recovery, dependency/configuration checks, error handling and stable service operation.
- [ ] **7. Frontend/backend integration** — Correct deployed API origin, authentication/CSRF, project/media flows, AI endpoints and render status/download. Validate against a real backend, not only mocked browser routes.
- [ ] **8. End-to-end editing verification** — Real media upload, timeline edits, audio/captions, render, and playable MP4 export. Check codec, dimensions, frame rate, duration and audio/subtitle sync.
- [ ] **9. Security and release reliability** — Authentication and project ownership, upload validation/limits, CORS/HTTPS cookies, secrets, private media/download access, failure recovery and dependency review.
- [ ] **10. Android and release readiness** — Capacitor build, emulator install/launch, real-device smoke test, release artifacts, app configuration and store-readiness checklist.

## Current verification status

- Frontend CI and backend CI passed on commit `e3dda7d20c55ca02cb0547e5ef6fa2a156e5eb20` (workflow run [46657600446](https://github.com/OsanDev/flexy-ai/actions/runs/46657600446)).
- Android debug APK assembly, emulator installation, explicit app launch, and foreground-process smoke check all passed on commit `e3dda7d20c55ca02cb0547e5ef6fa2a156e5eb20` (workflow run [46657600415](https://github.com/OsanDev/flexy-ai/actions/runs/46657600415)).
- The latest Android workflow uploaded artifact `flexy-ai-android-debug` (4,214,767 bytes; SHA-256 `eff88a278d92a8c5a83ebdcbed99f43daca4aee0c82a616924de0de049b4f6b0`). It expires on 2026-12-15. This is a debug artifact, not a production-signed release.
- Backend CI includes the backend test suite and real FFmpeg media-render checks. A prior live HTTP test exercised upload, render queueing, MP4 download and ffprobe validation. Browser Playwright E2E still uses mocked API responses; a full real-browser-to-deployed-backend workflow remains outstanding.
- Authentication login/register rate limits currently use the backend's socket peer address. The deployed frontend Nginx proxies API calls to the backend's public Railway domain, so the backend may see the frontend/edge proxy rather than the original visitor. The correct trusted client-IP path needs an architecture-level fix before production approval. Do not trust arbitrary forwarded headers.
- Railway's public edge overwrites `X-Real-IP` and `X-Forwarded-For`, but private-network requests bypass that sanitization. Uvicorn only trusts its configured proxy headers and does not consume `X-Real-IP` by itself. See [Railway networking specifications](https://docs.railway.com/networking/public-networking/specs-and-limits) and [Uvicorn proxy documentation](https://uvicorn.dev/deployment/).
- The `FLEXY_DATA_DIR=/data` persistent-volume correction and Android local-web-assets configuration are present on `main`, but `main` has not been deployed to Railway. Production data-path behavior and live frontend/backend integration therefore remain unverified.
- The Railway production branch `build/complete-project` and GitHub `main` have diverged: `main` is 44 commits ahead and 121 commits behind that branch. The production branch still contains older auth rate-limit and proxy configuration. Do not fast-forward, overwrite, or deploy `main` blindly; reconcile and review the branch histories first.
- The shared `FLEXY_TRUSTED_PROXY_SECRET` is not configured on either Railway service. The proxy-aware code is verified in CI but is not active in production.
- The development backend has not completed a production security or operational review. Do not treat the current development deployment as production-approved.
