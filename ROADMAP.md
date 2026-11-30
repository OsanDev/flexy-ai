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

- The Android workflow previously built the debug APK successfully, but its emulator did not boot because the runner was configured to disable acceleration without enabling software emulation.
- The workflow has been updated to allow the Android emulator's software fallback. A new run is in progress; Android is not yet verified.
- Backend and browser CI quality gates have been added. Their first full results are pending.
- The existing browser E2E scenario mocks the API. A separate real-backend end-to-end verification remains required.
- The backend README explicitly notes that production security and operations review is outstanding. Do not treat the current development deployment as production-approved.

## Release gate

The app is ready for the UI-design and release-polish phase only after the functional, backend, real-media export, security, and Android acceptance checks above have passed. Any skipped test must be listed as a known limitation rather than silently counted as a pass.
