from app import storage

def test_auth_rate_limit_blocks_after_limit_and_resets(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(storage, "DB_PATH", tmp_path / "data" / "test.sqlite3")
    storage.init_db()
    assert storage.consume_auth_rate_limit("login:test", 2, 60, now=1000) == 0
    assert storage.consume_auth_rate_limit("login:test", 2, 60, now=1001) == 0
    assert storage.consume_auth_rate_limit("login:test", 2, 60, now=1002) == 58
    assert storage.consume_auth_rate_limit("login:test", 2, 60, now=1060) == 0
