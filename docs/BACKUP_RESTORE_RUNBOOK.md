# JODIVK Backup and Restore Runbook

**Status: operational procedure drafted; automated backup tooling and a successful restore drill are still required.** This runbook is not evidence that backups currently exist.

## What must be protected

The backend stores related state under `FLEXY_DATA_DIR`:

- `flexy.sqlite3`: users, sessions, projects, project versions, media metadata, and render jobs.
- `media/`: uploaded source media.
- `renders/`: completed render outputs and temporary render files.

The database and both file directories form one recovery unit. Backing up only the SQLite file or only the persistent volume configuration is insufficient.

## Safety requirements

1. Never use GitHub Actions artifacts, a public repository, or a developer phone as the production backup destination.
2. Back up only to storage controlled by the project owner with restricted access.
3. Encrypt the archive before it leaves the trusted host. Use an established authenticated-encryption tool such as `age`; keep the private decryption identity separate from the backup destination.
4. Never put encryption identities, passwords, provider keys, database contents, or customer media in Git, workflow logs, or chat.
5. Do not test restore over the live production data directory. Restore into a new isolated directory/volume first.
6. Record backup timestamp, application commit, archive size, checksum, and restore-test result without recording user data.

## Consistent manual backup procedure

This procedure deliberately requires a maintenance window. It does not claim to provide a hot, zero-downtime snapshot.

1. Announce maintenance and stop accepting uploads, project writes, and new renders.
2. Wait for active render jobs to finish or be safely cancelled. Confirm no worker can still write to `media/`, `renders/`, or SQLite.
3. Stop the backend and every render worker cleanly. Confirm their processes/containers have exited.
4. On the trusted host, set `DATA_DIR` to the actual mounted `FLEXY_DATA_DIR`. Do not guess the path.

   ```sh
   set -eu
   : "${DATA_DIR:?Set DATA_DIR to the actual FLEXY_DATA_DIR}"
   test -f "$DATA_DIR/flexy.sqlite3"
   test -d "$DATA_DIR/media"
   test -d "$DATA_DIR/renders"
   sqlite3 "$DATA_DIR/flexy.sqlite3" 'PRAGMA integrity_check;'
   ```

   Continue only if SQLite reports exactly `ok`.

5. Create a private temporary archive on a filesystem with sufficient free space. Keep the temporary unencrypted archive on the trusted host only, with restrictive permissions.

   ```sh
   umask 077
   BACKUP_DIR="${BACKUP_DIR:?Set a restricted backup staging directory}"
   mkdir -p "$BACKUP_DIR"
   STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
   tar -C "$DATA_DIR" -czf "$BACKUP_DIR/jodivk-$STAMP.tar.gz" .
   sha256sum "$BACKUP_DIR/jodivk-$STAMP.tar.gz" > "$BACKUP_DIR/jodivk-$STAMP.tar.gz.sha256"
   ```

6. Encrypt the archive to the approved `age` recipient. The recipient is a public key; never place the private identity on the application host.

   ```sh
   : "${AGE_RECIPIENT:?Set the approved age public recipient}"
   age -r "$AGE_RECIPIENT" -o "$BACKUP_DIR/jodivk-$STAMP.tar.gz.age" "$BACKUP_DIR/jodivk-$STAMP.tar.gz"
   sha256sum "$BACKUP_DIR/jodivk-$STAMP.tar.gz.age" > "$BACKUP_DIR/jodivk-$STAMP.tar.gz.age.sha256"
   ```

7. Verify the encrypted file checksum, transfer only the encrypted archive and its checksum to the restricted backup destination, and verify the checksum again after transfer.
8. Remove the unencrypted staging archive securely according to the host's storage policy. Do not assume ordinary file deletion securely erases flash storage or snapshots.
9. Restart the application and workers, then verify health and normal operation.

## Restore drill

Perform this drill in an isolated environment with no route to production services or production credentials.

1. Retrieve an encrypted backup and verify its recorded SHA-256 checksum before decrypting.
2. Decrypt using the separately protected private `age` identity.
3. Extract into a newly created, empty restore directory. Never extract over an existing data directory.
4. Run `sqlite3 RESTORE_DIR/flexy.sqlite3 'PRAGMA integrity_check;'`; require exactly `ok`.
5. Check that `media/` and `renders/` exist and compare their file counts and total sizes with the backup record.
6. Start the matching application version against the isolated restored directory, with outbound email and AI provider calls disabled or safely mocked.
7. Verify that representative projects and media metadata can be read, and that a known media file exists and is readable. Do not expose restored personal data in logs or screenshots.
8. Record pass/fail, duration, application commit, backup timestamp, and any missing-file findings. Destroy the isolated restore environment securely after the drill.

## Retention and recovery objectives

Before public production, the owner must approve and document:

- Backup frequency and maximum acceptable data loss (RPO).
- Maximum acceptable service recovery time (RTO).
- Retention duration and deletion schedule, including backups containing deleted-account data.
- Backup destination, access control, encryption-key custody, and key-loss recovery.
- Monitoring/alerting for missed or failed backups.
- A recurring restore-drill schedule and evidence retention.

Do not claim account deletion is complete across backups until the retention and expiry process is implemented and verified.

## Release gate

This runbook alone does **not** close the backup/restore release gate. Closure requires automated or reliably scheduled backups, encrypted off-host storage, documented retention/RPO/RTO, monitoring, and a successful restore drill from an actual backup.
