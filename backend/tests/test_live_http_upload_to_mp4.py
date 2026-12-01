"""Real HTTP-server upload-to-MP4 integration, in addition to the TestClient suite."""
from __future__ import annotations

import json
import shutil
import socket
import subprocess
import threading
import time
from pathlib import Path

import httpx
import pytest
import uvicorn

from app import main, storage
from app.rendering import probe_video_encoders

ORIGIN = "http://127.0.0.1:5173"


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="FFmpeg tools are not installed")
def test_live_http_upload_render_and_download(tmp_path, monkeypatch):
    """Exercise real TCP HTTP, browser-style cookies/CSRF, media upload and MP4 download."""
    if "libx264" not in probe_video_encoders().get("available", []):
        pytest.skip("This FFmpeg build does not include libx264")

    monkeypatch.setattr(storage, "DB_PATH", tmp_path / "flexy.sqlite3")
    monkeypatch.setattr(storage, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(storage, "MEDIA_DIR", tmp_path / "media")
    monkeypatch.setattr(storage, "RENDER_DIR", tmp_path / "renders")
    monkeypatch.setenv("FLEXY_COOKIE_SECURE", "false")
    monkeypatch.setenv("FLEXY_CORS_ORIGINS", ORIGIN)
    storage.ensure_dirs()

    source = tmp_path / "live-source.mp4"
    subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=24:duration=1.2",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", str(source),
    ], check=True, capture_output=True, timeout=30)

    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]

    server = uvicorn.Server(uvicorn.Config(
        main.app, host="127.0.0.1", port=port, log_level="error",
        lifespan="on", access_log=False,
    ))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{port}"

    try:
        deadline = time.monotonic() + 15
        while not server.started and thread.is_alive() and time.monotonic() < deadline:
            time.sleep(0.05)
        assert server.started, "Uvicorn did not start its live HTTP server"

        with httpx.Client(base_url=base_url, timeout=30, follow_redirects=True) as client:
            health = client.get("/api/health")
            assert health.status_code == 200
            assert health.json()["status"] == "ok"

            registered = client.post(
                "/api/auth/register", headers={"Origin": ORIGIN},
                json={"email": "live-http@example.test", "password": "correct-horse-battery-88"},
            )
            assert registered.status_code == 201, registered.text
            csrf = client.cookies.get("flexy_csrf")
            assert csrf, "Registration did not issue the readable CSRF cookie"
            protected_headers = {"Origin": ORIGIN, "X-CSRF-Token": csrf}

            project_id = "live-http-export-project"
            created = client.post("/api/projects", headers=protected_headers, json={
                "name": "Live HTTP export", "project": {"id": project_id}, "expected_revision": 0,
            })
            assert created.status_code == 200, created.text

            uploaded = client.post(
                f"/api/projects/{project_id}/media", headers=protected_headers,
                files={"file": ("source.mp4", source.read_bytes(), "video/mp4")},
            )
            assert uploaded.status_code == 200, uploaded.text
            media = uploaded.json()
            assert media["size_bytes"] > 1000 and media["duration"] > 1.0

            graph = {
                "clips": [{"media_id": media["id"], "source_start": 0,
                           "duration": 1.0, "timeline_start": 0}],
                "audio_clips": [], "captions": [], "width": 1280, "height": 720,
                "frame_rate": 24, "video_bitrate": "2M",
            }
            preflight = client.post(
                f"/api/projects/{project_id}/render-preflight",
                headers=protected_headers, json={"graph": graph},
            )
            assert preflight.status_code == 200, preflight.text
            assert preflight.json()["ready"] is True

            queued = client.post(
                f"/api/projects/{project_id}/renders",
                headers=protected_headers, json={"graph": graph},
            )
            assert queued.status_code == 202, queued.text
            render_id = queued.json()["id"]

            status = None
            deadline = time.monotonic() + 60
            while time.monotonic() < deadline:
                response = client.get(f"/api/renders/{render_id}")
                assert response.status_code == 200, response.text
                status = response.json()
                if status["status"] in {"completed", "failed", "cancelled", "interrupted"}:
                    break
                time.sleep(0.2)
            assert status and status["status"] == "completed", status

            downloaded = client.get(f"/api/renders/{render_id}/download")
            assert downloaded.status_code == 200, downloaded.text
            assert downloaded.headers["content-type"].startswith("video/mp4")
            export_path = tmp_path / "live-http-export.mp4"
            export_path.write_bytes(downloaded.content)
            probe_result = subprocess.run([
                "ffprobe", "-v", "error", "-show_entries",
                "format=format_name,duration:stream=codec_name,width,height,r_frame_rate",
                "-of", "json", str(export_path),
            ], check=True, capture_output=True, text=True, timeout=15)
            report = json.loads(probe_result.stdout)
            video = next(stream for stream in report["streams"] if stream.get("codec_name"))
            assert video["codec_name"] == "h264"
            assert (video["width"], video["height"]) == (1280, 720)
            assert video["r_frame_rate"] == "24/1"
            assert "mp4" in report["format"]["format_name"]
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        assert not thread.is_alive(), "Uvicorn HTTP test server did not shut down cleanly"
