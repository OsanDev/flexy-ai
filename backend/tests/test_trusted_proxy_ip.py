from starlette.requests import Request

from app.auth_api import _client_ip


def _request(headers=None, client=("10.0.0.8", 12345)):
    raw_headers = [
        (key.lower().encode("latin-1"), value.encode("latin-1"))
        for key, value in (headers or {}).items()
    ]
    return Request(
        {
            "type": "http",
            "http_version": "1.1",
            "method": "GET",
            "scheme": "https",
            "path": "/",
            "raw_path": b"/",
            "query_string": b"",
            "headers": raw_headers,
            "client": client,
            "server": ("testserver", 443),
        }
    )


def test_trusted_proxy_ip_is_used_with_matching_secret(monkeypatch):
    monkeypatch.setenv("FLEXY_TRUSTED_PROXY_SECRET", "test-shared-secret")
    request = _request(
        {
            "x-flexy-proxy-secret": "test-shared-secret",
            "x-flexy-client-ip": "2001:0db8:0:0:0:0:0:1",
        }
    )
    assert _client_ip(request) == "2001:db8::1"


def test_untrusted_proxy_secret_falls_back_to_peer_ip(monkeypatch):
    monkeypatch.setenv("FLEXY_TRUSTED_PROXY_SECRET", "test-shared-secret")
    request = _request(
        {
            "x-flexy-proxy-secret": "wrong-secret",
            "x-flexy-client-ip": "203.0.113.77",
        }
    )
    assert _client_ip(request) == "10.0.0.8"


def test_malformed_relayed_ip_falls_back_to_peer_ip(monkeypatch):
    monkeypatch.setenv("FLEXY_TRUSTED_PROXY_SECRET", "test-shared-secret")
    request = _request(
        {
            "x-flexy-proxy-secret": "test-shared-secret",
            "x-flexy-client-ip": "not-an-ip",
        }
    )
    assert _client_ip(request) == "10.0.0.8"


def test_relay_is_ignored_when_secret_is_not_configured(monkeypatch):
    monkeypatch.delenv("FLEXY_TRUSTED_PROXY_SECRET", raising=False)
    request = _request(
        {
            "x-flexy-proxy-secret": "attacker-controlled",
            "x-flexy-client-ip": "203.0.113.77",
        }
    )
    assert _client_ip(request) == "10.0.0.8"


def test_missing_peer_and_untrusted_relay_returns_unknown(monkeypatch):
    monkeypatch.delenv("FLEXY_TRUSTED_PROXY_SECRET", raising=False)
    request = _request(
        {"x-flexy-client-ip": "203.0.113.77"},
        client=None,
    )
    assert _client_ip(request) == "unknown"
