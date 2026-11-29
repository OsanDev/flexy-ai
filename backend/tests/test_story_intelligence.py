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
    assert "No footage has been visually interpreted" in result["notice"]

def test_story_structure_limits_transcript_to_six_beats():
    transcript = " ".join(f"Sentence {index}." for index in range(12))
    result = build_story_structure("Make a video", [], transcript)
    assert len(result["beats"]) == 6
    assert any("Import video or image" in note for note in result["notes"])

def test_transcript_segments_preserve_timestamps_for_timeline_alignment():
    result = build_story_structure("Build a story", [], "We began. Then we learned.", [
        {"start": 0.2, "end": 1.1, "text": "We began."},
        {"start": 1.2, "end": 2.4, "text": "Then we learned."},
    ])
    assert result["mode"] == "transcript_timed"
    assert result["beats"][0]["start"] == 0.2
    assert result["beats"][0]["end"] == 2.4
    assert result["beats"][0]["evidence"] == "We began. Then we learned."

def test_invalid_transcript_timestamps_are_not_used():
    result = build_story_structure("Build a story", [], "A beginning.", [
        {"start": -1, "end": 2, "text": "invalid"},
    ])
    assert result["mode"] == "transcript_guided"
    assert "start" not in result["beats"][0]

def test_call_to_action_sentence_is_not_mislabelled_as_hook():
    result = build_story_structure("Build a story", [], "Follow for more. The end is here.")
    assert result["beats"][0]["role"] == "call_to_action"