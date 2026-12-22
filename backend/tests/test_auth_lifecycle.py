from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient

from app import storage
from app import auth_api
from app.main import app
from app.email_delivery import EmailDeliveryError


ORIGIN = {"origin": "http://localhost:5173"}
PASSWORD = "a-long-secure-password"


def _client(tmp_path, monkeypatch):
    data_dir = tmp_path / "data"
    monkeypatch.setattr(storage, "DATA_DIR", data_dir)
    monkeypatch.setattr(storage, "DB_PATH", data_dir / "flexy.sqlite3")
    monkeypatch.setattr(storage, "MEDIA_DIR", data_dir / "media")
    monkeypatch.setattr(storage, "RENDER_DIR", data_dir / "renders")
    monkeypatch.setenv("FLEXY_COOKIE_SECURE", "false")
    monkeypatch.setenv("FLEXY_ENV", "test")
    monkeypatch.setenv("FLEXY_TEST_AUTO_VERIFY_EMAIL", "false")
    monkeypatch.setenv("FLEXY_PUBLIC_APP_URL", "https://app.example.test")
    storage.init_db()
    return TestClient(app)


def _capture_mail(monkeypatch):
    sent = []

    def capture(*, to, subject, text, html=None):
        sent.append({"to": to, "subject": subject, "text": text})

    monkeypatch.setattr(auth_api, "send_transactional_email", capture)
    return sent


def _token(message):
    link = next(part for part in message["text"].split() if part.startswith("https://"))
    return parse_qs(urlparse(link).query)["token"][0]


def _register(client, email):
    return client.post(
        "/api/auth/register",
        json={"email": email, "password": PASSWORD},
        headers=ORIGIN,
    )


def test_registration_requires_email_verification_before_session(tmp_path, monkeypatch):
    sent = _capture_mail(monkeypatch)
    with _client(tmp_path, monkeypatch) as client:
        created = _register(client, "editor@example.test")
        assert created.status_code == 202
        assert created.json()["verification_required"] is True
        assert client.cookies.get("flexy_session") is None
        assert client.get("/api/auth/me").status_code == 401
        blocked = client.post(
            "/api/auth/login",
            json={"email": "editor@example.test", "password": PASSWORD},
            headers=ORIGIN,
        )
        assert blocked.status_code == 403
        assert "Verify your email" in blocked.json()["detail"]

        token = _token(sent[-1])
        verified = client.post("/api/auth/verify-email", json={"token": token}, headers=ORIGIN)
        assert verified.status_code == 200
        assert verified.json()["verified"] is True
        assert client.post("/api/auth/verify-email", json={"token": token}, headers=ORIGIN).status_code == 400

        login = client.post(
            "/api/auth/login",
            json={"email": "editor@example.test", "password": PASSWORD},
            headers=ORIGIN,
        )
        assert login.status_code == 200
        assert client.get("/api/auth/me").status_code == 200


def test_password_reset_is_single_use_and_revokes_all_sessions(tmp_path, monkeypatch):
    sent = _capture_mail(monkeypatch)
    with _client(tmp_path, monkeypatch) as client:
        assert _register(client, "reset@example.test").status_code == 202
        verify_token = _token(sent[-1])
        assert client.post("/api/auth/verify-email", json={"token": verify_token}, headers=ORIGIN).status_code == 200
        assert client.post(
            "/api/auth/login",
            json={"email": "reset@example.test", "password": PASSWORD},
            headers=ORIGIN,
        ).status_code == 200
        assert client.get("/api/auth/me").status_code == 200

        request = client.post(
            "/api/auth/forgot-password",
            json={"email": "reset@example.test"},
            headers=ORIGIN,
        )
        assert request.status_code == 200
        reset_token = _token(sent[-1])
        changed = client.post(
            "/api/auth/reset-password",
            json={"token": reset_token, "password": "a-different-secure-password"},
            headers=ORIGIN,
        )
        assert changed.status_code == 200
        assert client.get("/api/auth/me").status_code == 401
        assert client.post(
            "/api/auth/reset-password",
            json={"token": reset_token, "password": "another-secure-password"},
            headers=ORIGIN,
        ).status_code == 400
        assert client.post(
            "/api/auth/login",
            json={"email": "reset@example.test", "password": PASSWORD},
            headers=ORIGIN,
        ).status_code == 401
        assert client.post(
            "/api/auth/login",
            json={"email": "reset@example.test", "password": "a-different-secure-password"},
            headers=ORIGIN,
        ).status_code == 200


