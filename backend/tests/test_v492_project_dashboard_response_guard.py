from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB_SRC = ROOT.parent / "frontend-reference/apps/web/src"


def test_project_list_normalizes_missing_dashboard_arrays():
    source = (WEB_SRC / "lib/projectApi.ts").read_text()
    assert "Array.isArray(payload?.projects) ? payload.projects : []" in source
    assert "Array.isArray(payload?.folders) ? payload.folders : []" in source


def test_dashboard_guards_media_metadata_before_reading_mime_type():
    source = (WEB_SRC / "components/ProjectDashboard.tsx").read_text()
    assert "Array.isArray(response?.media) ? response.media : []" in source
    assert 'typeof item?.mime_type === "string"' in source
