from fastapi.testclient import TestClient

from app import storage, auth_api
from app.auth_tokens import consume_email_verification
from app.main import app


def _client(tmp_path, monkeypatch):
    data_dir = tmp_path / "data"
    monkeypatch.setattr(storage, "DATA_DIR", data_dir)
    monkeypatch.setattr(storage, "DB_PATH", data_dir / "flexy.sqlite3")
    monkeypatch.setattr(storage, "MEDIA_DIR", data_dir / "media")
    monkeypatch.setattr(storage, "RENDER_DIR", data_dir / "renders")
    storage.init_db()
    monkeypatch.setenv("FLEXY_COOKIE_SECURE", "false")
    monkeypatch.setenv("FLEXY_ENV", "test")
    monkeypatch.setenv("FLEXY_TEST_AUTO_VERIFY_EMAIL", "false")
    monkeypatch.setenv("FLEXY_PUBLIC_APP_URL", "https://app.example.test")
    def auto_verify(email, token, purpose):
        if purpose == "verify_email":
            with storage.connect() as db:
                assert consume_email_verification(db, token)
    monkeypatch.setattr(auth_api, "_send_account_action", auto_verify)
    return TestClient(app, base_url="http://testserver")


def _origin():
    return {"origin": "http://localhost:5173"}


def test_register_does_not_issue_session_cookie(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    response = client.post(
        "/api/auth/register",
        json={"email": "Editor@Example.com", "password": "a-long-secure-password"},
        headers=_origin(),
    )
    assert response.status_code == 202
    assert response.json()["email"] == "editor@example.com"
    assert response.json()["verification_required"] is True
    assert client.cookies.get("flexy_session") is None
    assert client.get("/api/auth/me").status_code == 401


def test_login_rejects_wrong_password_and_accepts_correct_password(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    credentials = {"email": "editor@example.com", "password": "a-long-secure-password"}
    created = client.post("/api/auth/register", json=credentials, headers=_origin())
    assert created.status_code == 202

    rejected = client.post(
        "/api/auth/login",
        json={"email": credentials["email"], "password": "incorrect-password"},
        headers=_origin(),
    )
    assert rejected.status_code == 401

    accepted = client.post("/api/auth/login", json=credentials, headers=_origin())
    assert accepted.status_code == 200
    assert accepted.json()["email"] == credentials["email"]
    assert client.get("/api/auth/me").status_code == 200


def test_register_rejects_duplicate_email_and_untrusted_origin(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    credentials = {"email": "editor@example.com", "password": "a-long-secure-password"}
    assert client.post("/api/auth/register", json=credentials, headers=_origin()).status_code == 202
    duplicate = client.post(
        "/api/auth/register",
        json={"email": "EDITOR@example.com", "password": "another-long-password"},
        headers=_origin(),
    )
    assert duplicate.status_code == 409

    untrusted = client.post(
        "/api/auth/login",
        json=credentials,
        headers={"origin": "https://untrusted.example"},
    )
    assert untrusted.status_code == 403


def test_logout_requires_csrf_and_revokes_session(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    credentials = {"email": "editor@example.com", "password": "a-long-secure-password"}
    assert client.post("/api/auth/register", json=credentials, headers=_origin()).status_code == 202
    assert client.post("/api/auth/login", json=credentials, headers=_origin()).status_code == 200

    denied = client.post("/api/auth/logout", headers=_origin())
    assert denied.status_code == 403

    token = client.cookies["flexy_csrf"]
    logged_out = client.post(
        "/api/auth/logout",
        headers={**_origin(), "x-csrf-token": token},
    )
    assert logged_out.status_code == 200
    assert logged_out.json()["logged_out"] is True
    assert client.get("/api/auth/me").status_code == 401



def test_csrf_endpoint_issues_and_reuses_token_for_android_origin(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    android_origin = {"origin": "https://localhost"}

    first = client.get("/api/auth/csrf", headers=android_origin)
    assert first.status_code == 200
    token = first.json()["csrf_token"]
    assert token
    assert client.cookies.get("flexy_csrf") == token

    second = client.get("/api/auth/csrf", headers=android_origin)
    assert second.status_code == 200
    assert second.json()["csrf_token"] == token



def test_session_bound_csrf_works_without_third_party_csrf_cookie(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    credentials = {"email": "android@example.com", "password": "a-long-secure-password"}
    assert client.post("/api/auth/register", json=credentials, headers=_origin()).status_code == 202
    assert client.post("/api/auth/login", json=credentials, headers=_origin()).status_code == 200

    # Android WebView may retain the HttpOnly session cookie while rejecting a
    # cross-site, non-HttpOnly CSRF cookie. The session-bound token must still work.
    client.cookies.pop("flexy_csrf", None)
    issued = client.get("/api/auth/csrf", headers={"origin": "https://localhost"})
    assert issued.status_code == 200
    token = issued.json()["csrf_token"]
    assert token
    client.cookies.pop("flexy_csrf", None)

    logged_out = client.post(
        "/api/auth/logout",
        headers={"origin": "https://localhost", "x-csrf-token": token},
    )
    assert logged_out.status_code == 200
    assert logged_out.json()["logged_out"] is True


def test_csrf_endpoint_rejects_untrusted_origin(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    response = client.get(
        "/api/auth/csrf",
        headers={"origin": "https://untrusted.example"},
    )
    assert response.status_code == 403
