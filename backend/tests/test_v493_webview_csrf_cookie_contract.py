from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WEB_SRC = ROOT / "frontend-reference/apps/web/src"


def test_project_api_reads_csrf_cookie_with_optional_webview_whitespace():
    source = (WEB_SRC / "lib/projectApi.ts").read_text()
    assert 'document.cookie.split(/;\\\\s*/)' in source
    assert 'startsWith("flexy_csrf=")' in source
    assert 'visible cookies:' in source


def test_sign_out_uses_the_same_webview_safe_cookie_separator():
    source = (WEB_SRC / "App.tsx").read_text()
    assert 'document.cookie.split(/;\\\\s*/)' in source
    assert 'startsWith(prefix)' in source
