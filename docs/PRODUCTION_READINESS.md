# JODIVK Production Readiness

**Status: Not approved for public production release.** The current PR head has passed automated backend, frontend, browser, Docker, and Android-emulator workflows. This is not full product acceptance.

## Latest automated baseline

- PR: [#47 — Complete secure account email verification flow](https://github.com/OsanDev/flexy-ai/pull/47)
- Branch: `feature/complete-email-verification`
- Current PR head: `9ff587cfa5b569065b2f97074e0d0add791c7561`
- Full verification run: [51223893001](https://github.com/OsanDev/flexy-ai/actions/runs/51223893001) — backend tests and MP4 smoke tests, frontend typecheck/timeline tests/production build, Playwright browser workflow, and Docker Compose/reverse-proxy integration all passed.
- Android emulator run: [51223892955](https://github.com/OsanDev/flexy-ai/actions/runs/51223892955) — debug build, installation, and launch passed.
- Android push-triggered run: [51223886335](https://github.com/OsanDev/flexy-ai/actions/runs/51223886335) — passed.

These results establish automated coverage on the current PR head. They do not establish physical-device acceptance, live Resend delivery, release signing, production deployment readiness, or real third-party AI-provider operation.

## Release gates

| Gate | Status | Required evidence |
|---|---|---|
| Automated backend, frontend, browser, Docker and emulator checks | Passed on current PR head `9ff587cfa5b569065b2f97074e0d0add791c7561` | Runs `51223893001` and `51223892955`; retain these links with the release record. |
| Physical Android acceptance | Open | Install on a real supported phone; verify registration, email verification, sign-in, import, timeline edits, save/reopen, MP4 export/playback, and sign-out. |
| Live email verification delivery | Open | Verify the sender domain in Resend, configure secrets, deliver a controlled message, and verify the link on a real mailbox/device. CI's test outbox is not live delivery evidence. |
| Release signing | Open | Configure protected signing credentials outside the repository; produce and verify a signed release APK/AAB. Never commit keystores or passwords. |
| Production proxy configuration | Open | Review deployment backend origin, TLS hostname validation, proxy routing, and trusted client-IP relay. |
| Production secrets and cookie policy | Open | Configure secrets in the hosting secret manager, enforce HTTPS, secure cookies, and exact allowed origins. |
| Persistent data backup and restore | Open | Back up SQLite data and uploaded media/render files together; define encryption, retention, recovery objectives, and complete restore drills. A persistent volume alone is not a backup. |
| Real AI provider validation | Open | With approved provider credentials, test transcription, vision, AI edit planning, rate limits, failure handling, latency, and cost controls. |
| Capacity and storage architecture | Open | Load-test uploads, concurrent renders, disk growth, and job recovery; determine when to move beyond single-instance SQLite/local disk. |
| Privacy, retention, and deletion | Open | Publish accurate privacy/retention terms and verify deletion of associated projects, media, renders, and backup copies according to policy. |

## Email verification implementation

The current branch implements:
- Registration that returns HTTP 202 and sends an email-verification link rather than creating a signed-in session.
- Hashed, expiring, single-use verification tokens.
- Verification and resend endpoints, with resend rate limiting and non-enumerating responses.
- Login and session enforcement for verified accounts.
- Frontend pending-verification, resend, and verification-link handling.
- Automated tests using a CI-only email outbox.

The CI outbox is a test mechanism. It does not prove that Resend credentials, sender-domain DNS, deliverability, or real mailbox behavior are configured correctly.

## Deployment configuration notes

- Configure `RESEND_API_KEY`, `FLEXY_EMAIL_FROM`, and `FLEXY_PUBLIC_APP_URL` only in the backend hosting provider's secret/environment settings.
- Do not paste credentials into chat, source files, issue comments, workflow logs, or screenshots.
- Review production HTTPS, cookie, CORS, proxy, and trusted-proxy settings independently of local Docker integration settings.
- Back up the database and media/render storage consistently.

## Release decision

Keep PR #47 in draft and do not merge, deploy, or publish until the open release gates are completed and reviewed. Green CI or a successful emulator launch is not a substitute for physical-device, live-email, security, operational, and signing evidence.
