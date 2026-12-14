from starlette.requests import Request
from fastapi.testclient import TestClient

from app import storage, auth_api
from app.auth_api import _trusted_client_ip
from app.auth_tokens import consume_email_verification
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
    monkeypatch.setenv("FLEXY_ENV", "test")
    monkeypatch.setenv("FLEXY_TEST_AUTO_VERIFY_EMAIL", "false")
    storage.init_db()
    def auto_verify(email, token, purpose):
        if purpose == "verify_email":
            with storage.connect() as db:
                assert consume_email_verification(db, token)
    monkeypatch.setattr(auth_api, "_send_account_action", auto_verify)
    monkeypatch.setenv("FLEXY_PUBLIC_APP_URL", "https://app.example.test")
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


def _request(headers=None, client_host="127.0.0.1"):
    return Request({
        "type": "http",
        "http_version": "1.1",
        "method": "GET",
        "scheme": "https",
        "path": "/",
        "raw_path": b"/",
        "query_string": b"",
        "headers": [(k.lower().encode(), v.encode()) for k, v in (headers or {}).items()],
        "server": ("testserver", 443),
        "client": (client_host, 12345),
    })


def test_trusted_proxy_relay_uses_client_ip_only_with_shared_secret(monkeypatch):
    monkeypatch.setenv("FLEXY_TRUSTED_PROXY_SECRET", "test-relay-secret")
    request = _request({
        "x-flexy-client-ip": "203.0.113.42",
        "x-flexy-proxy-secret": "test-relay-secret",
    })
    assert _trusted_client_ip(request) == "203.0.113.42"


def test_trusted_proxy_relay_rejects_missing_or_wrong_secret(monkeypatch):
    monkeypatch.setenv("FLEXY_TRUSTED_PROXY_SECRET", "test-relay-secret")
    request = _request({
        "x-flexy-client-ip": "203.0.113.42",
        "x-flexy-proxy-secret": "wrong-secret",
    }, client_host="10.0.0.7")
    assert _trusted_client_ip(request) == "10.0.0.7"


def test_trusted_proxy_relay_rejects_invalid_client_ip(monkeypatch):
    monkeypatch.setenv("FLEXY_TRUSTED_PROXY_SECRET", "test-relay-secret")
    request = _request({
        "x-flexy-client-ip": "not-an-ip",
        "x-flexy-proxy-secret": "test-relay-secret",
    }, client_host="10.0.0.7")
    assert _trusted_client_ip(request) == "10.0.0.7"


def test_login_throttles_repeated_invalid_credentials(tmp_path, monkeypatch):
    with _isolated_client(tmp_path, monkeypatch) as client:
        assert _register(client, "login-limit@example.test").status_code == 202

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
            assert response.status_code == 202

        blocked = _register(client, "eleventh-user@example.test")
        assert blocked.status_code == 429
        assert int(blocked.headers["retry-after"]) > 0


def test_successful_login_clears_identity_failures(tmp_path, monkeypatch):
    with _isolated_client(tmp_path, monkeypatch) as client:
        assert _register(client, "login-reset@example.test").status_code == 202

        for _ in range(4):
            assert _login(client, "login-reset@example.test", "incorrect-password").status_code == 401

        assert _login(client, "login-reset@example.test", PASSWORD).status_code == 200

        for _ in range(5):
            assert _login(client, "login-reset@example.test", "incorrect-password").status_code == 401
