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
