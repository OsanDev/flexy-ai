from __future__ import annotations

import hashlib
import logging
import os
import secrets
import smtplib
import ssl
import time
import uuid
from email.message import EmailMessage
from urllib.parse import urlsplit

from argon2 import PasswordHasher
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from . import storage
from .auth_api import (
    _check_rate_limit, _client_ip, _csrf_check, _rate_limit_key, _record_rate_limit_attempt,
    current_user,
)

router = APIRouter(prefix="/api/auth", tags=["authentication"])
_hasher = PasswordHasher()
_logger = logging.getLogger(__name__)
TOKEN_TTL = {"verify_email": 24 * 60 * 60, "reset_password": 30 * 60}
GENERIC_RESET_MESSAGE = "If an account matches that address, a recovery email will be sent."


class EmailAddress(BaseModel):
    email: str = Field(min_length=3, max_length=254)


class ActionToken(BaseModel):
    token: str = Field(min_length=32, max_length=256)


class ResetPassword(ActionToken):
    password: str = Field(min_length=12, max_length=1024)


def _token_digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _send_email(recipient: str, subject: str, body: str) -> None:
    """Deliver transactional mail through explicitly configured SMTP with TLS."""
    host = os.getenv("FLEXY_SMTP_HOST", "").strip()
    sender = os.getenv("FLEXY_EMAIL_FROM", "").strip()
    if not host or not sender:
        raise RuntimeError("Transactional email is not configured.")
    port = int(os.getenv("FLEXY_SMTP_PORT", "587"))
    username = os.getenv("FLEXY_SMTP_USERNAME", "")
    password = os.getenv("FLEXY_SMTP_PASSWORD", "")
    message = EmailMessage()
    message["From"] = sender
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)
    context = ssl.create_default_context()
    timeout = float(os.getenv("FLEXY_SMTP_TIMEOUT_SECONDS", "10"))
    use_starttls = os.getenv("FLEXY_SMTP_STARTTLS", "true").lower() == "true"
    use_implicit_tls = os.getenv("FLEXY_SMTP_IMPLICIT_TLS", "false").lower() == "true"
    if use_starttls == use_implicit_tls:
        raise RuntimeError("Configure exactly one SMTP TLS mode: STARTTLS or implicit TLS.")
    if use_implicit_tls:
        with smtplib.SMTP_SSL(host, port, context=context, timeout=timeout) as smtp:
            if username:
                smtp.login(username, password)
            smtp.send_message(message)
        return
    with smtplib.SMTP(host, port, timeout=timeout) as smtp:
        smtp.ehlo()
        smtp.starttls(context=context)
        smtp.ehlo()
        if username:
            smtp.login(username, password)
        smtp.send_message(message)


def _issue_action_token(db, user_id: str, purpose: str) -> str:
    now = int(time.time())
    token = secrets.token_urlsafe(48)
    db.execute(
        "UPDATE auth_action_tokens SET used_at=? WHERE user_id=? AND purpose=? AND used_at IS NULL",
        (now, user_id, purpose),
    )
    db.execute(
        """INSERT INTO auth_action_tokens
           (id,user_id,purpose,token_hash,created_at,expires_at)
           VALUES(?,?,?,?,?,?)""",
        (str(uuid.uuid4()), user_id, purpose, _token_digest(token), now, now + TOKEN_TTL[purpose]),
    )
    db.commit()
    return token


def _consume_action_token(db, token: str, purpose: str):
    now = int(time.time())
    row = db.execute(
        """SELECT id,user_id FROM auth_action_tokens
           WHERE token_hash=? AND purpose=? AND used_at IS NULL AND expires_at>?""",
        (_token_digest(token), purpose, now),
    ).fetchone()
    if row is None:
        return None
    updated = db.execute(
        """UPDATE auth_action_tokens SET used_at=?
           WHERE id=? AND used_at IS NULL AND expires_at>?""",
        (now, row["id"], now),
    )
    if updated.rowcount != 1:
        return None
    return row["user_id"]


def _public_frontend_url() -> str:
    value = os.getenv("FLEXY_PUBLIC_URL", "").strip().rstrip("/")
    try:
        parsed = urlsplit(value)
        # Accessing .port validates the configured port and rejects malformed values.
        parsed.port
    except ValueError as exc:
        raise RuntimeError("FLEXY_PUBLIC_URL must be a valid HTTPS origin.") from exc
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.path not in ("", "/")
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
    ):
        raise RuntimeError("FLEXY_PUBLIC_URL must be a valid HTTPS origin without credentials, query, or fragment.")
    return value


