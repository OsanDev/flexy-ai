from fastapi.testclient import TestClient

from app import storage
from app.main import app


ORIGIN = "http://localhost:5173"
PASSWORD = "a-long-secure-password"


def _isolated_client(tmp_path, monkeypatch):
    data_dir = tmp_path / "data"
    monkeypatch.setattr(storage, "DATA_DIR", data_dir)
    monkeypatch.setattr(storage, "DB_PATH", data_dir / "flexy.sqlite3")
    monkeypatch.setattr(storage, "MEDIA_DIR", data_dir / "media")
    monkeypatch.setattr(storage, "RENDER_DIR", data_dir / "renders")
    monkeypatch.setenv("FLEXY_COOKIE_SECURE", "false")
    storage.init_db()
    return TestClient(app)


def _register(client, email):
    return client.post(
        "/api/auth/register",
        json={"email": email, "password": PASSWORD},
        headers={"origin": ORIGIN},
    )


def _login(client, email, password):
    return client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
        headers={"origin": ORIGIN},
    )


def test_login_throttles_repeated_invalid_credentials(tmp_path, monkeypatch):
    with _isolated_client(tmp_path, monkeypatch) as client:
        assert _register(client, "login-limit@example.test").status_code == 201

        for _ in range(5):
            response = _login(client, "login-limit@example.test", "incorrect-password")
            assert response.status_code == 401

        blocked = _login(client, "login-limit@example.test", PASSWORD)
        assert blocked.status_code == 429
        assert int(blocked.headers["retry-after"]) > 0
        assert blocked.json()["detail"] == "Too many attempts. Please wait before trying again."


def test_registration_is_throttled_per_client_ip(tmp_path, monkeypatch):
    with _isolated_client(tmp_path, monkeypatch) as client:
        for index in range(10):
            response = _register(client, f"new-user-{index}@example.test")
            assert response.status_code == 201

        blocked = _register(client, "eleventh-user@example.test")
        assert blocked.status_code == 429
        assert int(blocked.headers["retry-after"]) > 0


def test_successful_login_clears_identity_failures(tmp_path, monkeypatch):
    with _isolated_client(tmp_path, monkeypatch) as client:
        assert _register(client, "login-reset@example.test").status_code == 201

        for _ in range(4):
            assert _login(client, "login-reset@example.test", "incorrect-password").status_code == 401

        assert _login(client, "login-reset@example.test", PASSWORD).status_code == 200

        for _ in range(5):
            assert _login(client, "login-reset@example.test", "incorrect-password").status_code == 401
