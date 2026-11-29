from __future__ import annotations
import hashlib, hmac, os, secrets, smtplib, time, logging
from email.message import EmailMessage
from argon2 import PasswordHasher
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from . import storage
from .auth_core import (AuthError, InvalidCredentials, authenticate, create_session,
                        create_user, resolve_session, revoke_session)

router = APIRouter(prefix="/api/auth", tags=["authentication"])
COOKIE = "flexy_session"
CSRF = "flexy_csrf"
LOGIN_WINDOW_SECONDS = 15 * 60
LOGIN_MAX_FAILURES = 5
AUTH_ACTION_WINDOW_SECONDS = 60 * 60
AUTH_ACTION_MAX_REQUESTS = 5
RESET_TOKEN_TTL_SECONDS = 30 * 60
VERIFY_TOKEN_TTL_SECONDS = 24 * 60 * 60
_password_hasher = PasswordHasher()
_logger = logging.getLogger(__name__)


class Credentials(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=12, max_length=1024)
    referral_code: str | None = Field(default=None, min_length=8, max_length=16)


class PasswordResetRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)


class PasswordResetConfirm(BaseModel):
    token: str = Field(min_length=32, max_length=256)
    new_password: str = Field(min_length=12, max_length=1024)


class EmailVerificationRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)


class EmailVerificationConfirm(BaseModel):
    token: str = Field(min_length=32, max_length=256)


