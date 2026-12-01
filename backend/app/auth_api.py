from __future__ import annotations
import hashlib, hmac, ipaddress, os, secrets
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from . import storage
from .auth_core import (AuthError, InvalidCredentials, authenticate, create_session,
                        create_user, resolve_session, revoke_session)

router = APIRouter(prefix="/api/auth", tags=["authentication"])
COOKIE = "flexy_session"
CSRF = "flexy_csrf"


class Credentials(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=12, max_length=1024)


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


def _trusted_client_ip(request: Request) -> str:
    """Use the relayed Railway-edge IP only when the frontend proxy secret matches.

    Railway replaces X-Real-IP at public ingress. The frontend relays that value
    in a separate header over HTTPS and authenticates the relay with a shared
    secret. Never trust the custom IP header on its own.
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


def _consume_limit(request: Request, scope: str, identity: str, limit: int, window: int):
    # Store only a digest so raw email addresses and client addresses are not
    # retained in the rate-limit table.
    digest = hashlib.sha256(f"{scope}:{identity}".encode("utf-8")).hexdigest()
    retry_after = storage.consume_auth_rate_limit(f"{scope}:{digest}", limit, window)
    if retry_after:
        raise HTTPException(429, "Too many authentication attempts. Please try again later.",
                            headers={"Retry-After": str(retry_after)})


def _rate_limit(request: Request, payload: Credentials, action: str):
    client_ip = _trusted_client_ip(request)
    email = payload.email.strip().lower()
    if action == "login":
        _consume_limit(request, "login-ip", client_ip, 20, 15 * 60)
        _consume_limit(request, "login-email", email, 8, 15 * 60)
    else:
        _consume_limit(request, "register-ip", client_ip, 8, 60 * 60)
        _consume_limit(request, "register-email", email, 3, 60 * 60)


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
    _rate_limit(request, payload, "register")
    db = storage.connect()
    try:
        user = create_user(db, payload.email, payload.password)
        token, _ = create_session(db, user.id)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except AuthError as exc:
        raise HTTPException(409, "An account with that email already exists.") from exc
    finally:
        db.close()
    _issue(response, token)
    return {"id": user.id, "email": user.email}


@router.post("/login")
def login(payload: Credentials, request: Request, response: Response):
    _origin_check(request)
    _rate_limit(request, payload, "login")
    db = storage.connect()
    try:
        user = authenticate(db, payload.email, payload.password)
        token, _ = create_session(db, user.id)
    except InvalidCredentials as exc:
        raise HTTPException(401, "Invalid email or password.") from exc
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
