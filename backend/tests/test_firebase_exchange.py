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
    return TestClient(app, base_url="http://testserver")


def _claims(uid="google-user-1", email="creator@example.com"):
    return {
        "uid": uid,
        "email": email,
        "email_verified": True,
        "firebase": {"sign_in_provider": "google.com"},
    }


def test_firebase_exchange_creates_flexy_session_and_identity(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    monkeypatch.setattr(auth_api, "verify_firebase_id_token", lambda _token: _claims())

    response = client.post(
        "/api/auth/firebase/exchange",
        json={"id_token": "verified-token"},
        headers={"origin": "http://localhost:5173"},
    )
    assert response.status_code == 200
    assert response.json()["email"] == "creator@example.com"
    assert client.cookies.get("flexy_session")
    assert client.get("/api/auth/me").status_code == 200

    with storage.connect() as db:
        rows = db.execute("SELECT provider, firebase_uid, user_id FROM firebase_identities").fetchall()
        assert len(rows) == 1
        assert rows[0]["provider"] == "google.com"
        assert rows[0]["firebase_uid"] == "google-user-1"
        assert rows[0]["user_id"] == response.json()["id"]


def test_firebase_exchange_reuses_existing_identity(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    monkeypatch.setattr(auth_api, "verify_firebase_id_token", lambda _token: _claims())

    first = client.post(
        "/api/auth/firebase/exchange", json={"id_token": "token"},
        headers={"origin": "http://localhost:5173"},
    )
    second = client.post(
        "/api/auth/firebase/exchange", json={"id_token": "token"},
        headers={
            "origin": "http://localhost:5173",
            "x-csrf-token": client.cookies.get("flexy_csrf", ""),
        },
    )
    assert first.status_code == second.status_code == 200
    assert first.json()["id"] == second.json()["id"]


def test_firebase_exchange_never_auto_links_existing_email(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    registration = client.post(
        "/api/auth/register",
        json={"email": "creator@example.com", "password": "a-long-secure-password"},
        headers={"origin": "http://localhost:5173"},
    )
    assert registration.status_code == 201
    client.post(
        "/api/auth/logout",
        headers={
            "origin": "http://localhost:5173",
            "x-csrf-token": client.cookies["flexy_csrf"],
        },
    )
    monkeypatch.setattr(auth_api, "verify_firebase_id_token", lambda _token: _claims())

    response = client.post(
        "/api/auth/firebase/exchange", json={"id_token": "token"},
        headers={"origin": "http://localhost:5173"},
    )
    assert response.status_code == 409
    assert client.get("/api/auth/me").status_code == 401


def test_firebase_exchange_rejects_unverified_email(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    claims = _claims()
    claims["email_verified"] = False
    monkeypatch.setattr(auth_api, "verify_firebase_id_token", lambda _token: claims)

    response = client.post(
        "/api/auth/firebase/exchange", json={"id_token": "token"},
        headers={"origin": "http://localhost:5173"},
    )
    assert response.status_code == 403


def test_firebase_exchange_rejects_untrusted_origin(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    monkeypatch.setattr(auth_api, "verify_firebase_id_token", lambda _token: _claims())
    response = client.post(
        "/api/auth/firebase/exchange", json={"id_token": "token"},
        headers={"origin": "https://untrusted.example"},
    )
    assert response.status_code == 403
