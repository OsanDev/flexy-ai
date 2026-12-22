from __future__ import annotations
import hashlib, hmac, ipaddress, os, secrets, time
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from . import storage
from .auth_core import (AuthError, InvalidCredentials, authenticate, create_session,
                        create_user, resolve_session, revoke_session)
from .email_delivery import EmailDeliveryError, send_verification_email
from .email_verification import consume_token, issue_token

router = APIRouter(prefix="/api/auth", tags=["authentication"])
COOKIE = "flexy_session"
CSRF = "flexy_csrf"

LOGIN_WINDOW_SECONDS = 15 * 60
LOGIN_MAX_ATTEMPTS_PER_IDENTITY = 5
LOGIN_MAX_ATTEMPTS_PER_IP = 20
REGISTER_WINDOW_SECONDS = 60 * 60
REGISTER_MAX_ATTEMPTS_PER_IP = 10
VERIFY_RESEND_WINDOW_SECONDS = 60 * 60
VERIFY_RESEND_MAX_ATTEMPTS = 3


def _trusted_client_ip(request: Request) -> str:
    """Accept a client IP relayed by our frontend proxy only with its shared secret.

    The public edge supplies X-Real-IP to the frontend proxy. The proxy forwards
    that value in X-Flexy-Client-IP over HTTPS and attaches the shared secret.
    Never trust the custom IP header by itself. If relay authentication or IP
    validation fails, fall back to the ASGI peer address.
    """
    secret = os.getenv("FLEXY_TRUSTED_PROXY_SECRET", "").strip()
    supplied_secret = request.headers.get("x-flexy-proxy-secret", "")
    candidate_ip = request.headers.get("x-flexy-client-ip", "").strip()
    if secret and supplied_secret and candidate_ip:
        if hmac.compare_digest(supplied_secret, secret):
            try:
                return str(ipaddress.ip_address(candidate_ip))
            except ValueError:
                pass
    return request.client.host if request.client else "unknown"


def _client_ip(request: Request) -> str:
    return _trusted_client_ip(request)


def _rate_limit_key(scope: str, value: str) -> str:
    # Store only a digest, not raw email addresses or IP addresses.
    return hashlib.sha256(f"{scope}\\0{value}".encode("utf-8")).hexdigest()


def _check_rate_limit(db, key: str, now: int, window_seconds: int) -> None:
    db.execute("DELETE FROM auth_rate_limits WHERE window_started_at < ?", (now - 24 * 60 * 60,))
    row = db.execute(
        "SELECT attempts, window_started_at, blocked_until FROM auth_rate_limits WHERE scope_key=?",
        (key,),
    ).fetchone()
    if row is None:
        db.commit()
        return
    if now - int(row["window_started_at"]) >= window_seconds:
        db.execute("DELETE FROM auth_rate_limits WHERE scope_key=?", (key,))
        db.commit()
        return
    retry_after = int(row["blocked_until"]) - now
    db.commit()
    if retry_after > 0:
        raise HTTPException(
            429,
            "Too many attempts. Please wait before trying again.",
            headers={"Retry-After": str(retry_after)},
        )


def _record_rate_limit_attempt(db, key: str, now: int, max_attempts: int, window_seconds: int) -> None:
    row = db.execute(
        "SELECT attempts, window_started_at FROM auth_rate_limits WHERE scope_key=?",
        (key,),
    ).fetchone()
    if row is None or now - int(row["window_started_at"]) >= window_seconds:
        attempts = 1
        window_started_at = now
    else:
        attempts = int(row["attempts"]) + 1
        window_started_at = int(row["window_started_at"])
    blocked_until = now + window_seconds if attempts >= max_attempts else 0
    db.execute(
        """
        INSERT INTO auth_rate_limits(scope_key, attempts, window_started_at, blocked_until)
        VALUES(?,?,?,?)
        ON CONFLICT(scope_key) DO UPDATE SET
            attempts=excluded.attempts,
            window_started_at=excluded.window_started_at,
            blocked_until=excluded.blocked_until
        """,
        (key, attempts, window_started_at, blocked_until),
    )
    db.commit()


def _clear_rate_limit(db, key: str) -> None:
    db.execute("DELETE FROM auth_rate_limits WHERE scope_key=?", (key,))
    db.commit()

class Credentials(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=12, max_length=1024)

