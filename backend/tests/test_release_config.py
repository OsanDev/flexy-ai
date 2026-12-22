from app.main import APP_VERSION, configured_cors_origins, health
from app.auth_api import _origins


def test_cors_origins_parse_multiple_deployed_hosts():
    assert configured_cors_origins(" https://studio.example.com/ , https://www.example.com ") == [
        "https://studio.example.com",
        "https://www.example.com",
    ]


def test_cors_origins_keep_local_defaults_when_empty():
    assert configured_cors_origins(" , ") == [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]


def test_production_cors_has_no_localhost_fallback(monkeypatch):
    monkeypatch.setenv("FLEXY_ENV", "production")
    monkeypatch.delenv("FLEXY_CORS_ORIGINS", raising=False)

    assert configured_cors_origins() == []
    assert _origins() == set()


def test_production_cors_uses_only_explicit_origins(monkeypatch):
    monkeypatch.setenv("FLEXY_ENV", "production")
    monkeypatch.setenv("FLEXY_CORS_ORIGINS", " https://studio.example.com/ , https://www.example.com ")

    expected = ["https://studio.example.com", "https://www.example.com"]
    assert configured_cors_origins() == expected
    assert _origins() == set(expected)


def test_health_reports_current_release_version():
    assert health()["version"] == APP_VERSION == "4.6.0"


def test_frontend_package_version_matches_api_release():
    import json
    from pathlib import Path

    package = Path(__file__).resolve().parents[2] / "frontend-reference" / "apps" / "web" / "package.json"
    assert json.loads(package.read_text())["version"] == APP_VERSION == "4.6.0"


def test_production_app_startup_fails_without_explicit_cors_allowlist(tmp_path):
    import os
    import subprocess
    import sys
    from pathlib import Path

    backend = Path(__file__).resolve().parents[1]
    env = os.environ.copy()
    env["FLEXY_ENV"] = "production"
    env.pop("FLEXY_CORS_ORIGINS", None)
    result = subprocess.run(
        [sys.executable, "-c", "import app.main"],
        cwd=backend,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert result.returncode != 0
    assert "FLEXY_CORS_ORIGINS must contain the exact public frontend origin in production" in result.stderr


def test_production_app_startup_registers_only_explicit_cors_origins():
    import json
    import os
    import subprocess
    import sys
    from pathlib import Path

    backend = Path(__file__).resolve().parents[1]
    env = os.environ.copy()
    env["FLEXY_ENV"] = "production"
    env["FLEXY_CORS_ORIGINS"] = "https://studio.example.com,https://www.example.com"
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import json; from app.main import app; "
                "print(json.dumps(next(m.options['allow_origins'] for m in app.user_middleware "
                "if m.cls.__name__ == 'CORSMiddleware')))"
            ),
        ],
        cwd=backend,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )

    origins = json.loads(result.stdout.strip().splitlines()[-1])
    assert origins == ["https://studio.example.com", "https://www.example.com"]
    assert "http://localhost:5173" not in origins
    assert "http://127.0.0.1:5173" not in origins
    assert "https://localhost" not in origins
