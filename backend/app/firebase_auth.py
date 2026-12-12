"""Server-side Firebase ID-token verification.

Firebase Admin is intentionally initialized lazily so local development and
legacy email/password authentication continue to work without Firebase secrets.
Provider sign-in must fail closed when the project or Admin credentials are
not configured.
"""
from __future__ import annotations

import os
from functools import lru_cache
from typing import Any


class FirebaseAuthNotConfigured(RuntimeError):
    """Raised when trusted Firebase Admin verification is unavailable."""


class FirebaseTokenInvalid(ValueError):
    """Raised when Firebase rejects an ID token."""


@lru_cache(maxsize=1)
def _firebase_app():
    project_id = os.getenv("FIREBASE_PROJECT_ID", "").strip()
    if not project_id:
        raise FirebaseAuthNotConfigured("Firebase sign-in is not configured.")

    try:
        import firebase_admin
        from firebase_admin import credentials
    except ImportError as exc:
        raise FirebaseAuthNotConfigured(
            "Firebase sign-in is unavailable on this server."
        ) from exc

    try:
        app = firebase_admin.get_app()
    except ValueError:
        credential_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "").strip()
        try:
            credential = (
                credentials.Certificate(credential_path)
                if credential_path
                else credentials.ApplicationDefault()
            )
            app = firebase_admin.initialize_app(
                credential, {"projectId": project_id}
            )
        except Exception as exc:
            raise FirebaseAuthNotConfigured(
                "Firebase sign-in is not configured on this server."
            ) from exc

    if app.project_id != project_id:
        raise FirebaseAuthNotConfigured(
            "Firebase project configuration does not match."
        )
    return app


def verify_firebase_id_token(id_token: str) -> dict[str, Any]:
    """Verify signature, issuer, audience, expiry and revocation via Admin SDK."""
    if not isinstance(id_token, str) or not id_token.strip() or len(id_token) > 16_384:
        raise FirebaseTokenInvalid("Invalid Firebase sign-in token.")
    try:
        from firebase_admin import auth
        claims = auth.verify_id_token(
            id_token.strip(), app=_firebase_app(), check_revoked=True
        )
    except FirebaseAuthNotConfigured:
        raise
    except Exception as exc:
        raise FirebaseTokenInvalid("Firebase sign-in could not be verified.") from exc

    uid = claims.get("uid")
    provider = (claims.get("firebase") or {}).get("sign_in_provider")
    if not isinstance(uid, str) or not uid or provider not in {
        "google.com", "password"
    }:
        raise FirebaseTokenInvalid("This Firebase sign-in method is not supported.")
    return claims