def _origins():
    raw = os.getenv("FLEXY_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    return {v.strip().rstrip("/") for v in raw.split(",") if v.strip()} | {"https://localhost"}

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

def current_user(request: Request):
    db = storage.connect()
    try:
        user = resolve_session(db, request.cookies.get(COOKIE))
    finally:
        db.close()
    if user is None:
        raise HTTPException(401, "Authentication required.")
    return user

def _cookie_policy() -> tuple[bool, str]:
    secure = os.getenv("FLEXY_COOKIE_SECURE", "true").lower() == "true"
    configured_same_site = os.getenv("FLEXY_COOKIE_SAMESITE", "").strip().lower()
    # Secure deployments use cross-site cookies by default because the web app,
    # Android WebView, and API are served from different origins. Local HTTP
    # development remains Lax unless explicitly configured otherwise.
    same_site = configured_same_site or ("none" if secure else "lax")
    if same_site not in {"lax", "strict", "none"}:
        raise RuntimeError("FLEXY_COOKIE_SAMESITE must be lax, strict, or none.")
    if same_site == "none" and not secure:
        raise RuntimeError("FLEXY_COOKIE_SAMESITE=none requires FLEXY_COOKIE_SECURE=true.")
    return secure, same_site


def _issue(response: Response, token: str):
    secure, same_site = _cookie_policy()
    csrf = secrets.token_urlsafe(32)
    response.set_cookie(COOKIE, token, max_age=7*86400, httponly=True,
                        secure=secure, samesite=same_site, path="/")
    response.set_cookie(CSRF, csrf, max_age=7*86400, httponly=False,
                        secure=secure, samesite=same_site, path="/")

@router.get("/csrf")
def csrf_token(request: Request, response: Response):
    """Return a CSRF token to the credentialed, exact-origin frontend.

    The CSRF cookie belongs to the API host and cannot be read with
    document.cookie by a frontend hosted on another domain. This endpoint
    provides the matching token over the already origin-checked CORS channel.
    """
    _origin_check(request)
    token = request.cookies.get(CSRF, "")
    if not token:
        secure, same_site = _cookie_policy()
        token = secrets.token_urlsafe(32)
        response.set_cookie(CSRF, token, max_age=7*86400, httponly=False,
                            secure=secure, samesite=same_site, path="/")
    return {"csrf_token": token}

@router.post("/register", status_code=202)
def register(payload: Credentials, request: Request):
    _origin_check(request)
    db = storage.connect()
    try:
        now = int(time.time())
        registration_key = _rate_limit_key("register-ip", _client_ip(request))
        _check_rate_limit(db, registration_key, now, REGISTER_WINDOW_SECONDS)
        _record_rate_limit_attempt(
            db, registration_key, now, REGISTER_MAX_ATTEMPTS_PER_IP, REGISTER_WINDOW_SECONDS
        )
        user = create_user(db, payload.email, payload.password)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except AuthError as exc:
        raise HTTPException(409, "An account with that email already exists.") from exc
    finally:
        db.close()

    try:
        verification_token = issue_token(user.id)
        send_verification_email(user.email, verification_token)
    except (EmailDeliveryError, ValueError) as exc:
        # The account remains unverified. The resend endpoint can recover after
        # the provider configuration or transient outage is corrected.
        raise HTTPException(
            503,
            "Your account was created but the verification email could not be sent. Try resending the verification email.",
        ) from None
    return {
        "verification_required": True,
        "message": "Check your email for a verification link before signing in.",
    }


class VerificationRequest(BaseModel):
    token: str = Field(min_length=1, max_length=512)


class ResendVerificationRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)


@router.post("/verify")
def verify_email(payload: VerificationRequest, request: Request):
    _origin_check(request)
    if not consume_token(payload.token):
        raise HTTPException(400, "This verification link is invalid, expired, or already used.")
    return {"verified": True, "message": "Email verified. You can now sign in."}


@router.post("/resend-verification", status_code=202)
def resend_verification(payload: ResendVerificationRequest, request: Request):
    _origin_check(request)
    email = payload.email.strip().casefold()
    client_ip = _client_ip(request)
    key = _rate_limit_key("verify-resend", f"{client_ip}\\0{email}")
    db = storage.connect()
    try:
        now = int(time.time())
        _check_rate_limit(db, key, now, VERIFY_RESEND_WINDOW_SECONDS)
        _record_rate_limit_attempt(db, key, now, VERIFY_RESEND_MAX_ATTEMPTS, VERIFY_RESEND_WINDOW_SECONDS)
        row = db.execute(
            "SELECT id,email,email_verified_at,is_active FROM users WHERE email=?",
            (email,),
        ).fetchone()
    finally:
        db.close()

    # Keep the response identical for unknown, inactive, and already-verified
    # accounts so this endpoint cannot be used to enumerate registered emails.
    if row is not None and row["is_active"] and not row["email_verified_at"]:
        try:
            token = issue_token(row["id"])
            send_verification_email(row["email"], token)
        except (EmailDeliveryError, ValueError):
            # Do not reveal account existence or provider diagnostics.
            pass
    return {
        "accepted": True,
        "message": "If an unverified account exists for that address, a new verification email will be sent.",
    }


@router.post("/login")
def login(payload: Credentials, request: Request, response: Response):
    _origin_check(request)
    client_ip = _client_ip(request)
    identity_key = _rate_limit_key(
        "login-identity", f"{client_ip}\\0{payload.email.strip().casefold()}"
    )
    ip_key = _rate_limit_key("login-ip", client_ip)
    db = storage.connect()
    try:
        now = int(time.time())
        _check_rate_limit(db, identity_key, now, LOGIN_WINDOW_SECONDS)
        _check_rate_limit(db, ip_key, now, LOGIN_WINDOW_SECONDS)
        try:
            user = authenticate(db, payload.email, payload.password)
        except InvalidCredentials as exc:
            _record_rate_limit_attempt(
                db, identity_key, now, LOGIN_MAX_ATTEMPTS_PER_IDENTITY, LOGIN_WINDOW_SECONDS
            )
            _record_rate_limit_attempt(
                db, ip_key, now, LOGIN_MAX_ATTEMPTS_PER_IP, LOGIN_WINDOW_SECONDS
            )
            raise HTTPException(401, "Invalid email or password.") from exc
        verified = db.execute("SELECT email_verified_at FROM users WHERE id=?", (user.id,)).fetchone()
        if verified is None or not verified["email_verified_at"]:
            raise HTTPException(403, "Verify your email address before signing in.")
        _clear_rate_limit(db, identity_key)
        token, _ = create_session(db, user.id)
    finally:
        db.close()
    _issue(response, token)
    return {"id": user.id, "email": user.email}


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
