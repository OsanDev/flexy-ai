#!/usr/bin/env bash
set -euo pipefail

: "${FLEXY_DATA_DIR:?Set FLEXY_DATA_DIR to the stopped application's data directory}"
: "${BACKUP_DIR:?Set BACKUP_DIR to a separate private backup destination}"
command -v sqlite3 >/dev/null || { echo "sqlite3 is required" >&2; exit 1; }
command -v tar >/dev/null || { echo "tar is required" >&2; exit 1; }

data_dir="$(realpath "$FLEXY_DATA_DIR")"
mkdir -p "$BACKUP_DIR"
backup_dir="$(realpath "$BACKUP_DIR")"
case "$backup_dir/" in "$data_dir/"*) echo "BACKUP_DIR must be outside FLEXY_DATA_DIR" >&2; exit 1;; esac
test -f "$data_dir/flexy.sqlite3" || { echo "Database not found" >&2; exit 1; }

stamp="$(date -u +%Y%m%dT%H%M%SZ)"
stage="$(mktemp -d)"
archive="$backup_dir/jodivk-$stamp.tar.gz"
trap 'rm -rf "$stage"' EXIT
mkdir -p "$stage/data"
sqlite3 "$data_dir/flexy.sqlite3" ".backup '$stage/data/flexy.sqlite3'"
for item in media renders; do
  if [ -d "$data_dir/$item" ]; then
    cp -a "$data_dir/$item" "$stage/data/$item"
  else
    mkdir -p "$stage/data/$item"
  fi
done
integrity="$(sqlite3 "$stage/data/flexy.sqlite3" "PRAGMA integrity_check;")"
[ "$integrity" = "ok" ] || { echo "SQLite integrity check failed: $integrity" >&2; exit 1; }
tar -C "$stage" -czf "$archive" data
sha256sum "$archive" > "$archive.sha256"
echo "Backup created: $archive"
echo "Encrypt this archive with your approved encryption tool before off-host storage."
