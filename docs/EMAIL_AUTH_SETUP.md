# Transactional email setup

FLEXY AI account-recovery endpoints use SMTP with transport encryption. Configure these values on the backend service only:

- `FLEXY_SMTP_HOST`: SMTP hostname.
- `FLEXY_SMTP_PORT`: normally 587 for STARTTLS or 465 for implicit TLS.
- `FLEXY_SMTP_USERNAME` and `FLEXY_SMTP_PASSWORD`: provider credentials, if required.
- `FLEXY_SMTP_STARTTLS=true` for STARTTLS, or `FLEXY_SMTP_IMPLICIT_TLS=true` for implicit TLS. Do not disable both.
- `FLEXY_EMAIL_FROM`: verified sender address.
- `FLEXY_PUBLIC_URL`: public HTTPS frontend origin used to construct verification and reset links.

Never commit SMTP credentials. Keep the sender domain authenticated with the provider's recommended SPF, DKIM, and DMARC records.

## Current implementation boundary

The backend exposes:

- `POST /api/auth/verification/request` (authenticated; CSRF-protected)
- `POST /api/auth/verification/confirm`
- `POST /api/auth/password-reset/request`
- `POST /api/auth/password-reset/confirm`

Action tokens are random, stored as SHA-256 digests, expire, and can only be consumed once. Password reset invalidates existing sessions. Reset-request responses are generic to avoid disclosing whether an email address has an account.

The frontend still needs to process `?verify_email=` and `?reset_password=` links and provide the corresponding confirmation screens. Registration and login do not yet enforce verified-email status. Real SMTP delivery and end-to-end browser testing remain release gates.
