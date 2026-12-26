# JODIVK backup and restore runbook

## Scope and current limitation

The backend stores its SQLite database at `$FLEXY_DATA_DIR/flexy.sqlite3`, uploaded media in `media/`, and rendered exports in `renders/`. If `FLEXY_DATA_DIR` is unset, the application uses a repository-local `data/` directory.

The repository currently has persistence and interrupted-render recovery logic, but that is not a backup system. No automated off-site backup, encryption-at-rest guarantee, restore drill, or retention enforcement is established by this document. Do not describe a deployment as recoverable until a restore has actually been tested.

## Before production

- Configure `FLEXY_DATA_DIR` to a durable mounted volume, not an ephemeral container filesystem.
- Select a private backup destination separate from the application volume and repository.
- Select an approved encryption method and keep encryption keys separately from the backup destination.
- Define the required recovery point objective (maximum acceptable data loss) and recovery time objective (maximum acceptable outage).
- Define retention with the service owner and applicable privacy obligations; delete expired backup copies securely.
- Ensure backups do not contain application secrets, signing keys, or provider credentials.

## Create a consistent backup

Schedule a maintenance window. Stop the application and any worker that can write to the database, media, or render directories. Do not copy a live SQLite database file with ordinary filesystem copy.

Example on the host, after setting `FLEXY_DATA_DIR` and `BACKUP_DIR` to the actual mounted paths:

```bash
set -euo pipefail
: "${FLEXY_DATA_DIR:?Set the application's data directory}"
: "${BACKUP_DIR:?Set a separate private backup destination}"
test -d "$FLEXY_DATA_DIR"
mkdir -p "$BACKUP_DIR"
case "$(realpath "$BACKUP_DIR")/" in
  "$(realpath "$FLEXY_DATA_DIR")/"*) echo "Backup destination must be outside application data"; exit 1 ;;
esac
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
stage="$(mktemp -d)"
trap 'rm -rf "$stage"' EXIT
mkdir -p "$stage/data"
sqlite3 "$FLEXY_DATA_DIR/flexy.sqlite3" ".backup '$stage/data/flexy.sqlite3'"
test -d "$FLEXY_DATA_DIR/media" && cp -a "$FLEXY_DATA_DIR/media" "$stage/data/"
test -d "$FLEXY_DATA_DIR/renders" && cp -a "$FLEXY_DATA_DIR/renders" "$stage/data/"
sqlite3 "$stage/data/flexy.sqlite3" "PRAGMA integrity_check;" | grep -qx "ok"
tar -C "$stage" -czf "$BACKUP_DIR/jodivk-$stamp.tar.gz" data
sha256sum "$BACKUP_DIR/jodivk-$stamp.tar.gz" > "$BACKUP_DIR/jodivk-$stamp.tar.gz.sha256"
```

The application remains stopped until the archive is encrypted using the deployment's approved encryption tool and uploaded to its private backup destination. Verify the encrypted copy and checksum before resuming service. Do not leave plaintext archives on shared or public storage. The example is a manual runbook, not an automated or production-tested backup job.

## Restore procedure

1. Declare an outage and stop the API and all background workers.
2. Retrieve the chosen encrypted backup and verify its checksum before decrypting it into a restricted temporary directory.
3. Extract to a new staging directory; never extract directly over the live data directory.
4. Run `sqlite3 <staging>/data/flexy.sqlite3 "PRAGMA integrity_check;"` and require exactly `ok`.
5. Confirm the expected database, media, and render files exist and that the extracted paths contain no unexpected files or symlinks.
6. Preserve the current data directory as a separate rollback copy, then replace it with the validated restored directory on the same mounted filesystem.
7. Restore the service account ownership and restrictive permissions; restart the API and workers.
8. Verify health, test login with a controlled account, confirm a known project and media item, and perform a small test export.
9. Record the backup identifier, restore start/end time, validation results, and any data loss.

Never run a restore against production without an approved maintenance window and a separate rollback copy.

## Acceptance evidence required

A backup is accepted only after a scheduled backup has been encrypted and stored off-host, its checksum verified, and a restore drill has recovered the database plus representative media and renders into an isolated environment. Record measured recovery point and recovery time. Until that evidence exists, backup/restore remains an open production-readiness gate.
