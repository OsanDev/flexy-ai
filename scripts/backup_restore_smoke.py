#!/usr/bin/env python3
"""Disposable backup/restore smoke test; never reads application or production data."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import tempfile
import tarfile
from pathlib import Path


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_checksum(archive: Path, checksum_file: Path) -> bool:
    fields = checksum_file.read_text(encoding="utf-8").strip().split()
    if len(fields) != 2:
        return False
    expected_hash, expected_name = fields
    return expected_name == archive.name and expected_hash == digest(archive)


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="jodivk-backup-test-") as temp:
        root = Path(temp)
        source = root / "source"
        source.mkdir()
        media = source / "media"
        renders = source / "renders"
        media.mkdir()
        renders.mkdir()

        database = source / "flexy.sqlite3"
        with sqlite3.connect(database) as db:
            db.execute("CREATE TABLE projects (id TEXT PRIMARY KEY, name TEXT NOT NULL)")
            db.execute("INSERT INTO projects VALUES (?, ?)", ("synthetic-project", "Backup smoke test"))
            db.commit()

        media_file = media / "synthetic-media.bin"
        media_file.write_bytes(b"synthetic media fixture - not user content")
        render_file = renders / "synthetic-export.mp4"
        render_file.write_bytes(b"synthetic render fixture - not a playable video")

        # SQLite's backup API creates a consistent database snapshot.
        backup_root = root / "backup"
        payload = backup_root / "data"
        payload.mkdir(parents=True)
        snapshot = payload / "flexy.sqlite3"
        with sqlite3.connect(database) as source_db, sqlite3.connect(snapshot) as target_db:
            source_db.backup(target_db)

        import shutil
        shutil.copytree(media, payload / "media")
        shutil.copytree(renders, payload / "renders")

        with sqlite3.connect(snapshot) as db:
            result = db.execute("PRAGMA integrity_check").fetchone()[0]
            assert result == "ok", result
            assert db.execute("SELECT name FROM projects WHERE id=?", ("synthetic-project",)).fetchone()[0] == "Backup smoke test"

        archive = root / "backup.tar.gz"
        with tarfile.open(archive, "w:gz") as tar:
            tar.add(payload, arcname="data")

        archive_hash = digest(archive)
        checksum_file = root / "backup.tar.gz.sha256"
        checksum_file.write_text(f"{archive_hash}  {archive.name}\n", encoding="utf-8")
        assert verify_checksum(archive, checksum_file), "Archive checksum mismatch"

        # Prove the verifier rejects a tampered manifest instead of merely
        # accepting the checksum it just generated.
        tampered_checksum = root / "tampered.sha256"
        tampered_checksum.write_text(f"{'0' * 64}  {archive.name}\\n", encoding="utf-8")
        assert not verify_checksum(archive, tampered_checksum), "Tampered checksum was accepted"

        restored_root = root / "restored"
        restored_root.mkdir()
        with tarfile.open(archive, "r:gz") as tar:
            # Reject absolute paths and traversal before extraction.
            for member in tar.getmembers():
                member_path = Path(member.name)
                assert not member_path.is_absolute()
                assert ".." not in member_path.parts
                assert member.isfile() or member.isdir(), "Unexpected special archive member"
                assert not member.issym() and not member.islnk()
            tar.extractall(restored_root, filter="data")

        restored = restored_root / "data"
        restored_db = restored / "flexy.sqlite3"
        with sqlite3.connect(restored_db) as db:
            assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            row = db.execute("SELECT name FROM projects WHERE id=?", ("synthetic-project",)).fetchone()
            assert row == ("Backup smoke test",)

        assert (restored / "media" / media_file.name).read_bytes() == media_file.read_bytes()
        assert (restored / "renders" / render_file.name).read_bytes() == render_file.read_bytes()
        assert digest(restored_db) == digest(snapshot)

        print(json.dumps({
            "result": "PASS",
            "scope": "disposable synthetic fixtures only",
            "database_integrity": "ok",
            "project_record": "restored",
            "media_fixture": "restored",
            "render_fixture": "restored",
            "archive_sha256": archive_hash,
        }, sort_keys=True))


if __name__ == "__main__":
    main()
