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

- Backend CI passed on commit `05a11edd1aca1b673d0cb8309bb83e0d0a80bd47`, including Python compilation, the pytest suite, and the real FFmpeg MP4 render smoke test.
- Frontend CI passed on the same commit, including TypeScript checking, Vite production build, timeline-core tests, and the Playwright browser workflow. The Playwright workflow uses mocked API responses.
- Android debug APK assembly and installation succeeded on the emulator on commit `05a11edd1aca1b673d0cb8309bb83e0d0a80bd47`. The app launch smoke check failed because the software-emulated device became CPU-saturated and the Monkey launch command aborted before the app process could be confirmed.
- The Android workflow now uses a standalone smoke-test script, an explicit Capacitor MainActivity launch, and a lighter default emulator image. Verification is pending on commit `088b4436f0f6bba3221a6c0b405d92bfd8cabcbb`.
- The browser E2E scenario mocks API responses. A separate live-backend end-to-end verification remains required.
- The development backend has not completed a production security or operational review. Do not treat the current development deployment as production-approved.

