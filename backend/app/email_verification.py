"""Single-use, hashed email-verification token lifecycle.

The raw token is returned only to the caller that sends the email. Only its
SHA-256 digest is persisted. Consuming a token is serialized with BEGIN
IMMEDIATE so concurrent requests cannot verify it more than once.
"""
from __future__ import annotations

import hashlib
import secrets
import time

from . import storage

TOKEN_TTL_SECONDS = 24 * 60 * 60


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def ensure_schema() -> None:
    with storage.connect() as db:
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS email_verification_tokens (
                token_hash TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                created_at INTEGER NOT NULL,
                expires_at INTEGER NOT NULL,
                consumed_at INTEGER,
                FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
            )
            """
        )
        db.execute(
            "CREATE INDEX IF NOT EXISTS idx_email_verification_user "
            "ON email_verification_tokens(user_id, expires_at)"
        )


def issue_token(user_id: str, *, now: int | None = None) -> str:
    """Invalidate earlier outstanding tokens and issue a fresh opaque token."""
    issued_at = int(time.time()) if now is None else int(now)
    token = secrets.token_urlsafe(32)
    ensure_schema()
    with storage.connect() as db:
        user = db.execute(
            "SELECT id, is_active FROM users WHERE id=?", (user_id,)
        ).fetchone()
        if user is None or not user["is_active"]:
            raise ValueError("Cannot issue a verification token for this account.")
        db.execute(
            "UPDATE email_verification_tokens SET consumed_at=? "
            "WHERE user_id=? AND consumed_at IS NULL",
            (issued_at, user_id),
        )
        db.execute(
            "INSERT INTO email_verification_tokens(token_hash,user_id,created_at,expires_at) "
            "VALUES(?,?,?,?)",
            (_digest(token), user_id, issued_at, issued_at + TOKEN_TTL_SECONDS),
        )
    return token


def consume_token(token: str, *, now: int | None = None) -> bool:
    """Atomically consume a valid token and mark its account email verified."""
    if not token or len(token) > 512:
        return False
    consumed_at = int(time.time()) if now is None else int(now)
    ensure_schema()
    with storage.connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            """
            SELECT t.user_id, u.is_active
            FROM email_verification_tokens AS t
            JOIN users AS u ON u.id=t.user_id
            WHERE t.token_hash=? AND t.consumed_at IS NULL
              AND t.expires_at>? AND u.is_active=1
            """,
            (_digest(token), consumed_at),
        ).fetchone()
        if row is None:
            db.rollback()
            return False
        cursor = db.execute(
            "UPDATE email_verification_tokens SET consumed_at=? "
            "WHERE token_hash=? AND consumed_at IS NULL AND expires_at>?",
            (consumed_at, _digest(token), consumed_at),
        )
        if cursor.rowcount != 1:
            db.rollback()
            return False
        db.execute(
            "UPDATE users SET email_verified_at=CURRENT_TIMESTAMP WHERE id=? "
            "AND email_verified_at IS NULL",
            (row["user_id"],),
        )
        db.commit()
    return True
