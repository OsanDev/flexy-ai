from fastapi.testclient import TestClient

from app import storage
from app import auth_api
from app.main import app


def _client(tmp_path, monkeypatch):
    data_dir = tmp_path / "data"
    monkeypatch.setattr(storage, "DATA_DIR", data_dir)
    monkeypatch.setattr(storage, "DB_PATH", data_dir / "flexy.sqlite3")
    monkeypatch.setattr(storage, "MEDIA_DIR", data_dir / "media")
    monkeypatch.setattr(storage, "RENDER_DIR", data_dir / "renders")
    storage.init_db()
    monkeypatch.setenv("FLEXY_COOKIE_SECURE", "false")
    sent = []
    monkeypatch.setattr(auth_api, "send_verification_email", lambda email, token: sent.append((email, token)))
    return TestClient(app, base_url="http://testserver"), sent


def _origin():
    return {"origin": "http://localhost:5173"}


def _register(client, email="editor@example.com"):
    return client.post(
        "/api/auth/register",
        json={"email": email, "password": "a-long-secure-password"},
        headers=_origin(),
    )


def _verify(client, token):
    return client.post("/api/auth/verify", json={"token": token}, headers=_origin())


def test_register_requires_email_verification_before_session(tmp_path, monkeypatch):
    client, sent = _client(tmp_path, monkeypatch)
    response = _register(client, "Editor@Example.com")

    assert response.status_code == 202
    assert response.json()["verification_required"] is True
    assert sent and sent[0][0] == "editor@example.com"
    assert not client.cookies.get("flexy_session")
    assert client.get("/api/auth/me").status_code == 401

    blocked = client.post(
        "/api/auth/login",
        json={"email": "editor@example.com", "password": "a-long-secure-password"},
        headers=_origin(),
    )
    assert blocked.status_code == 403
    assert "Verify your email" in blocked.json()["detail"]

    verified = _verify(client, sent[0][1])
    assert verified.status_code == 200
    assert verified.json()["verified"] is True
    assert client.post(
        "/api/auth/login",
        json={"email": "editor@example.com", "password": "a-long-secure-password"},
        headers=_origin(),
    ).status_code == 200
    assert client.get("/api/auth/me").status_code == 200


def test_verification_link_is_single_use_and_rejects_invalid_tokens(tmp_path, monkeypatch):
    client, sent = _client(tmp_path, monkeypatch)
    assert _register(client).status_code == 202
    token = sent[0][1]

    assert _verify(client, token).status_code == 200
    assert _verify(client, token).status_code == 400
    assert _verify(client, "not-a-token").status_code == 400


def test_resend_verification_is_non_enumerating(tmp_path, monkeypatch):
    client, sent = _client(tmp_path, monkeypatch)
    response = client.post(
        "/api/auth/resend-verification",
        json={"email": "unknown@example.test"},
        headers=_origin(),
    )
    assert response.status_code == 202
    assert response.json()["accepted"] is True
    assert not sent

    assert _register(client, "resend@example.test").status_code == 202
    before = len(sent)
    response = client.post(
        "/api/auth/resend-verification",
        json={"email": "resend@example.test"},
        headers=_origin(),
    )
    assert response.status_code == 202
    assert len(sent) == before + 1


def test_resend_invalidates_previous_verification_link(tmp_path, monkeypatch):
    client, sent = _client(tmp_path, monkeypatch)
    assert _register(client).status_code == 202
    first = sent[-1][1]
    assert client.post(
        "/api/auth/resend-verification",
        json={"email": "editor@example.com"},
        headers=_origin(),
    ).status_code == 202
    second = sent[-1][1]

    assert first != second
    assert _verify(client, first).status_code == 400
    assert _verify(client, second).status_code == 200


def test_register_rejects_duplicate_email_and_untrusted_origin(tmp_path, monkeypatch):
    client, _sent = _client(tmp_path, monkeypatch)
    assert _register(client).status_code == 202
    duplicate = client.post(
        "/api/auth/register",
        json={"email": "EDITOR@example.com", "password": "another-long-password"},
        headers=_origin(),
    )
    assert duplicate.status_code == 409

    untrusted = client.post(
        "/api/auth/login",
        json={"email": "editor@example.com", "password": "a-long-secure-password"},
        headers={"origin": "https://untrusted.example"},
    )
    assert untrusted.status_code == 403


def test_logout_requires_csrf_and_revokes_session(tmp_path, monkeypatch):
    client, sent = _client(tmp_path, monkeypatch)
    assert _register(client).status_code == 202
    assert _verify(client, sent[0][1]).status_code == 200
    assert client.post(
        "/api/auth/login",
        json={"email": "editor@example.com", "password": "a-long-secure-password"},
        headers=_origin(),
    ).status_code == 200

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
    client, _sent = _client(tmp_path, monkeypatch)
    android_origin = {"origin": "https://localhost"}
    first = client.get("/api/auth/csrf", headers=android_origin)
    assert first.status_code == 200
    token = first.json()["csrf_token"]
    assert token
    assert client.cookies.get("flexy_csrf") == token
    second = client.get("/api/auth/csrf", headers=android_origin)
    assert second.status_code == 200
    assert second.json()["csrf_token"] == token


def test_csrf_endpoint_rejects_untrusted_origin(tmp_path, monkeypatch):
    client, _sent = _client(tmp_path, monkeypatch)
    response = client.get(
        "/api/auth/csrf",
        headers={"origin": "https://untrusted.example"},
    )
    assert response.status_code == 403
