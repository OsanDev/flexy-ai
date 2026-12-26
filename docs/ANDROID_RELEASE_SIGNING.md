# JODIVK Android release signing

The signed Android release workflow is manual-only:
`.github/workflows/android-release-signing.yml`

It builds both a release APK and Android App Bundle (AAB), verifies both signatures, and uploads them as a short-lived GitHub Actions artifact. It does not publish to Google Play or deploy anything.

## Required GitHub Actions secrets

Before running the workflow, add these four repository Actions secrets under **Settings → Secrets and variables → Actions**:

- `ANDROID_KEYSTORE_BASE64`: base64-encoded contents of the release keystore file.
- `ANDROID_KEYSTORE_PASSWORD`: keystore password.
- `ANDROID_KEY_ALIAS`: alias of the signing key.
- `ANDROID_KEY_PASSWORD`: password for that key.

Never commit a keystore, put credentials in repository variables, paste them into chat, or print them in workflow logs. Use the same protected signing key for future updates to the same Android application. Keep a secure offline backup of the keystore and its credentials; losing them can prevent future updates signed with the same identity.

The workflow writes the decoded keystore only to the ephemeral GitHub runner's temporary directory, restricts its file permissions, and removes it at the end of the job. Before Gradle runs, it uses `keytool -list` to validate that the keystore opens and contains the configured alias. Secrets are passed through environment variables and are not written into the repository.

## Run

1. Open **Actions → JODIVK signed Android release build**.
2. Select **Run workflow** on the intended branch.
3. Wait for both APK and AAB signature checks to pass.
4. Download the `jodivk-signed-android-release` artifact and retain it securely.

A successful workflow proves that the generated artifacts are signed and structurally verifiable. It does not by itself prove physical-device acceptance, Play Console policy compliance, or production readiness. Do not distribute the artifact until the remaining release gates are complete.
