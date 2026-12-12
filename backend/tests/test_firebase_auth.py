import pytest

from app import firebase_auth


def test_firebase_verification_fails_closed_without_project_configuration(monkeypatch):
    firebase_auth._firebase_app.cache_clear()
    monkeypatch.delenv("FIREBASE_PROJECT_ID", raising=False)

    with pytest.raises(firebase_auth.FirebaseAuthNotConfigured):
        firebase_auth.verify_firebase_id_token("syntactically-valid-looking-token")

    firebase_auth._firebase_app.cache_clear()


def test_firebase_verification_rejects_empty_or_oversized_tokens():
    with pytest.raises(firebase_auth.FirebaseTokenInvalid):
        firebase_auth.verify_firebase_id_token("")

    with pytest.raises(firebase_auth.FirebaseTokenInvalid):
        firebase_auth.verify_firebase_id_token("x" * 16_385)
