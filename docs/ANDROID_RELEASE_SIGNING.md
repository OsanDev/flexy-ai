# JODIVK Android release signing

The manual workflow `.github/workflows/android-release-signing.yml` builds a release APK and Android App Bundle (AAB), then verifies both signatures. It does not create, rotate, or store a signing key for you.

## Required GitHub Actions configuration

Set these repository secrets in GitHub Settings → Secrets and variables → Actions:

- `ANDROID_KEYSTORE_BASE64`: Base64 encoding of the existing Android upload/release keystore file.
- `ANDROID_KEYSTORE_PASSWORD`: Keystore password.
- `ANDROID_KEY_ALIAS`: Exact alias in the keystore.
- `ANDROID_KEY_PASSWORD`: Private-key password for that alias.

Set the repository variable `FLEXY_PRODUCTION_API_BASE_URL` to the intended HTTPS API origin. The workflow refuses to run without it and rejects non-HTTPS URLs.

Never commit the keystore, passwords, or signing material. Never paste them into chat, issues, pull requests, or logs. Restrict who can edit workflow files and access Actions secrets. Keep an encrypted offline backup of the keystore and its passwords in a secure password manager; losing the key can prevent future updates under the same signing identity.

## Run and verify

1. Configure the four secrets and the API URL variable in GitHub.
2. Open Actions → **JODIVK signed Android release** → Run workflow.
3. Confirm the run completes the **Verify release signatures** step.
4. Download the short-lived `jodivk-signed-android-release` artifact and retain it securely.

A successful signature check proves cryptographic signing only. It does not prove the API is deployed correctly, email delivery works, the app passed physical-device acceptance, or the app is ready for Play Store publication. Do not distribute the artifact until the separate production-readiness gates are reviewed.
