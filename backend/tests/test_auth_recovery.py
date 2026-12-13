import re

import pytest

from fastapi.testclient import TestClient

from app import storage
from app.auth_recovery import _public_frontend_url, _send_email
from app.main import app


ORIGIN = {"origin": "http://localhost:5173"}
EMAIL = "recover@example.test"
PASSWORD = "a-long-secure-password"


def _client(tmp_path, monkeypatch):
    data_dir = tmp_path / "data"
    monkeypatch.setattr(storage, "DATA_DIR", data_dir)
    monkeypatch.setattr(storage, "DB_PATH", data_dir / "flexy.sqlite3")
    monkeypatch.setattr(storage, "MEDIA_DIR", data_dir / "media")
    monkeypatch.setattr(storage, "RENDER_DIR", data_dir / "renders")
    monkeypatch.setenv("FLEXY_COOKIE_SECURE", "false")
    monkeypatch.setenv("FLEXY_PUBLIC_URL", "https://flexy.example")
    storage.init_db()
    return TestClient(app)


def _register(client):
    return client.post(
        "/api/auth/register",
        json={"email": EMAIL, "password": PASSWORD},
        headers=ORIGIN,
    )


def _token_from_email(body, parameter):
    match = re.search(r"https://flexy\.example/\?" + parameter + r"=([^\s]+)", body)
    assert match, body
    return match.group(1)


def test_email_verification_uses_hashed_single_use_token(tmp_path, monkeypatch):
    sent = []
    monkeypatch.setattr("app.auth_recovery._send_email", lambda to, subject, body: sent.append((to, subject, body)))
    with _client(tmp_path, monkeypatch) as client:
        assert _register(client).status_code == 201
        initial_me = client.get("/api/auth/me")
        assert initial_me.status_code == 200
        assert initial_me.json()["email_verified"] is False
        response = client.post("/api/auth/verification/request", headers={
            **ORIGIN, "x-csrf-token": client.cookies["flexy_csrf"]
        })
        assert response.status_code == 200
        assert sent and sent[0][0] == EMAIL
        token = _token_from_email(sent[0][2], "verify_email")

        with storage.connect() as db:
            row = db.execute(
                "SELECT token_hash FROM auth_action_tokens WHERE purpose='verify_email'"
            ).fetchone()
            assert row is not None
            assert token not in row["token_hash"]

        verified = client.post("/api/auth/verification/confirm", json={"token": token})
        assert verified.status_code == 200
        assert verified.json() == {"verified": True}
        refreshed_me = client.get("/api/auth/me")
        assert refreshed_me.status_code == 200
        assert refreshed_me.json()["email_verified"] is True
        reused = client.post("/api/auth/verification/confirm", json={"token": token})
        assert reused.status_code == 400
        with storage.connect() as db:
            user = db.execute("SELECT email_verified_at FROM users WHERE email=?", (EMAIL,)).fetchone()
            assert user["email_verified_at"] is not None



def test_email_verification_request_requires_csrf(tmp_path, monkeypatch):
    sent = []
    monkeypatch.setattr("app.auth_recovery._send_email", lambda to, subject, body: sent.append(body))
    with _client(tmp_path, monkeypatch) as client:
        assert _register(client).status_code == 201
        response = client.post("/api/auth/verification/request", headers=ORIGIN)
        assert response.status_code == 403
        assert sent == []