def test_forgot_password_response_does_not_disclose_unknown_email(tmp_path, monkeypatch):
    _capture_mail(monkeypatch)
    with _client(tmp_path, monkeypatch) as client:
        response = client.post(
            "/api/auth/forgot-password",
            json={"email": "nobody@example.test"},
            headers=ORIGIN,
        )
        assert response.status_code == 200
        assert response.json() == {
            "message": "If an active account exists, password reset instructions will be sent."
        }


def test_verification_and_reset_tokens_expire(tmp_path, monkeypatch):
    sent = _capture_mail(monkeypatch)
    with _client(tmp_path, monkeypatch) as client:
        assert _register(client, "expiry@example.test").status_code == 202
        token = _token(sent[-1])
        db = storage.connect()
        try:
            db.execute(
                "UPDATE auth_action_tokens SET expires_at=0 WHERE purpose='verify_email'"
            )
            db.commit()
        finally:
            db.close()
        expired = client.post("/api/auth/verify-email", json={"token": token}, headers=ORIGIN)
        assert expired.status_code == 400

        # Verify password-reset expiry independently from email-verification expiry.
        assert _register(client, "reset-expiry@example.test").status_code == 202
        verify_token = _token(sent[-1])
        assert client.post(
            "/api/auth/verify-email", json={"token": verify_token}, headers=ORIGIN
        ).status_code == 200
        assert client.post(
            "/api/auth/forgot-password",
            json={"email": "reset-expiry@example.test"},
            headers=ORIGIN,
        ).status_code == 200
        reset_token = _token(sent[-1])
        db = storage.connect()
        try:
            db.execute(
                "UPDATE auth_action_tokens SET expires_at=0 WHERE purpose='reset_password'"
            )
            db.commit()
        finally:
            db.close()
        reset_expired = client.post(
            "/api/auth/reset-password",
            json={"token": reset_token, "password": "a-new-secure-password"},
            headers=ORIGIN,
        )
        assert reset_expired.status_code == 400


def test_resend_verification_is_rate_limited_and_non_enumerating(tmp_path, monkeypatch):
    sent = _capture_mail(monkeypatch)
    with _client(tmp_path, monkeypatch) as client:
        assert _register(client, "resend@example.test").status_code == 202
        first = client.post(
            "/api/auth/resend-verification",
            json={"email": "resend@example.test"},
            headers=ORIGIN,
        )
        assert first.status_code == 200
        assert len(sent) == 2
        unknown = client.post(
            "/api/auth/resend-verification",
            json={"email": "missing@example.test"},
            headers=ORIGIN,
        )
        assert unknown.status_code == 200
        assert unknown.json() == first.json()
        for _ in range(2):
            response = client.post(
                "/api/auth/resend-verification",
                json={"email": "resend@example.test"},
                headers=ORIGIN,
            )
            assert response.status_code == 200
        blocked = client.post(
            "/api/auth/resend-verification",
            json={"email": "resend@example.test"},
            headers=ORIGIN,
        )
        assert blocked.status_code == 429


def test_password_reset_request_hides_email_delivery_failure(tmp_path, monkeypatch):
    def fail_delivery(**_kwargs):
        raise EmailDeliveryError("provider unavailable")

    monkeypatch.setattr(auth_api, "send_transactional_email", fail_delivery)
    with _client(tmp_path, monkeypatch) as client:
        assert _register(client, "delivery-failure@example.test").status_code == 503
        response = client.post(
            "/api/auth/forgot-password",
            json={"email": "delivery-failure@example.test"},
            headers=ORIGIN,
        )
        assert response.status_code == 200
        assert response.json() == {
            "message": "If an active account exists, password reset instructions will be sent."
        }


def _verified_logged_in_client(tmp_path, monkeypatch, email="delete@example.test"):
    sent = _capture_mail(monkeypatch)
    client = _client(tmp_path, monkeypatch)
    assert _register(client, email).status_code == 202
    token = _token(sent[-1])
    assert client.post("/api/auth/verify-email", json={"token": token}, headers=ORIGIN).status_code == 200
    assert client.post(
        "/api/auth/login",
        json={"email": email, "password": PASSWORD},
        headers=ORIGIN,
    ).status_code == 200
    return client


