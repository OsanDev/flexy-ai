from starlette.requests import Request

from app import storage
from app.auth_api import _trusted_client_ip


def _request(headers=None, client=("10.0.0.9", 12345)):
    raw_headers = [(key.lower().encode(), value.encode()) for key, value in (headers or {}).items()]
    return Request({
        "type": "http",
        "http_version": "1.1",
        "method": "POST",
        "scheme": "https",
        "path": "/api/auth/login",
        "raw_path": b"/api/auth/login",
        "query_string": b"",
        "headers": raw_headers,
        "client": client,
        "server": ("testserver", 443),
    })


def test_auth_rate_limit_blocks_after_limit_and_resets(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(storage, "DB_PATH", tmp_path / "data" / "test.sqlite3")
    storage.init_db()
    assert storage.consume_auth_rate_limit("login:test", 2, 60, now=1000) == 0
    assert storage.consume_auth_rate_limit("login:test", 2, 60, now=1001) == 0
    assert storage.consume_auth_rate_limit("login:test", 2, 60, now=1002) == 58
    assert storage.consume_auth_rate_limit("login:test", 2, 60, now=1060) == 0


def test_trusted_frontend_relay_uses_validated_edge_ip(monkeypatch):
    monkeypatch.setenv("FLEXY_TRUSTED_PROXY_SECRET", "test-shared-secret")
    request = _request({
        "x-flexy-proxy-secret": "test-shared-secret",
        "x-flexy-client-ip": "203.0.113.42",
    })
    assert _trusted_client_ip(request) == "203.0.113.42"


def test_untrusted_or_invalid_relay_falls_back_to_socket_peer(monkeypatch):
    monkeypatch.setenv("FLEXY_TRUSTED_PROXY_SECRET", "test-shared-secret")
    forged = _request({
        "x-flexy-proxy-secret": "wrong-secret",
        "x-flexy-client-ip": "198.51.100.77",
    })
    malformed = _request({
        "x-flexy-proxy-secret": "test-shared-secret",
        "x-flexy-client-ip": "not-an-ip",
    })
    assert _trusted_client_ip(forged) == "10.0.0.9"
    assert _trusted_client_ip(malformed) == "10.0.0.9"


def test_relay_header_is_not_trusted_without_configured_secret(monkeypatch):
    monkeypatch.delenv("FLEXY_TRUSTED_PROXY_SECRET", raising=False)
    request = _request({
        "x-flexy-proxy-secret": "attacker-controlled",
        "x-flexy-client-ip": "192.0.2.88",
    })
    assert _trusted_client_ip(request) == "10.0.0.9"
