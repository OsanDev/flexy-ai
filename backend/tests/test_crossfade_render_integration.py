"""Real FFmpeg coverage for true overlapping video crossfades."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

from app.rendering import RenderValidationError, probe_video_encoders, render_mp4, validate_render_graph


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg is required")
def test_real_mp4_crossfade_blends_outgoing_and_incoming_frames(tmp_path: Path):
    if "libx264" not in probe_video_encoders().get("available", []):
        pytest.skip("This FFmpeg build does not include libx264")

    red = tmp_path / "red.mp4"
    blue = tmp_path / "blue.mp4"
    output = tmp_path / "crossfade.mp4"

    for color, target in (("red", red), ("blue", blue)):
        subprocess.run(
            [
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                "-f", "lavfi", "-i", f"color=c={color}:s=64x64:r=10:d=2",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", str(target),
            ],
            check=True, capture_output=True, timeout=30,
        )

    graph = {
        "clips": [
            {
                "path": str(red), "source_start": 0, "duration": 1.5,
                "timeline_start": 0, "track_index": 0, "transition": "none",
                "is_image": False, "opacity": 1.0, "scale": 1.0,
                "position_x": 0, "position_y": 0,
            },
            {
                "path": str(blue), "source_start": 0, "duration": 1.0,
                "timeline_start": 1.0, "track_index": 0, "transition": "crossfade",
                "is_image": False, "opacity": 1.0, "scale": 1.0,
                "position_x": 0, "position_y": 0,
            },
        ],
        "audio_clips": [], "captions": [], "video_duration": 2.0,
        "width": 64, "height": 64, "frame_rate": 10, "video_bitrate": "500k",
    }

    render_mp4(graph, output)

    frame = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", "1.2",
            "-i", str(output), "-frames:v", "1", "-f", "rawvideo",
            "-pix_fmt", "rgb24", "pipe:1",
        ],
        check=True, capture_output=True, timeout=30,
    ).stdout
    assert len(frame) == 64 * 64 * 3
    red_value, green_value, blue_value = frame[(32 * 64 + 32) * 3:(32 * 64 + 32) * 3 + 3]
    assert red_value > 60, (red_value, green_value, blue_value)
    assert blue_value > 60, (red_value, green_value, blue_value)
    assert green_value < 80, (red_value, green_value, blue_value)


def test_crossfade_requires_an_earlier_overlapping_clip_on_same_track(tmp_path: Path):
    media_dir = tmp_path / "media"
    media_dir.mkdir()
    (media_dir / "first.mp4").write_bytes(b"video")
    (media_dir / "second.mp4").write_bytes(b"video")

    with patch("app.rendering.storage.MEDIA_DIR", media_dir), patch(
        "app.rendering.storage.get_media",
        side_effect=[
            {"stored_name": "first.mp4", "mime_type": "video/mp4"},
            {"stored_name": "second.mp4", "mime_type": "video/mp4"},
        ],
    ):
        with pytest.raises(RenderValidationError, match="Crossfade requires an overlapping earlier clip"):
            validate_render_graph({
                "clips": [
                    {"media_id": "first", "duration": 2, "timeline_start": 0, "track_index": 0},
                    {"media_id": "second", "duration": 2, "timeline_start": 2, "track_index": 0,
                     "transition": "crossfade"},
                ]
            })


def test_crossfade_accepts_valid_same_track_overlap(tmp_path: Path):
    media_dir = tmp_path / "media"
    media_dir.mkdir()
    (media_dir / "first.mp4").write_bytes(b"video")
    (media_dir / "second.mp4").write_bytes(b"video")

    with patch("app.rendering.storage.MEDIA_DIR", media_dir), patch(
        "app.rendering.storage.get_media",
        side_effect=[
            {"stored_name": "first.mp4", "mime_type": "video/mp4"},
            {"stored_name": "second.mp4", "mime_type": "video/mp4"},
        ],
    ):
        result = validate_render_graph({
            "clips": [
                {"media_id": "first", "duration": 2, "timeline_start": 0, "track_index": 0},
                {"media_id": "second", "duration": 2, "timeline_start": 1.5, "track_index": 0,
                 "transition": "crossfade"},
            ]
        })
    assert result["clips"][1]["transition"] == "crossfade"
