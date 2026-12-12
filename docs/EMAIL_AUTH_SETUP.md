# Transactional email setup

Configure transactional email on the backend only:

- `FLEXY_SMTP_HOST`, `FLEXY_SMTP_PORT`
- `FLEXY_SMTP_USERNAME`, `FLEXY_SMTP_PASSWORD` when required
- `FLEXY_SMTP_STARTTLS=true` or `FLEXY_SMTP_IMPLICIT_TLS=true`
- `FLEXY_EMAIL_FROM` as a verified sender
- `FLEXY_PUBLIC_URL` as the public HTTPS frontend origin

Never commit provider credentials. Configure sender-domain authentication with the provider.

The backend endpoints are `POST /api/auth/verification/request`, `POST /api/auth/verification/confirm`, `POST /api/auth/password-reset/request`, and `POST /api/auth/password-reset/confirm`. Tokens are random, stored as SHA-256 digests, expire, and are single-use. Password resets revoke all active sessions.

Frontend handling of `?verify_email=` and `?reset_password=` links is not yet implemented. Registration/login do not yet enforce email verification. Real SMTP delivery remains unverified.
