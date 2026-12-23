from __future__ import annotations

from app import storage
from app.auth_core import create_user
from app.email_verification import TOKEN_TTL_SECONDS, consume_token, issue_token


def _isolated_db(tmp_path, monkeypatch):
    data_dir = tmp_path / "data"
    monkeypatch.setattr(storage, "DATA_DIR", data_dir)
    monkeypatch.setattr(storage, "DB_PATH", data_dir / "flexy.sqlite3")
    monkeypatch.setattr(storage, "MEDIA_DIR", data_dir / "media")
    monkeypatch.setattr(storage, "RENDER_DIR", data_dir / "renders")
    storage.init_db()
    with storage.connect() as db:
        user = create_user(db, "verify@example.test", "a-long-secure-password")
    return user


def test_verification_token_is_hashed_and_single_use(tmp_path, monkeypatch):
    user = _isolated_db(tmp_path, monkeypatch)
    token = issue_token(user.id, now=1_000)

    with storage.connect() as db:
        rows = db.execute(
            "SELECT token_hash, consumed_at FROM email_verification_tokens"
        ).fetchall()
        account = db.execute(
            "SELECT email_verified_at FROM users WHERE id=?", (user.id,)
        ).fetchone()

    assert len(rows) == 1
    assert rows[0]["token_hash"] != token
    assert account["email_verified_at"] is None
    assert consume_token(token, now=1_001) is True
    assert consume_token(token, now=1_002) is False

    with storage.connect() as db:
        account = db.execute(
            "SELECT email_verified_at FROM users WHERE id=?", (user.id,)
        ).fetchone()
    assert account["email_verified_at"] is not None


def test_expired_verification_token_is_rejected(tmp_path, monkeypatch):
    user = _isolated_db(tmp_path, monkeypatch)
    token = issue_token(user.id, now=1_000)

    assert consume_token(token, now=1_000 + TOKEN_TTL_SECONDS) is False

    with storage.connect() as db:
        account = db.execute(
            "SELECT email_verified_at FROM users WHERE id=?", (user.id,)
        ).fetchone()
    assert account["email_verified_at"] is None


def test_new_verification_token_invalidates_previous_token(tmp_path, monkeypatch):
    user = _isolated_db(tmp_path, monkeypatch)
    old_token = issue_token(user.id, now=1_000)
    new_token = issue_token(user.id, now=1_001)

    assert old_token != new_token
    assert consume_token(old_token, now=1_002) is False
    assert consume_token(new_token, now=1_002) is True


def test_unknown_or_malformed_verification_tokens_are_rejected(tmp_path, monkeypatch):
    _isolated_db(tmp_path, monkeypatch)

    assert consume_token("", now=1_000) is False
    assert consume_token("x" * 513, now=1_000) is False
    assert consume_token("not-a-real-token", now=1_000) is False
