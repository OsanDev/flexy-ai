from __future__ import annotations

import hashlib
import secrets
import sqlite3
import time
import uuid

from argon2 import PasswordHasher

TOKEN_TTL_SECONDS = {"verify_email": 60 * 60, "reset_password": 30 * 60}
_password_hasher = PasswordHasher()


def _digest(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def ensure_token_schema(db: sqlite3.Connection) -> None:
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS auth_action_tokens (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            purpose TEXT NOT NULL CHECK (purpose IN ('verify_email', 'reset_password')),
            token_hash TEXT NOT NULL UNIQUE,
            expires_at INTEGER NOT NULL,
            consumed_at INTEGER,
            created_at INTEGER NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        )
        """
    )
    db.execute(
        "CREATE INDEX IF NOT EXISTS idx_auth_action_tokens_user_purpose "
        "ON auth_action_tokens(user_id, purpose, expires_at)"
    )


def issue_action_token(
    db: sqlite3.Connection, user_id: str, purpose: str, *, now: int | None = None
) -> tuple[str, int]:
    if purpose not in TOKEN_TTL_SECONDS:
        raise ValueError("Unsupported account action.")
    issued_at = int(time.time()) if now is None else int(now)
    expires_at = issued_at + TOKEN_TTL_SECONDS[purpose]
    raw_token = secrets.token_urlsafe(32)
    ensure_token_schema(db)
    db.execute("BEGIN IMMEDIATE")
    try:
        db.execute(
            "UPDATE auth_action_tokens SET consumed_at=? "
            "WHERE user_id=? AND purpose=? AND consumed_at IS NULL",
            (issued_at, user_id, purpose),
        )
        db.execute(
            "INSERT INTO auth_action_tokens(id,user_id,purpose,token_hash,expires_at,created_at) "
            "VALUES(?,?,?,?,?,?)",
            (str(uuid.uuid4()), user_id, purpose, _digest(raw_token), expires_at, issued_at),
        )
        db.commit()
    except Exception:
        db.rollback()
        raise
    return raw_token, expires_at


def consume_email_verification(
    db: sqlite3.Connection, raw_token: str, *, now: int | None = None
) -> bool:
    if not raw_token or len(raw_token) > 256:
        return False
    consumed_at = int(time.time()) if now is None else int(now)
    ensure_token_schema(db)
    db.execute("BEGIN IMMEDIATE")
    try:
        row = db.execute(
            "SELECT id,user_id FROM auth_action_tokens "
            "WHERE token_hash=? AND purpose='verify_email' "
            "AND consumed_at IS NULL AND expires_at>?",
            (_digest(raw_token), consumed_at),
        ).fetchone()
        if row is None:
            db.rollback()
            return False
        updated = db.execute(
            "UPDATE auth_action_tokens SET consumed_at=? "
            "WHERE id=? AND consumed_at IS NULL AND expires_at>?",
            (consumed_at, row["id"], consumed_at),
        )
        if updated.rowcount != 1:
            db.rollback()
            return False
        db.execute(
            "UPDATE users SET email_verified_at=CURRENT_TIMESTAMP WHERE id=?",
            (row["user_id"],),
        )
        db.commit()
        return True
    except Exception:
        db.rollback()
        raise


def consume_password_reset(
    db: sqlite3.Connection, raw_token: str, new_password: str, *, now: int | None = None
) -> bool:
    if not raw_token or len(raw_token) > 256:
        return False
    if len(new_password) < 12 or len(new_password) > 1024:
        raise ValueError("Password must be between 12 and 1024 characters.")
    consumed_at = int(time.time()) if now is None else int(now)
    ensure_token_schema(db)
    db.execute("BEGIN IMMEDIATE")
    try:
        row = db.execute(
            "SELECT id,user_id FROM auth_action_tokens "
            "WHERE token_hash=? AND purpose='reset_password' "
            "AND consumed_at IS NULL AND expires_at>?",
            (_digest(raw_token), consumed_at),
        ).fetchone()
        if row is None:
            db.rollback()
            return False
        updated = db.execute(
            "UPDATE auth_action_tokens SET consumed_at=? "
            "WHERE id=? AND consumed_at IS NULL AND expires_at>?",
            (consumed_at, row["id"], consumed_at),
        )
        if updated.rowcount != 1:
            db.rollback()
            return False
        db.execute(
            "UPDATE users SET password_hash=? WHERE id=?",
            (_password_hasher.hash(new_password), row["user_id"]),
        )
        db.execute(
            "UPDATE sessions SET revoked_at=? WHERE user_id=? AND revoked_at IS NULL",
            (consumed_at, row["user_id"]),
        )
        db.execute(
            "UPDATE auth_action_tokens SET consumed_at=? "
            "WHERE user_id=? AND purpose='reset_password' AND consumed_at IS NULL",
            (consumed_at, row["user_id"]),
        )
        db.commit()
        return True
    except Exception:
        db.rollback()
        raise
