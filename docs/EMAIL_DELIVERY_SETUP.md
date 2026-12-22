# Transactional email configuration

JODIVK uses the Resend HTTP API for account-verification messages. The sender
adapter is implemented in `backend/app/email_delivery.py`; it deliberately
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
7. Confirm delivery and inspect spam placement using a test mailbox.

Do not paste API keys into chat, source files, issue comments, workflow logs, or
screenshots. Do not use a personal mailbox as the production sender identity.

## Scope and current status

This commit adds and tests the provider adapter only. It does **not** yet create
verification tokens, expose verification/resend endpoints, block unverified
sign-in, or add the verification screen to the frontend. Email verification
must not be marked complete until those pieces and end-to-end tests pass.