@router.post("/verification/request")
def request_email_verification(request: Request, user=Depends(current_user)):
    _csrf_check(request)
    db = storage.connect()
    try:
        now = int(time.time())
        user_key = _rate_limit_key("verification-user", user.id)
        ip_key = _rate_limit_key("verification-ip", _client_ip(request))
        _check_rate_limit(db, user_key, now, 60 * 60)
        _check_rate_limit(db, ip_key, now, 15 * 60)
        _record_rate_limit_attempt(db, user_key, now, 3, 60 * 60)
        _record_rate_limit_attempt(db, ip_key, now, 10, 15 * 60)
        row = db.execute("SELECT email_verified_at,email FROM users WHERE id=?", (user.id,)).fetchone()
        if row is None:
            raise HTTPException(401, "Authentication required.")
        if row["email_verified_at"]:
            return {"message": "This email address is already verified."}
        token = _issue_action_token(db, user.id, "verify_email")
        link = f"{_public_frontend_url()}/?verify_email={token}"
        _send_email(row["email"], "Verify your FLEXY AI email", f"Verify your email address using this link:\n\n{link}\n\nThis link expires in 24 hours. If you did not request it, you can ignore this message.")
    except (RuntimeError, OSError, smtplib.SMTPException) as exc:
        raise HTTPException(503, "Email delivery is temporarily unavailable.") from exc
    finally:
        db.close()
    return {"message": "Verification email sent if delivery is available."}


@router.post("/verification/confirm")
def confirm_email_verification(payload: ActionToken):
    db = storage.connect()
    try:
        user_id = _consume_action_token(db, payload.token, "verify_email")
        if user_id is None:
            raise HTTPException(400, "Verification link is invalid or expired.")
        db.execute("UPDATE users SET email_verified_at=CURRENT_TIMESTAMP WHERE id=?", (user_id,))
        db.commit()
    finally:
        db.close()
    return {"verified": True}


@router.post("/password-reset/request")
def request_password_reset(payload: EmailAddress, request: Request):
    _origin = request.headers.get("origin", "").rstrip("/")
    allowed = {v.strip().rstrip("/") for v in os.getenv(
        "FLEXY_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",") if v.strip()} | {"https://localhost"}
    if not _origin or _origin not in allowed:
        raise HTTPException(403, "Untrusted request origin.")
    db = storage.connect()
    try:
        now = int(time.time())
        ip_key = _rate_limit_key("password-reset-ip", _client_ip(request))
        email_key = _rate_limit_key("password-reset-email", payload.email.strip().casefold())
        _check_rate_limit(db, ip_key, now, 15 * 60)
        _check_rate_limit(db, email_key, now, 60 * 60)
        _record_rate_limit_attempt(db, ip_key, now, 10, 15 * 60)
        _record_rate_limit_attempt(db, email_key, now, 3, 60 * 60)
        row = db.execute("SELECT id,email FROM users WHERE email=? COLLATE NOCASE", (payload.email.strip(),)).fetchone()
        if row is not None:
            token = _issue_action_token(db, row["id"], "reset_password")
            try:
                link = f"{_public_frontend_url()}/?reset_password={token}"
                _send_email(row["email"], "Reset your FLEXY AI password", f"Use this link to choose a new password:\n\n{link}\n\nThis link expires in 30 minutes. If you did not request a reset, you can ignore this message.")
            except Exception as exc:
                # Keep account existence private even when configuration or delivery fails.
                _logger.warning("Password recovery email delivery failed: %s", type(exc).__name__)
    finally:
        db.close()
    return {"message": GENERIC_RESET_MESSAGE}


@router.post("/password-reset/confirm")
def confirm_password_reset(payload: ResetPassword):
    db = storage.connect()
    try:
        user_id = _consume_action_token(db, payload.token, "reset_password")
        if user_id is None:
            raise HTTPException(400, "Reset link is invalid or expired.")
        db.execute("UPDATE users SET password_hash=? WHERE id=?", (_hasher.hash(payload.password), user_id))
        db.execute("UPDATE sessions SET revoked_at=? WHERE user_id=? AND revoked_at IS NULL", (int(time.time()), user_id))
        db.execute(
            "UPDATE auth_action_tokens SET used_at=? WHERE user_id=? AND used_at IS NULL",
            (int(time.time()), user_id),
        )
        db.commit()
    finally:
        db.close()
    return {"password_reset": True, "sessions_revoked": True}
