import asyncio

import pytest
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app import storage
from app import main as main_module
from app.main import app


ORIGIN = "http://localhost:5173"
PASSWORD = "a-long-secure-password"


def _client_with_project(tmp_path, monkeypatch):
    data_dir = tmp_path / "data"
    monkeypatch.setattr(storage, "DATA_DIR", data_dir)
    monkeypatch.setattr(storage, "DB_PATH", data_dir / "flexy.sqlite3")
    monkeypatch.setattr(storage, "MEDIA_DIR", data_dir / "media")
    monkeypatch.setattr(storage, "RENDER_DIR", data_dir / "renders")
    monkeypatch.setenv("FLEXY_COOKIE_SECURE", "false")
    storage.init_db()

    client = TestClient(app, raise_server_exceptions=False)
    registered = client.post(
        "/api/auth/register",
        json={"email": "storage-guard@example.test", "password": PASSWORD},
        headers={"origin": ORIGIN},
    )
    assert registered.status_code == 201
    created = client.post(
        "/api/projects",
        json={"name": "Storage guard", "project": {"id": "storage-guard-project"}, "expected_revision": 0},
        headers={
            "origin": ORIGIN,
            "x-csrf-token": client.cookies.get("flexy_csrf", ""),
        },
    )
    assert created.status_code == 200
    return client


def test_upload_rejected_when_volume_has_no_safe_free_space(tmp_path, monkeypatch):
    client = _client_with_project(tmp_path, monkeypatch)
    monkeypatch.setattr(
        main_module.shutil,
        "disk_usage",
        lambda _path: SimpleNamespace(total=500, used=480, free=20 * 1024 * 1024),
    )

    response = client.post(
        "/api/projects/storage-guard-project/media",
        files={"file": ("clip.mp4", b"not-written", "video/mp4")},
        headers={
            "origin": ORIGIN,
            "x-csrf-token": client.cookies.get("flexy_csrf", ""),
        },
    )

    assert response.status_code == 507
    assert "storage is low" in response.json()["detail"].lower()
    with storage.connect() as db:
        assert db.execute("SELECT COUNT(*) FROM media").fetchone()[0] == 0
    assert list(storage.MEDIA_DIR.iterdir()) == []


def test_upload_budget_preserves_reserved_volume_space(tmp_path, monkeypatch):
    client = _client_with_project(tmp_path, monkeypatch)
    monkeypatch.setattr(
        main_module.shutil,
        "disk_usage",
        lambda _path: SimpleNamespace(total=500, used=435, free=65 * 1024 * 1024),
    )

    response = client.post(
        "/api/projects/storage-guard-project/media",
        files={"file": ("clip.mp4", b"x" * (2 * 1024 * 1024), "video/mp4")},
        headers={
            "origin": ORIGIN,
            "x-csrf-token": client.cookies.get("flexy_csrf", ""),
        },
    )

    assert response.status_code == 413
    assert "storage safety limit" in response.json()["detail"].lower()
    assert list(storage.MEDIA_DIR.iterdir()) == []

def test_unexpected_media_probe_failure_removes_uploaded_file(tmp_path, monkeypatch):
    client = _client_with_project(tmp_path, monkeypatch)
    monkeypatch.setattr(
        main_module,
        "probe_media",
        lambda _path: (_ for _ in ()).throw(RuntimeError("unexpected probe failure")),
    )

    response = client.post(
        "/api/projects/storage-guard-project/media",
        files={"file": ("clip.mp4", b"valid-looking-upload", "video/mp4")},
        headers={
            "origin": ORIGIN,
            "x-csrf-token": client.cookies.get("flexy_csrf", ""),
        },
    )

    assert response.status_code == 500
    assert list(storage.MEDIA_DIR.iterdir()) == []
    with storage.connect() as db:
        assert db.execute("SELECT COUNT(*) FROM media").fetchone()[0] == 0


def test_unexpected_media_database_failure_removes_uploaded_file(tmp_path, monkeypatch):
    client = _client_with_project(tmp_path, monkeypatch)
    monkeypatch.setattr(
        main_module,
        "probe_media",
        lambda _path: {"duration": 1.0, "streams": [{"codec_type": "video"}]},
    )
    monkeypatch.setattr(
        storage,
        "add_media_for_owner",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(RuntimeError("unexpected database failure")),
    )

    response = client.post(
        "/api/projects/storage-guard-project/media",
        files={"file": ("clip.mp4", b"valid-looking-upload", "video/mp4")},
        headers={
            "origin": ORIGIN,
            "x-csrf-token": client.cookies.get("flexy_csrf", ""),
        },
    )

    assert response.status_code == 500
    assert list(storage.MEDIA_DIR.iterdir()) == []
    with storage.connect() as db:
        assert db.execute("SELECT COUNT(*) FROM media").fetchone()[0] == 0



def test_cancelled_upload_removes_partial_file(tmp_path, monkeypatch):
    data_dir = tmp_path / "data"
    monkeypatch.setattr(storage, "DATA_DIR", data_dir)
    monkeypatch.setattr(storage, "MEDIA_DIR", data_dir / "media")
    monkeypatch.setattr(storage, "RENDER_DIR", data_dir / "renders")
    monkeypatch.setattr(
        storage,
        "get_project_for_owner",
        lambda _owner_id, _project_id: {"id": "cancelled-upload-project"},
    )
    monkeypatch.setattr(
        main_module.shutil,
        "disk_usage",
        lambda _path: SimpleNamespace(total=500, used=100, free=400 * 1024 * 1024),
    )

    class CancelledUpload:
        filename = "clip.mp4"
        content_type = "video/mp4"

        def __init__(self):
            self.read_count = 0
            self.closed = False

        async def read(self, _size):
            self.read_count += 1
            if self.read_count == 1:
                return b"partial-upload"
            raise asyncio.CancelledError()

        async def close(self):
            self.closed = True

    upload = CancelledUpload()

    with pytest.raises(asyncio.CancelledError):
        asyncio.run(
            main_module.upload_media(
                "cancelled-upload-project",
                upload,
                SimpleNamespace(id="test-owner"),
            )
        )

    assert upload.closed is True
    assert list(storage.MEDIA_DIR.iterdir()) == []
