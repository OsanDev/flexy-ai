from app.story_intelligence import build_story_structure

def test_transcript_is_split_into_bounded_story_beats():
    result = build_story_structure("Make a short story", [{"id": "v1", "type": "video"}],
        "Follow this journey. Today we started with one idea. We kept learning. Finally, we found the solution. Follow for more.")
    assert result["mode"] == "transcript_guided"
    assert len(result["beats"]) == 5
    assert result["beats"][0]["role"] == "hook"
    assert result["beats"][-1]["role"] == "call_to_action"
    assert all(beat["source"] == "supplied_transcript" for beat in result["beats"])
    assert result["visual_asset_count"] == 1

def test_without_transcript_returns_honest_outline_not_fake_scene_analysis():
    result = build_story_structure("Create a cinematic reel", [{"type": "video"}], "")
    assert result["mode"] == "outline_only"
    assert [beat["role"] for beat in result["beats"]] == ["hook", "context", "build", "payoff", "call_to_action"]
    assert all(not beat["evidence"] for beat in result["beats"])
    assert "not been visually interpreted" in result["notice"]

def test_story_structure_limits_transcript_to_six_beats():
    transcript = " ".join(f"Sentence {index}." for index in range(12))
    result = build_story_structure("Make a video", [], transcript)
    assert len(result["beats"]) == 6
    assert any("Import video or image" in note for note in result["notes"])
