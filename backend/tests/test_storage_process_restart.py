"""Verify the SQLite database and media files survive a backend process restart."""
import os
import subprocess
import sys
from pathlib import Path


def _run_backend_process(data_dir: Path, source: str) -> str:
    env = os.environ.copy()
    env["FLEXY_DATA_DIR"] = str(data_dir)
    backend_root = Path(__file__).resolve().parents[1]
    env["PYTHONPATH"] = str(backend_root) + os.pathsep + env.get("PYTHONPATH", "")
    completed = subprocess.run(
        [sys.executable, "-c", source],
        cwd=backend_root,
        env=env,
        check=True,
        capture_output=True,
        text=True,
        timeout=20,
    )
    return completed.stdout.strip()


def test_account_project_and_media_survive_backend_process_restart(tmp_path):
    data_dir = tmp_path / "persistent-data"
    initialize = """
from pathlib import Path
from app import storage
storage.init_db()
with storage.connect() as db:
    db.execute(
        "INSERT INTO users(id,email,password_hash) VALUES(?,?,?)",
        ("restart-user", "restart@example.test", "test-hash"),
    )
storage.save_project_for_owner(
    "restart-user", "restart-project", "Restart proof", {"timeline": []}, 0
)
storage.MEDIA_DIR.mkdir(parents=True, exist_ok=True)
(storage.MEDIA_DIR / "restart-proof.bin").write_bytes(b"persistent-media")
print("initialized")
"""
    verify_after_restart = """
from app import storage
storage.init_db()
user = storage.connect()
try:
    account = user.execute(
        "SELECT id FROM users WHERE email=?", ("restart@example.test",)
    ).fetchone()
finally:
    user.close()
project = storage.get_project_for_owner("restart-user", "restart-project")
media = storage.MEDIA_DIR / "restart-proof.bin"
assert account is not None
assert project is not None and project["name"] == "Restart proof"
assert media.read_bytes() == b"persistent-media"
print("restart-persistence-ok")
"""

    assert _run_backend_process(data_dir, initialize) == "initialized"
    assert _run_backend_process(data_dir, verify_after_restart) == "restart-persistence-ok"



def test_active_render_jobs_are_interrupted_after_backend_restart(tmp_path):
    data_dir = tmp_path / "render-recovery-data"
    initialize = """
from app import storage
storage.init_db()
with storage.connect() as db:
    db.execute(
        "INSERT INTO users(id,email,password_hash) VALUES(?,?,?)",
        ("render-user", "render@example.test", "test-hash"),
    )
storage.save_project_for_owner(
    "render-user", "render-project", "Render recovery", {"timeline": []}, 0
)
with storage.connect() as db:
    db.executemany(
        "INSERT INTO render_jobs(id,project_id,status,progress,output_name) VALUES(?,?,?,?,?)",
        [
            ("queued-job", "render-project", "queued", 0, None),
            ("processing-job", "render-project", "processing", 42, None),
            ("cancelling-job", "render-project", "cancelling", 67, None),
            ("completed-job", "render-project", "completed", 100, "done.mp4"),
            ("failed-job", "render-project", "failed", 20, None),
            ("cancelled-job", "render-project", "cancelled", 10, None),
            ("interrupted-job", "render-project", "interrupted", 55, None),
        ],
    )
print("render-jobs-initialized")
"""
    recover_after_restart = """
from app import storage
storage.init_db()
recovered = storage.recover_interrupted_jobs()
assert {job["id"] for job in recovered} == {
    "queued-job", "processing-job", "cancelling-job"
}
assert {job["status"] for job in recovered} == {
    "queued", "processing", "cancelling"
}
with storage.connect() as db:
    statuses = {
        row["id"]: row["status"]
        for row in db.execute("SELECT id,status FROM render_jobs")
    }
assert statuses == {
    "queued-job": "interrupted",
    "processing-job": "interrupted",
    "cancelling-job": "interrupted",
    "completed-job": "completed",
    "failed-job": "failed",
    "cancelled-job": "cancelled",
    "interrupted-job": "interrupted",
}
print("render-recovery-ok")
"""

    assert _run_backend_process(data_dir, initialize) == "render-jobs-initialized"
    assert _run_backend_process(data_dir, recover_after_restart) == "render-recovery-ok"
