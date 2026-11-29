from app import storage
from app.referrals import attach_referral, ensure_referral_code, qualify_referral


def test_referral_awards_two_days_only_after_verification_and_only_once(tmp_path, monkeypatch):
    data_dir = tmp_path / "data"
    monkeypatch.setattr(storage, "DATA_DIR", data_dir)
    monkeypatch.setattr(storage, "DB_PATH", data_dir / "flexy.sqlite3")
    monkeypatch.setattr(storage, "MEDIA_DIR", data_dir / "media")
    monkeypatch.setattr(storage, "RENDER_DIR", data_dir / "renders")
    storage.init_db()

    from app.auth_core import create_user
    with storage.connect() as db:
        referrer = create_user(db, "referrer@example.com", "a-long-secure-password")
        db.execute("UPDATE users SET email_verified_at=CURRENT_TIMESTAMP WHERE id=?", (referrer.id,))
        code = ensure_referral_code(db, referrer.id)
        referred = create_user(db, "referred@example.com", "a-long-secure-password")
        attach_referral(db, referred.id, code)
        wallet = db.execute("SELECT available_days FROM referral_wallets WHERE user_id=?", (referrer.id,)).fetchone()
        assert wallet is None
        qualify_referral(db, referred.id)
        qualify_referral(db, referred.id)
        wallet = db.execute("SELECT available_days FROM referral_wallets WHERE user_id=?", (referrer.id,)).fetchone()
        assert wallet["available_days"] == 2
        assert db.execute("SELECT COUNT(*) FROM referral_rewards WHERE referrer_id=?", (referrer.id,)).fetchone()[0] == 1


def test_referral_rejects_self_referral_and_unverified_referrer(tmp_path, monkeypatch):
    data_dir = tmp_path / "data"
    monkeypatch.setattr(storage, "DATA_DIR", data_dir)
    monkeypatch.setattr(storage, "DB_PATH", data_dir / "flexy.sqlite3")
    monkeypatch.setattr(storage, "MEDIA_DIR", data_dir / "media")
    monkeypatch.setattr(storage, "RENDER_DIR", data_dir / "renders")
    storage.init_db()

    from app.auth_core import create_user
    with storage.connect() as db:
        user = create_user(db, "new@example.com", "a-long-secure-password")
        code = ensure_referral_code(db, user.id)
        attach_referral(db, user.id, code)
        assert db.execute("SELECT COUNT(*) FROM referrals").fetchone()[0] == 0
        another = create_user(db, "another@example.com", "a-long-secure-password")
        attach_referral(db, another.id, code)
        assert db.execute("SELECT COUNT(*) FROM referrals").fetchone()[0] == 0


def test_referral_claim_caps_lifetime_claims_at_30_days(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from app import auth_api
    from app.main import app

    data_dir = tmp_path / "data"
    monkeypatch.setattr(storage, "DATA_DIR", data_dir)
    monkeypatch.setattr(storage, "DB_PATH", data_dir / "flexy.sqlite3")
    monkeypatch.setattr(storage, "MEDIA_DIR", data_dir / "media")
    monkeypatch.setattr(storage, "RENDER_DIR", data_dir / "renders")
    storage.init_db()
    monkeypatch.setattr(auth_api, "_send_verification_email", lambda email, token: None)
    monkeypatch.setenv("FLEXY_COOKIE_SECURE", "false")
    client = TestClient(app, base_url="http://testserver")
    credentials = {"email": "claim@example.com", "password": "a-long-secure-password"}
    registered = client.post("/api/auth/register", json=credentials, headers={"origin": "http://localhost:5173"})
    assert registered.status_code == 201
    with storage.connect() as db:
        db.execute("UPDATE users SET email_verified_at=CURRENT_TIMESTAMP WHERE email=?", (credentials["email"],))
        user_id = db.execute("SELECT id FROM users WHERE email=?", (credentials["email"],)).fetchone()["id"]
        db.execute("INSERT OR REPLACE INTO referral_wallets(user_id,available_days,claimed_days) VALUES(?,40,0)", (user_id,))
        db.commit()
    assert client.post("/api/auth/login", json=credentials, headers={"origin": "http://localhost:5173"}).status_code == 200
    csrf = client.cookies.get("flexy_csrf")
    claimed = client.post("/api/referrals/claim", headers={"origin": "http://localhost:5173", "X-CSRF-Token": csrf})
    assert claimed.status_code == 200
    assert claimed.json()["claimed_days"] == 30
    blocked = client.post("/api/referrals/claim", headers={"origin": "http://localhost:5173", "X-CSRF-Token": csrf})
    assert blocked.status_code == 409
    with storage.connect() as db:
        wallet = db.execute("SELECT available_days,claimed_days FROM referral_wallets WHERE user_id=?", (user_id,)).fetchone()
        entitlement = db.execute("SELECT subscription_expires_at FROM users WHERE id=?", (user_id,)).fetchone()
    assert wallet["available_days"] == 10
    assert wallet["claimed_days"] == 30
    assert entitlement["subscription_expires_at"] is not None
