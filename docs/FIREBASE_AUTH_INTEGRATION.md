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
5. Map verified Firebase identities to stable FLEXY users. Preserve existing project ownership: link an existing email account only after proving ownership, and never silently merge accounts based only on an email claim.
6. After verification, issue the existing FLEXY HttpOnly session cookie and CSRF token so project APIs continue using their established authorization model.
7. Add sign-out, auth-state restoration, password reset, useful structured error messages, and tests for provider flows and account-linking edge cases.

## Identity and account migration decisions
- Create a dedicated identity-link table with a unique constraint on (provider, Firebase UID) and a foreign key to the existing FLEXY user ID. A Firebase UID is scoped to this Firebase project; provider identity must not be inferred from a submitted email.
- Preserve the current FLEXY user ID for every linked account. Projects, media, render jobs, and revisions remain owned by that ID.
- Do not create synthetic or fake email addresses for phone-only users. The current users.email NOT NULL constraint must be migrated deliberately to support an account without an email, while retaining uniqueness for non-null email values. Update API response types and UI display labels before enabling phone-only registration.
- Existing password accounts are linked only after the user has authenticated to that existing FLEXY account and completes the provider-link flow, or through an equally strong verified re-authentication flow. Do not auto-link on matching email.
- New Firebase identities may create a FLEXY user only after the backend verifies the ID token, checks provider/verified-claim policy, and performs the identity insert and user/session creation in one database transaction.
- Identity lookup, account creation, identity linking, and session creation must be race-safe. A duplicate identity must resolve to the already-linked FLEXY account, never create a second owner.
- Firebase Admin initialization must fail closed when its protected server credential is absent or invalid. The legacy email/password API remains available during rollout; do not silently accept Firebase tokens without verification.

## Deployment and verification gates
- Add frontend Firebase configuration as Railway environment variables.
- Add Firebase Admin service-account credentials as a protected Railway secret, not a repository file.
- Confirm the production frontend origin is in Firebase Authorized domains.
- Test email registration/login/reset, Google sign-in, phone OTP, session persistence, sign-out, existing-account linking, duplicate-link races, and existing project access.
- Run frontend typecheck/build, backend tests, browser tests, and Android emulator workflow before merging.

## Current user setup
- Firebase project and web app have been created.
- Email/Password, Google, and Phone providers have been enabled.
- The production frontend domain has been added to Authorized domains.
- SMS quota is currently 10 messages/day for this new project; do not promise higher throughput without billing/quota configuration.
- Firebase Admin server credentials have not yet been configured. Never request the private service-account JSON in chat or commit it to Git.
