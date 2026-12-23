"""Test-only helper for exercising authenticated APIs after email verification."""
from app import auth_api


def register_verified(client, email, password, monkeypatch, origin="http://localhost:5173"):
    sent = []
    monkeypatch.setattr(auth_api, "send_verification_email", lambda recipient, token: sent.append((recipient, token)))
    response = client.post(
        "/api/auth/register",
        headers={"origin": origin},
        json={"email": email, "password": password},
    )
    assert response.status_code == 202, response.text
    assert sent and sent[-1][0] == email.casefold()
    verified = client.post(
        "/api/auth/verify",
        headers={"origin": origin},
        json={"token": sent[-1][1]},
    )
    assert verified.status_code == 200, verified.text
    logged_in = client.post(
        "/api/auth/login",
        headers={"origin": origin},
        json={"email": email, "password": password},
    )
    assert logged_in.status_code == 200, logged_in.text
    return logged_in.json()
