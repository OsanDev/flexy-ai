# Firebase Admin configuration for FLEXY AI

Firebase provider sign-in is verified by the FLEXY backend. The browser's Firebase
configuration is public client configuration; it is not proof of identity. The
backend must verify every ID token with Firebase Admin before creating a FLEXY
session.

## Railway backend variables

Set these only on the **FLEXY backend** service:

- `FIREBASE_PROJECT_ID=flexy-ai-6efaf`
- `GOOGLE_APPLICATION_CREDENTIALS` only if using a mounted service-account file.

For Railway, prefer its private secret/file mechanism for the Firebase Admin
service-account credential. Do not put private key JSON in GitHub, frontend
`VITE_*` variables, logs, screenshots, or chat. Application Default Credentials
must be available to the backend process. The backend rejects provider sign-in
when Admin credentials or the matching project ID are missing.

## Current scope

The server-side verifier accepts Firebase Google and Firebase email/password
sign-in provider claims. Phone sign-in is deliberately not enabled in FLEXY's
backend yet: phone-only accounts need a deliberate database migration because
the legacy FLEXY user table requires a unique email and password hash.

Do not automatically attach a Firebase identity to an existing FLEXY account
because the email addresses match. Account linking must require proof of control
of the existing FLEXY account and a separate explicit linking flow.

## Verification

After credentials are configured, test a real Firebase sign-in against the
backend, verify the ID token server-side, map the Firebase UID to a stable FLEXY
user ID, and issue the existing HttpOnly FLEXY session plus CSRF token. Until
that exchange endpoint and identity mapping are implemented and tested, this
verifier alone does not make Google sign-in operational.