def test_password_reset_is_generic_and_revokes_existing_sessions(tmp_path, monkeypatch):
    sent = []
    monkeypatch.setattr("app.auth_recovery._send_email", lambda to, subject, body: sent.append((to, subject, body)))
    with _client(tmp_path, monkeypatch) as client:
        assert _register(client).status_code == 201
        existing_session = client.cookies["flexy_session"]

        missing = client.post("/api/auth/password-reset/request",
                              json={"email": "nobody@example.test"}, headers={
                                  **ORIGIN, "x-csrf-token": client.cookies["flexy_csrf"]
                              })
        assert missing.status_code == 200
        assert missing.json()["message"] == "If an account matches that address, a recovery email will be sent."
        assert sent == []

        requested = client.post("/api/auth/password-reset/request",
                                json={"email": EMAIL}, headers={
                                    **ORIGIN, "x-csrf-token": client.cookies["flexy_csrf"]
                                })
        assert requested.status_code == 200
        assert requested.json() == missing.json()
        assert len(sent) == 1
        token = _token_from_email(sent[0][2], "reset_password")

        reset = client.post("/api/auth/password-reset/confirm", json={
            "token": token, "password": "a-different-secure-password"
        })
        assert reset.status_code == 200
        assert reset.json() == {"password_reset": True, "sessions_revoked": True}
        assert client.get("/api/auth/me").status_code == 401

        reused = client.post("/api/auth/password-reset/confirm", json={
            "token": token, "password": "another-different-password"
        })
        assert reused.status_code == 400

        login = client.post("/api/auth/login", json={
            "email": EMAIL, "password": "a-different-secure-password"
        }, headers=ORIGIN)
        assert login.status_code == 200
        assert client.cookies["flexy_session"] != existing_session


def test_password_reset_rejects_untrusted_origin(tmp_path, monkeypatch):
    with _client(tmp_path, monkeypatch) as client:
        response = client.post("/api/auth/password-reset/request",
                               json={"email": EMAIL},
                               headers={"origin": "https://attacker.example"})
        assert response.status_code == 403


def test_password_reset_rejects_expired_token(tmp_path, monkeypatch):
    sent = []
    monkeypatch.setattr("app.auth_recovery._send_email", lambda to, subject, body: sent.append(body))
    with _client(tmp_path, monkeypatch) as client:
        assert _register(client).status_code == 201
        assert client.post("/api/auth/password-reset/request",
                           json={"email": EMAIL}, headers={
                               **ORIGIN, "x-csrf-token": client.cookies["flexy_csrf"]
                           }).status_code == 200
        token = _token_from_email(sent[0], "reset_password")
        with storage.connect() as db:
            db.execute("UPDATE auth_action_tokens SET expires_at=0 WHERE purpose='reset_password'")
            db.commit()
        response = client.post("/api/auth/password-reset/confirm", json={
            "token": token, "password": "a-different-secure-password"
        })
        assert response.status_code == 400


@pytest.mark.parametrize("url", [
    "http://flexy.example",
    "https:///missing-host",
    "https://user:password@flexy.example",
    "https://flexy.example?next=https://attacker.example",
    "https://flexy.example/nested/path",
    "https://flexy.example#fragment",
    "https://flexy.example/subpath",
    "https://flexy.example:invalid",
])
def test_public_frontend_url_rejects_invalid_origins(monkeypatch, url):
    monkeypatch.setenv("FLEXY_PUBLIC_URL", url)
    with pytest.raises(RuntimeError):
        _public_frontend_url()


def test_public_frontend_url_accepts_https_origin(monkeypatch):
    monkeypatch.setenv("FLEXY_PUBLIC_URL", "https://flexy.example")
    assert _public_frontend_url() == "https://flexy.example"


@pytest.mark.parametrize(
    ("starttls", "implicit_tls"),
    [("true", "true"), ("false", "false")],
)
def test_smtp_rejects_ambiguous_or_unencrypted_transport(monkeypatch, starttls, implicit_tls):
    monkeypatch.setenv("FLEXY_SMTP_HOST", "smtp.example.test")
    monkeypatch.setenv("FLEXY_EMAIL_FROM", "noreply@example.test")
    monkeypatch.setenv("FLEXY_SMTP_STARTTLS", starttls)
    monkeypatch.setenv("FLEXY_SMTP_IMPLICIT_TLS", implicit_tls)
    with pytest.raises(RuntimeError, match="exactly one SMTP TLS mode"):
        _send_email("recipient@example.test", "Test", "Body")
