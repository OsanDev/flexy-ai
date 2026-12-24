#!/usr/bin/env bash
set -euo pipefail

: "${BACKUP_ARCHIVE:?Set BACKUP_ARCHIVE to a verified backup archive}"
: "${RESTORE_DIR:?Set RESTORE_DIR to a new, non-existent destination directory}"
command -v sqlite3 >/dev/null || { echo "sqlite3 is required" >&2; exit 1; }
command -v tar >/dev/null || { echo "tar is required" >&2; exit 1; }
[ -f "$BACKUP_ARCHIVE" ] || { echo "Backup archive not found" >&2; exit 1; }
[ -f "$BACKUP_ARCHIVE.sha256" ] || { echo "Checksum file not found" >&2; exit 1; }
sha256sum -c "$BACKUP_ARCHIVE.sha256"
[ ! -e "$RESTORE_DIR" ] || { echo "RESTORE_DIR already exists; refusing to overwrite" >&2; exit 1; }

# Reject absolute paths and traversal before extraction.
while IFS= read -r entry; do
  case "$entry" in /*|../*|*/../*|*/..) echo "Unsafe archive path: $entry" >&2; exit 1;; esac
done < <(tar -tzf "$BACKUP_ARCHIVE")
parent="$(dirname "$RESTORE_DIR")"
mkdir -p "$parent"
stage="$(mktemp -d "$parent/.jodivk-restore.XXXXXX")"
trap 'rm -rf "$stage"' EXIT
tar -xzf "$BACKUP_ARCHIVE" -C "$stage"
[ -f "$stage/data/flexy.sqlite3" ] || { echo "Archive is missing database" >&2; exit 1; }
if find "$stage" -type l -print -quit | grep -q .; then
  echo "Archive contains symlinks; refusing restore" >&2
  exit 1
fi
integrity="$(sqlite3 "$stage/data/flexy.sqlite3" "PRAGMA integrity_check;")"
[ "$integrity" = "ok" ] || { echo "SQLite integrity check failed: $integrity" >&2; exit 1; }
mkdir -p "$stage/data/media" "$stage/data/renders"
mv "$stage/data" "$RESTORE_DIR"
echo "Validated restore staged at: $RESTORE_DIR"
echo "Review ownership and permissions before configuring the application to use this directory."
