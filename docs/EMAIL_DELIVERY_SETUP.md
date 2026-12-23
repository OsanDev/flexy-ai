# Transactional email and account verification

JODIVK uses the Resend HTTP API for account-verification messages. The sender
adapter is implemented in `backend/app/email_delivery.py`. It deliberately
fails closed when required configuration is missing.

## Required deployment variables

Configure these in the backend hosting provider's secret/environment settings:

| Variable | Purpose |
|---|---|
| `RESEND_API_KEY` | Resend API key. Keep it in the secret manager; never commit it. |
| `FLEXY_EMAIL_FROM` | Verified sender identity, for example `JODIVK <accounts@your-verified-domain.example>`. |
| `FLEXY_PUBLIC_APP_URL` | Public HTTPS URL of the web app, without a trailing slash. |

The sender adapter does not print credentials, recipient data, verification
tokens, or provider response bodies to logs. It uses a 10-second request timeout.

## Resend setup checklist

1. Add the sending domain in Resend.
2. Publish the exact DNS records Resend provides for domain verification and
   email authentication (SPF/DKIM, and DMARC according to the domain policy).
3. Wait until Resend reports the domain as verified.
4. Create a restricted API key for the JODIVK backend.
5. Add the three variables above to the backend deployment environment.
6. Trigger a controlled test message only after the sender domain is verified.
7. Confirm delivery, link destination, expiry behavior, and spam placement using
   a test mailbox and a real device.

Do not paste API keys into chat, source files, issue comments, workflow logs, or
screenshots. Do not use a personal mailbox as the production sender identity.

## Implemented verification behavior

The current email-verification branch implements:
- Registration returns HTTP 202 and does not issue an authenticated session.
- Verification tokens are stored as SHA-256 digests, expire, and can be consumed
  only once.
- The verification endpoint activates the verified-email state.
- Login and session resolution reject accounts that have not verified their email.
- Resend responses do not disclose whether an account exists and are rate-limited.
- The frontend presents a pending-verification state, supports resend, handles
  verification links, and removes the token from the visible URL before calling
  the API.
- Automated backend and browser tests use a CI-only email outbox.

## Current verification status

Automated backend, frontend, browser, Docker integration, and Android emulator
checks passed on commit
`6a1572bc3bb480fdb7bc4d5295a6169411c593b3` in PR #47. This does **not** prove
live Resend delivery. The real-provider gate remains open until the sender
domain is verified, deployment secrets are configured, and a controlled
message is received and successfully used on a real mailbox/device.
