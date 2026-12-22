from __future__ import annotations

from io import BytesIO
from urllib.error import HTTPError, URLError

import pytest

from app import email_delivery


class _Response:
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


def _configured(monkeypatch):
    monkeypatch.setenv("RESEND_API_KEY", "test-only-key")
    monkeypatch.setenv("FLEXY_EMAIL_FROM", "JODIVK Test <test@example.test>")
    monkeypatch.setenv("FLEXY_PUBLIC_APP_URL", "https://jodivk.example")


def test_send_verification_email_builds_resend_request(monkeypatch):
    _configured(monkeypatch)
    captured = {}

    def fake_urlopen(request, timeout):
        captured["request"] = request
        captured["timeout"] = timeout
        return _Response()

    monkeypatch.setattr(email_delivery, "urlopen", fake_urlopen)
    email_delivery.send_verification_email("editor@example.test", "opaque-token")

    request = captured["request"]
    assert request.full_url == "https://api.resend.com/emails"
    assert request.get_method() == "POST"
    assert request.get_header("Authorization") == "Bearer test-only-key"
    assert captured["timeout"] == 10
    body = request.data.decode("utf-8")
    assert "editor@example.test" in body
    assert "https://jodivk.example/?verify=opaque-token" in body
    assert "24 hours" in body


def test_send_verification_email_requires_provider_configuration(monkeypatch):
    monkeypatch.delenv("RESEND_API_KEY", raising=False)
    monkeypatch.setenv("FLEXY_EMAIL_FROM", "test@example.test")
    monkeypatch.setenv("FLEXY_PUBLIC_APP_URL", "https://jodivk.example")

    with pytest.raises(email_delivery.EmailDeliveryError, match="not configured"):
        email_delivery.send_verification_email("editor@example.test", "opaque-token")


def test_send_verification_email_rejects_insecure_public_url(monkeypatch):
    _configured(monkeypatch)
    monkeypatch.setenv("FLEXY_PUBLIC_APP_URL", "http://jodivk.example")

    with pytest.raises(email_delivery.EmailDeliveryError, match="HTTPS"):
        email_delivery.send_verification_email("editor@example.test", "opaque-token")


def test_send_verification_email_does_not_leak_provider_response(monkeypatch):
    _configured(monkeypatch)

    def failed_urlopen(_request, timeout):
        raise HTTPError(
            "https://api.resend.com/emails", 401, "unauthorized",
            hdrs=None, fp=BytesIO(b"private provider response"),
        )

    monkeypatch.setattr(email_delivery, "urlopen", failed_urlopen)
    with pytest.raises(email_delivery.EmailDeliveryError) as error:
        email_delivery.send_verification_email("editor@example.test", "opaque-token")

    assert "401" in str(error.value)
    assert "private provider response" not in str(error.value)


def test_send_verification_email_handles_provider_network_failure(monkeypatch):
    _configured(monkeypatch)
    monkeypatch.setattr(
        email_delivery, "urlopen",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(URLError("private network detail")),
    )

    with pytest.raises(email_delivery.EmailDeliveryError, match="could not be reached"):
        email_delivery.send_verification_email("editor@example.test", "opaque-token")
