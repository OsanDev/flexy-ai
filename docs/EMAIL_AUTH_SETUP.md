# Transactional email setup

FLEXY AI uses SMTP only for email verification and password recovery. The application does not provide an email service itself; configure a transactional email provider before enabling these flows in a deployed environment.

## Required production settings

Set these values as **server-side environment variables / secrets** on the backend service:

| Variable | Purpose |
| --- | --- |
| `FLEXY_SMTP_HOST` | SMTP server hostname from your provider |
| `FLEXY_SMTP_PORT` | Provider's TLS port (commonly 587 for STARTTLS or 465 for implicit TLS) |
| `FLEXY_SMTP_USERNAME` | SMTP username, if required by the provider |
| `FLEXY_SMTP_PASSWORD` | SMTP credential or provider-issued SMTP key |
| `FLEXY_EMAIL_FROM` | Verified sender address accepted by the provider |
| `FLEXY_PUBLIC_URL` | Public HTTPS origin of the deployed frontend, e.g. `https://app.example.com` |

Choose exactly the TLS mode supported by the provider:

- Port 587 commonly uses `FLEXY_SMTP_STARTTLS=true` and `FLEXY_SMTP_IMPLICIT_TLS=false`.
- Port 465 commonly uses `FLEXY_SMTP_STARTTLS=false` and `FLEXY_SMTP_IMPLICIT_TLS=true`.

Do not disable both TLS modes. The backend rejects a non-TLS SMTP connection. Set `FLEXY_SMTP_TIMEOUT_SECONDS` only if the provider requires a different timeout; the default is 10 seconds.

## Frontend and origin configuration

1. Deploy the frontend at the HTTPS origin configured in `FLEXY_PUBLIC_URL`.
2. Configure the backend's `FLEXY_CORS_ORIGINS` to include that exact frontend origin (scheme and host, without a trailing slash).
3. Configure the frontend's `VITE_API_BASE_URL` to the public backend API origin.
4. Ensure the frontend route can load the application at `/` with either `?verify_email=<token>` or `?reset_password=<token>`. The current UI consumes the token and removes it from the address bar.
5. Use secure production cookies and HTTPS throughout. Do not copy the local-development values from `backend/.env.example` into production.

## Safe provider setup

- Create a dedicated transactional-mail credential with the minimum permissions needed to send mail.
- Verify the sender domain/address with the provider and configure the DNS records it requires (typically SPF and DKIM; follow the provider's current instructions).
- Store SMTP credentials only in the hosting platform's secret/environment-variable manager. Never commit them, put them in frontend variables, screenshots, issue comments, or chat messages.
- Use a provider sandbox or an allowlisted test recipient during initial verification. Do not send test messages to people who have not agreed to receive them.
- Restrict access to production secrets and rotate the SMTP credential if it is exposed.

## End-to-end acceptance checklist

Run this against a staging deployment first, using a test account and a mailbox you control:

- [ ] Confirm the backend starts with the SMTP settings and HTTPS `FLEXY_PUBLIC_URL`.
- [ ] Request email verification while signed in; confirm the message arrives from the verified sender.
- [ ] Open the verification link; confirm the UI reports success and the token is removed from the URL.
- [ ] Request a password reset; confirm the response remains generic and does not reveal whether an account exists.
- [ ] Confirm the reset email arrives, its link opens the deployed frontend, and a new password can be submitted.
- [ ] Confirm the reset link cannot be reused and expires after 30 minutes.
- [ ] Confirm password reset revokes existing sessions and the new password can sign in.
- [ ] Confirm an untrusted Origin is rejected for reset requests.
- [ ] Check provider delivery logs and backend logs for errors without logging or sharing token values, passwords, or SMTP credentials.

Browser automation tests use mocked API responses; they do **not** prove that a real SMTP provider delivered mail. Mark email delivery as verified only after completing the staging mailbox checks above. Repeat a small smoke test after changing provider credentials, sender identity, frontend domain, or backend origin configuration.

## Operational notes

- Verification links expire after 24 hours; password-reset links expire after 30 minutes.
- Action tokens are stored as SHA-256 digests and are single-use.
- Password-reset requests intentionally return the same public message whether or not the email address belongs to an account. A delivery/configuration failure is logged by error type, not exposed through account-specific responses.
- Verification requests can return a temporary-unavailable response when delivery is not configured or fails.
- Email verification is recorded but is not currently enforced as a login requirement. Do not advertise mandatory verified-email access until a separate product decision, UI status, and enforcement tests are implemented.