def test_account_deletion_removes_owned_database_rows_and_files(tmp_path, monkeypatch):
    client = _verified_logged_in_client(tmp_path, monkeypatch)
    user_id = client.get("/api/auth/me").json()["id"]

    project_id = "owned-project"
    media_id = "media-123"
    data_dir = storage.DATA_DIR
    storage.MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    storage.RENDER_DIR.mkdir(parents=True, exist_ok=True)
    thumbnail_dir = data_dir / "thumbnails"
    thumbnail_dir.mkdir(parents=True, exist_ok=True)
    media_file = storage.MEDIA_DIR / "owned-upload.mp4"
    render_file = storage.RENDER_DIR / "owned-export.mp4"
    thumbnail_file = thumbnail_dir / f"{media_id}-1000.jpg"
    media_file.write_bytes(b"media")
    render_file.write_bytes(b"render")
    thumbnail_file.write_bytes(b"thumbnail")

    with storage.connect() as db:
        db.execute(
            "INSERT INTO projects(id,owner_id,name,project_json) VALUES(?,?,?,?)",
            (project_id, user_id, "Owned project", "{}"),
        )
        db.execute(
            "INSERT INTO project_versions(project_id,revision,name,project_json) VALUES(?,?,?,?)",
            (project_id, 1, "Owned project", "{}"),
        )
        db.execute(
            "INSERT INTO media(id,project_id,filename,stored_name,mime_type,size_bytes) "
            "VALUES(?,?,?,?,?,?)",
            (media_id, project_id, "source.mp4", media_file.name, "video/mp4", 5),
        )
        db.execute(
            "INSERT INTO render_jobs(id,project_id,status,output_name) VALUES(?,?,?,?)",
            ("finished-render", project_id, "completed", render_file.name),
        )
        db.execute(
            "INSERT INTO projects(id,owner_id,name,project_json) VALUES(?,?,?,?)",
            ("legacy-unowned-project", None, "Legacy", "{}"),
        )

    csrf = client.cookies["flexy_csrf"]
    deleted = client.request("DELETE",
        "/api/auth/account",
        json={"password": PASSWORD},
        headers={**ORIGIN, "x-csrf-token": csrf},
    )
    assert deleted.status_code == 200
    assert deleted.json() == {"deleted": True}
    assert client.get("/api/auth/me").status_code == 401
    assert client.cookies.get("flexy_session") is None
    assert not media_file.exists()
    assert not render_file.exists()
    assert not thumbnail_file.exists()

    with storage.connect() as db:
        assert db.execute("SELECT 1 FROM users WHERE id=?", (user_id,)).fetchone() is None
        assert db.execute("SELECT 1 FROM projects WHERE id=?", (project_id,)).fetchone() is None
        assert db.execute(
            "SELECT 1 FROM projects WHERE id='legacy-unowned-project'"
        ).fetchone() is not None
        assert db.execute("SELECT 1 FROM media WHERE id=?", (media_id,)).fetchone() is None
        assert db.execute(
            "SELECT 1 FROM render_jobs WHERE id='finished-render'"
        ).fetchone() is None
        assert db.execute(
            "SELECT 1 FROM auth_action_tokens WHERE user_id=?", (user_id,)
        ).fetchone() is None
        assert db.execute("SELECT 1 FROM sessions WHERE user_id=?", (user_id,)).fetchone() is None


def test_account_deletion_requires_csrf_and_correct_password(tmp_path, monkeypatch):
    client = _verified_logged_in_client(tmp_path, monkeypatch)
    user_id = client.get("/api/auth/me").json()["id"]
    no_csrf = client.request("DELETE",
        "/api/auth/account",
        json={"password": PASSWORD},
        headers=ORIGIN,
    )
    assert no_csrf.status_code == 403

    wrong_password = client.request("DELETE",
        "/api/auth/account",
        json={"password": "not-the-correct-password"},
        headers={**ORIGIN, "x-csrf-token": client.cookies["flexy_csrf"]},
    )
    assert wrong_password.status_code == 403
    assert client.get("/api/auth/me").status_code == 200
    with storage.connect() as db:
        assert db.execute("SELECT 1 FROM users WHERE id=?", (user_id,)).fetchone() is not None


def test_account_deletion_refuses_active_render_jobs_without_removing_data(tmp_path, monkeypatch):
    client = _verified_logged_in_client(tmp_path, monkeypatch)
    user_id = client.get("/api/auth/me").json()["id"]
    with storage.connect() as db:
        db.execute(
            "INSERT INTO projects(id,owner_id,name,project_json) VALUES(?,?,?,?)",
            ("busy-project", user_id, "Busy project", "{}"),
        )
        db.execute(
            "INSERT INTO render_jobs(id,project_id,status) VALUES(?,?,?)",
            ("busy-render", "busy-project", "processing"),
        )

    response = client.request("DELETE",
        "/api/auth/account",
        json={"password": PASSWORD},
        headers={**ORIGIN, "x-csrf-token": client.cookies["flexy_csrf"]},
    )
    assert response.status_code == 409
    assert "active export" in response.json()["detail"]
    assert client.get("/api/auth/me").status_code == 200
    with storage.connect() as db:
        assert db.execute("SELECT 1 FROM users WHERE id=?", (user_id,)).fetchone() is not None
        assert db.execute("SELECT 1 FROM projects WHERE id='busy-project'").fetchone() is not None