def _origins():
    raw = os.getenv("FLEXY_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    return {v.strip().rstrip("/") for v in raw.split(",") if v.strip()}


def _origin_check(request: Request):
    origin = request.headers.get("origin", "").rstrip("/")
    if not origin or origin not in _origins():
        raise HTTPException(403, "Untrusted request origin.")


def _csrf_check(request: Request):
    _origin_check(request)
    a = request.cookies.get(CSRF, "")
    b = request.headers.get("x-csrf-token", "")
    if not a or not b or not hmac.compare_digest(a, b):
        raise HTTPException(403, "CSRF validation failed.")


def _login_key(request: Request, email: str) -> str:
    # Store only a digest, never raw email addresses or client IPs, in limiter state.
    client_ip = request.client.host if request.client else "unknown"
    value = f"{email.strip().casefold()}\\0{client_ip}"
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _reserve_login_attempt(db, key_hash: str, now: int) -> bool:
    """Atomically reserve an attempt so parallel requests cannot bypass the limit."""
    db.execute("""
        CREATE TABLE IF NOT EXISTS auth_login_limits (
            key_hash TEXT PRIMARY KEY,
            failures INTEGER NOT NULL,
            window_started INTEGER NOT NULL
        )
    """)
    db.execute("BEGIN IMMEDIATE")
    db.execute(
        "DELETE FROM auth_login_limits WHERE window_started < ?",
        (now - 2 * LOGIN_WINDOW_SECONDS,),
    )
    row = db.execute("""
        INSERT INTO auth_login_limits(key_hash, failures, window_started)
        VALUES(?, 1, ?)
        ON CONFLICT(key_hash) DO UPDATE SET
            failures = CASE
                WHEN excluded.window_started - auth_login_limits.window_started >= ?
                THEN 1 ELSE auth_login_limits.failures + 1
            END,
            window_started = CASE
                WHEN excluded.window_started - auth_login_limits.window_started >= ?
                THEN excluded.window_started ELSE auth_login_limits.window_started
            END
        RETURNING failures
    """, (key_hash, now, LOGIN_WINDOW_SECONDS, LOGIN_WINDOW_SECONDS)).fetchone()
    db.commit()
    return int(row["failures"]) <= LOGIN_MAX_FAILURES


def _reserve_auth_action(db, action: str, request: Request, email: str | None = None) -> bool:
    """Apply atomic per-IP and per-address limits to email and account-creation actions."""
    client_ip = request.client.host if request.client else "unknown"
    scopes = [f"{action}:ip:{client_ip}"]
    if email:
        scopes.append(f"{action}:identity:{email.strip().casefold()}:{client_ip}")
    now = int(time.time())
    db.execute("""
        CREATE TABLE IF NOT EXISTS auth_action_limits (
            key_hash TEXT PRIMARY KEY,
            requests INTEGER NOT NULL,
            window_started INTEGER NOT NULL
        )
    """)
    db.execute("BEGIN IMMEDIATE")
    db.execute(
        "DELETE FROM auth_action_limits WHERE window_started < ?",
        (now - 2 * AUTH_ACTION_WINDOW_SECONDS,),
    )
    allowed = True
    for scope in scopes:
        key_hash = hashlib.sha256(scope.encode("utf-8")).hexdigest()
        row = db.execute("""
            INSERT INTO auth_action_limits(key_hash, requests, window_started)
            VALUES(?, 1, ?)
            ON CONFLICT(key_hash) DO UPDATE SET
                requests = CASE
                    WHEN excluded.window_started - auth_action_limits.window_started >= ?
                    THEN 1 ELSE auth_action_limits.requests + 1
                END,
                window_started = CASE
                    WHEN excluded.window_started - auth_action_limits.window_started >= ?
                    THEN excluded.window_started ELSE auth_action_limits.window_started
                END
            RETURNING requests
        """, (key_hash, now, AUTH_ACTION_WINDOW_SECONDS, AUTH_ACTION_WINDOW_SECONDS)).fetchone()
        allowed = allowed and int(row["requests"]) <= AUTH_ACTION_MAX_REQUESTS
    db.commit()
    return allowed


def _require_auth_action_capacity(db, action: str, request: Request, email: str | None = None) -> None:
    if not _reserve_auth_action(db, action, request, email):
        raise HTTPException(429, "Too many requests. Please try again later.")


def _send_password_reset_email(email: str, token: str) -> None:
    """Send reset link using explicitly configured SMTP; never log the secret token."""
    host = os.getenv("FLEXY_SMTP_HOST")
    sender = os.getenv("FLEXY_SMTP_FROM")
    if not host or not sender:
        raise RuntimeError("Password reset email delivery is not configured.")
    port = int(os.getenv("FLEXY_SMTP_PORT", "587"))
    username = os.getenv("FLEXY_SMTP_USER", "")
    password = os.getenv("FLEXY_SMTP_PASSWORD", "")
    app_url = os.getenv("FLEXY_PUBLIC_APP_URL", "").rstrip("/")
    if not app_url.startswith("https://"):
        raise RuntimeError("FLEXY_PUBLIC_APP_URL must be an HTTPS URL.")
    message = EmailMessage()
    message["Subject"] = "Reset your FLEXY AI password"
    message["From"] = sender
    message["To"] = email
    message.set_content(
        "We received a request to reset your FLEXY AI password.\n\n"
        f"Use this one-time link within 30 minutes: {app_url}/reset-password?token={token}\n\n"
        "If you did not request this, you can ignore this email."
    )
    with smtplib.SMTP(host, port, timeout=10) as server:
        server.starttls()
        if username:
            server.login(username, password)
        server.send_message(message)



def _send_verification_email(email: str, token: str) -> None:
    """Send a time-limited email verification link without logging its token."""
    host = os.getenv("FLEXY_SMTP_HOST")
    sender = os.getenv("FLEXY_SMTP_FROM")
    app_url = os.getenv("FLEXY_PUBLIC_APP_URL", "").rstrip("/")
    if not host or not sender:
        raise RuntimeError("Email verification delivery is not configured.")
    if not app_url.startswith("https://"):
        raise RuntimeError("FLEXY_PUBLIC_APP_URL must be an HTTPS URL.")
    port = int(os.getenv("FLEXY_SMTP_PORT", "587"))
    username = os.getenv("FLEXY_SMTP_USER", "")
    password = os.getenv("FLEXY_SMTP_PASSWORD", "")
    message = EmailMessage()
    message["Subject"] = "Verify your FLEXY AI email address"
    message["From"] = sender
    message["To"] = email
    message.set_content(
        "Confirm your FLEXY AI email address using this one-time link within 24 hours:\n\n"
        f"{app_url}/verify-email?token={token}\n\n"
        "If you did not create this account, you can ignore this email."
    )
    with smtplib.SMTP(host, port, timeout=10) as server:
        server.starttls()
        if username:
            server.login(username, password)
        server.send_message(message)


def _create_verification_token(db, user_id: str) -> str:
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    db.execute("UPDATE email_verification_tokens SET used_at=? WHERE user_id=? AND used_at IS NULL", (now, user_id))
    db.execute("INSERT INTO email_verification_tokens(token_hash,user_id,expires_at) VALUES(?,?,?)", (hashlib.sha256(token.encode('utf-8')).hexdigest(), user_id, now + VERIFY_TOKEN_TTL_SECONDS))
    db.commit()
    return token


def current_user(request: Request):
    db = storage.connect()
    try:
        user = resolve_session(db, request.cookies.get(COOKIE))
    finally:
        db.close()
    if user is None:
        raise HTTPException(401, "Authentication required.")
    return user


def _issue(response: Response, token: str):
    secure = os.getenv("FLEXY_COOKIE_SECURE", "true").lower() == "true"
    csrf = secrets.token_urlsafe(32)
    response.set_cookie(COOKIE, token, max_age=7*86400, httponly=True,
                        secure=secure, samesite="lax", path="/")
    response.set_cookie(CSRF, csrf, max_age=7*86400, httponly=False,
                        secure=secure, samesite="lax", path="/")


@router.post("/register", status_code=201)
def register(payload: Credentials, request: Request, response: Response):
    _origin_check(request)
    db = storage.connect()
    try:
        _require_auth_action_capacity(db, "register", request)
        user = create_user(db, payload.email, payload.password)
        from .referrals import attach_referral
        attach_referral(db, user.id, payload.referral_code)
        verification_token = _create_verification_token(db, user.id)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except AuthError as exc:
        raise HTTPException(409, "An account with that email already exists.") from exc
    finally:
        db.close()
    try:
        _send_verification_email(user.email, verification_token)
    except Exception:
        _logger.exception("New-account verification email could not be delivered")
    return {"id": user.id, "email": user.email, "verification_required": True,
            "message": "Account created. Check your email for a verification link, or request a new one."}


@router.post("/login")
def login(payload: Credentials, request: Request, response: Response):
    _origin_check(request)
    db = storage.connect()
    key_hash = _login_key(request, payload.email)
    try:
        if not _reserve_login_attempt(db, key_hash, int(time.time())):
            raise HTTPException(429, "Too many login attempts. Please try again in 15 minutes.")
        try:
            user = authenticate(db, payload.email, payload.password)
        except InvalidCredentials as exc:
            raise HTTPException(401, "Invalid email or password.") from exc
        verified = db.execute("SELECT email_verified_at FROM users WHERE id=?", (user.id,)).fetchone()
        if not verified or not verified["email_verified_at"]:
            raise HTTPException(403, "Please verify your email address before signing in.")
        db.execute("DELETE FROM auth_login_limits WHERE key_hash=?", (key_hash,))
        db.commit()
        token, _ = create_session(db, user.id)
    finally:
        db.close()
    _issue(response, token)
    return {"id": user.id, "email": user.email}


@router.post("/password-reset/request")
def request_password_reset(payload: PasswordResetRequest, request: Request):
    _origin_check(request)
    email = payload.email.strip().casefold()
    db = storage.connect()
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    try:
        _require_auth_action_capacity(db, "password-reset", request, email)
        user = db.execute(
            "SELECT id,email FROM users WHERE email=? AND is_active=1", (email,)
        ).fetchone()
        if user:
            now = int(time.time())
            db.execute(
                "UPDATE password_reset_tokens SET used_at=? WHERE user_id=? AND used_at IS NULL",
                (now, user["id"]),
            )
            db.execute(
                "INSERT INTO password_reset_tokens(token_hash,user_id,expires_at) VALUES(?,?,?)",
                (token_hash, user["id"], now + RESET_TOKEN_TTL_SECONDS),
            )
            db.commit()
            recipient = user["email"]
        else:
            recipient = None
    finally:
        db.close()
    if recipient:
        try:
            _send_password_reset_email(recipient, token)
        except Exception:
            _logger.exception("Password reset email could not be delivered")
    # Same response for known and unknown addresses prevents account enumeration.
    return {"message": "If an account exists for that email, password reset instructions will be sent."}


@router.post("/password-reset/confirm")
def confirm_password_reset(payload: PasswordResetConfirm, request: Request):
    _origin_check(request)
    if len(payload.new_password) > 1024:
        raise HTTPException(422, "Password is too long.")
    token_hash = hashlib.sha256(payload.token.encode("utf-8")).hexdigest()
    now = int(time.time())
    db = storage.connect()
    try:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("""
            SELECT user_id FROM password_reset_tokens
            WHERE token_hash=? AND used_at IS NULL AND expires_at>?
        """, (token_hash, now)).fetchone()
        if row is None:
            db.rollback()
            raise HTTPException(400, "This password reset link is invalid or has expired.")
        db.execute(
            "UPDATE users SET password_hash=? WHERE id=? AND is_active=1",
            (_password_hasher.hash(payload.new_password), row["user_id"]),
        )
        db.execute(
            "UPDATE password_reset_tokens SET used_at=? WHERE token_hash=? AND used_at IS NULL",
            (now, token_hash),
        )
        db.execute(
            "UPDATE password_reset_tokens SET used_at=? WHERE user_id=? AND used_at IS NULL",
            (now, row["user_id"]),
        )
        # A password change invalidates every existing session on every device.
        db.execute(
            "UPDATE sessions SET revoked_at=? WHERE user_id=? AND revoked_at IS NULL",
            (now, row["user_id"]),
        )
        db.commit()
    finally:
        db.close()
    return {"password_reset": True, "message": "Password updated. Please sign in again."}



@router.post("/email-verification/request")
def request_email_verification(payload: EmailVerificationRequest, request: Request):
    _origin_check(request)
    email = payload.email.strip().casefold()
    db = storage.connect()
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    recipient = None
    try:
        _require_auth_action_capacity(db, "email-verification", request, email)
        user = db.execute(
            "SELECT id,email,email_verified_at FROM users WHERE email=? AND is_active=1", (email,)
        ).fetchone()
        if user and not user["email_verified_at"]:
            now = int(time.time())
            db.execute(
                "UPDATE email_verification_tokens SET used_at=? WHERE user_id=? AND used_at IS NULL",
                (now, user["id"]),
            )
            db.execute(
                "INSERT INTO email_verification_tokens(token_hash,user_id,expires_at) VALUES(?,?,?)",
                (token_hash, user["id"], now + VERIFY_TOKEN_TTL_SECONDS),
            )
            db.commit()
            recipient = user["email"]
    finally:
        db.close()
    if recipient:
        try:
            _send_verification_email(recipient, token)
        except Exception:
            _logger.exception("Email verification message could not be delivered")
    return {"message": "If the account needs verification, instructions will be sent to its email address."}


@router.post("/email-verification/confirm")
def confirm_email_verification(payload: EmailVerificationConfirm, request: Request):
    _origin_check(request)
    token_hash = hashlib.sha256(payload.token.encode("utf-8")).hexdigest()
    now = int(time.time())
    db = storage.connect()
    try:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("""
            SELECT user_id FROM email_verification_tokens
            WHERE token_hash=? AND used_at IS NULL AND expires_at>?
        """, (token_hash, now)).fetchone()
        if row is None:
            db.rollback()
            raise HTTPException(400, "This verification link is invalid or has expired.")
        db.execute(
            "UPDATE users SET email_verified_at=CURRENT_TIMESTAMP WHERE id=? AND is_active=1",
            (row["user_id"],),
        )
        db.execute(
            "UPDATE email_verification_tokens SET used_at=? WHERE user_id=? AND used_at IS NULL",
            (now, row["user_id"]),
        )
        db.commit()
        from .referrals import qualify_referral
        qualify_referral(db, row["user_id"])
    finally:
        db.close()
    return {"email_verified": True, "message": "Email address verified."}


@router.get("/me")
def me(user=Depends(current_user)):
    return {"id": user.id, "email": user.email}


@router.post("/logout")
def logout(request: Request, response: Response):
    _csrf_check(request)
    token = request.cookies.get(COOKIE, "")
    db = storage.connect()
    try:
        if token:
            revoke_session(db, token)
    finally:
        db.close()
    response.delete_cookie(COOKIE, path="/")
    response.delete_cookie(CSRF, path="/")
    return {"logged_out": True}
