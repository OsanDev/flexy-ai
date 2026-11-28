from fastapi.testclient import TestClient

from app import auth_api, storage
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


def _headers():
    return {"origin": "http://localhost:5173"}


def test_email_verification_is_single_use_and_stores_only_token_hash(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    credentials = {"email": "editor@example.com", "password": "a-long-secure-password"}
    assert client.post("/api/auth/register", json=credentials, headers=_headers()).status_code == 201
    delivered = {}
    monkeypatch.setattr(auth_api, "_send_verification_email",
                        lambda email, token: delivered.update(email=email, token=token))
    requested = client.post("/api/auth/email-verification/request",
                            json={"email": credentials["email"]}, headers=_headers())
    assert requested.status_code == 200
    assert delivered["email"] == credentials["email"]
    with storage.connect() as db:
        row = db.execute("SELECT token_hash FROM email_verification_tokens").fetchone()
        user = db.execute("SELECT email_verified_at FROM users WHERE email=?",
                          (credentials["email"],)).fetchone()
    assert row["token_hash"] != delivered["token"]
    assert user["email_verified_at"] is None
    confirmed = client.post("/api/auth/email-verification/confirm",
                             json={"token": delivered["token"]}, headers=_headers())
    assert confirmed.status_code == 200
    assert confirmed.json()["email_verified"] is True
    with storage.connect() as db:
        user = db.execute("SELECT email_verified_at FROM users WHERE email=?",
                          (credentials["email"],)).fetchone()
    assert user["email_verified_at"]
    reused = client.post("/api/auth/email-verification/confirm",
                         json={"token": delivered["token"]}, headers=_headers())
    assert reused.status_code == 400


def test_email_verification_request_is_generic_and_checks_origin(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    known = client.post("/api/auth/email-verification/request",
                        json={"email": "known@example.com"}, headers=_headers())
    unknown = client.post("/api/auth/email-verification/request",
                          json={"email": "unknown@example.com"}, headers=_headers())
    assert known.status_code == unknown.status_code == 200
    assert known.json() == unknown.json()
    denied = client.post("/api/auth/email-verification/request",
                         json={"email": "unknown@example.com"},
                         headers={"origin": "https://untrusted.example"})
    assert denied.status_code == 403
