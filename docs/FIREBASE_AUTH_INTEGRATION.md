# Firebase Authentication Integration

## Current architecture
- The web app currently authenticates with the FLEXY API using email/password.
- The API issues its own HttpOnly session cookie and uses that user ID to own projects.
- Firebase project: `flexy-ai-6efaf`.
- Enabled Firebase providers confirmed by the project owner: Email/Password, Google, and Phone.

## Required integration design
1. Add the Firebase Web SDK to the Vite frontend and initialize it from environment variables. Do not commit project configuration or credentials into source control.
2. Implement email/password, Google, and phone OTP sign-in using Firebase Authentication. Phone flow must include the required reCAPTCHA verifier and handle SMS quota/rate-limit errors clearly.
3. Send Firebase ID tokens to a dedicated backend exchange endpoint over HTTPS.
4. Verify ID tokens on the backend using Firebase Admin SDK with a server-side service account credential stored only as a Railway secret. Never accept an unverified client-supplied UID or email.
5. Map verified Firebase identities to stable FLEXY users. Preserve existing project ownership: link an existing email account only after proving ownership, and never silently merge accounts based only on an unverified email claim.
6. After verification, issue the existing FLEXY HttpOnly session cookie and CSRF token so project APIs continue using their established authorization model.
7. Add sign-out, auth-state restoration, password reset, useful structured error messages, and tests for provider flows and account-linking edge cases.

## Deployment and verification gates
- Add frontend Firebase configuration as Railway environment variables.
- Add Firebase Admin service-account credentials as a protected Railway secret, not a repository file.
- Confirm the production frontend origin is in Firebase Authorized domains.
- Test email registration/login/reset, Google sign-in, phone OTP, session persistence, sign-out, and existing project access.
- Run frontend typecheck/build, backend tests, browser tests, and Android emulator workflow before merging.

## Current user setup
- Firebase project and web app have been created.
- Email/Password, Google, and Phone providers have been enabled.
- The production frontend domain has been added to Authorized domains.
- SMS quota is currently 10 messages/day for this new project; do not promise higher throughput without billing/quota configuration.
