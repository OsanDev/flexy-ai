# Email recovery browser test validation

This validation branch is based on the email recovery feature branch and adds dedicated Playwright coverage in `frontend-reference/apps/web/e2e/auth-recovery.spec.ts`.

The browser tests cover:
- Generic password-reset request confirmation without exposing account existence.
- Password-reset token handling, form submission, and URL cleanup.
- Email-verification token handling, success feedback, and URL cleanup.

The tests use mocked API responses. They validate frontend request/interaction behavior, not real SMTP delivery or a live email provider. The backend API and delivery configuration still require separate production validation.
