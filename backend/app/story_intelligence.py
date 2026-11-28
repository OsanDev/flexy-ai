"""Transcript-guided story structure suggestions for FLEXY AI.

This module organizes supplied transcript text into an editable narrative outline.
It never claims to understand footage pixels or infer unprovided events.
"""
from __future__ import annotations

import re
from typing import Any

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")
_CTA_TERMS = ("subscribe", "follow for more", "follow me", "follow us", "follow our", "comment", "share", "try it", "join us", "visit", "learn more")
_PAYOFF_TERMS = ("because", "therefore", "finally", "result", "discover", "realize", "solution", "lesson")
_CONTEXT_TERMS = ("today", "first", "before", "when", "started", "begin", "background", "story")

def _role_for(index: int, total: int, sentence: str) -> tuple[str, str]:
    text = sentence.casefold()
    if any(term in text for term in _CTA_TERMS):
        return "call_to_action", "Close with a clear next step for the audience."
    if index == 0:
        return "hook", "Open with the most compelling supplied line to earn attention."
    if any(term in text for term in _PAYOFF_TERMS) or index == total - 1:
        return "payoff", "Deliver the result, reveal, or key takeaway before the ending."
    if any(term in text for term in _CONTEXT_TERMS) or index == 1:
        return "context", "Give viewers the context they need to follow the story."
    return "build", "Develop the idea with the next useful detail or supporting moment."

def build_story_structure(instruction: str, assets: list[dict[str, Any]] | None = None, transcript: str = "", transcript_segments: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Return a bounded narrative outline based only on the brief and supplied transcript."""
    assets = assets or []
    timed = []
    for segment in (transcript_segments or [])[:5000]:
        if not isinstance(segment, dict):
            continue
        text = str(segment.get("text", "")).strip()
        try:
            start, end = float(segment.get("start")), float(segment.get("end"))
        except (TypeError, ValueError):
            continue
        if text and 0 <= start < end <= 86400:
            timed.append({"text": text[:240], "start": round(start, 3), "end": round(end, 3)})
    groups = []
    for segment in timed:
        if groups and segment["start"] - groups[-1]["end"] <= 1.25 and len(groups[-1]["text"]) + len(segment["text"]) < 420:
            groups[-1]["text"] += " " + segment["text"]
            groups[-1]["end"] = segment["end"]
        else:
            groups.append(dict(segment))
    ranges = groups[:6]
    sentences = [item["text"] for item in ranges] if ranges else [part.strip() for part in _SENTENCE_SPLIT.split(transcript.strip()) if part.strip()][:6]
    if sentences:
        beats = []
        for index, sentence in enumerate(sentences):
            role, purpose = _role_for(index, len(sentences), sentence)
            beat = {"id": f"beat-{index + 1}", "role": role, "title": role.replace("_", " ").title(),
                "purpose": purpose, "evidence": sentence[:240], "source": "supplied_transcript"}
            if ranges:
                beat["start"] = ranges[index]["start"]
                beat["end"] = ranges[index]["end"]
            beats.append(beat)
        mode = "transcript_timed" if ranges else "transcript_guided"
        notes = ["Story beats are organized from the supplied transcript, not from visual scene recognition."]
    else:
        beats = [
            {"id":"beat-1","role":"hook","title":"Hook","purpose":"Choose the strongest opening moment that makes the audience curious.","evidence":"","source":"creative_outline"},
            {"id":"beat-2","role":"context","title":"Context","purpose":"Establish who or what the story is about and why it matters.","evidence":"","source":"creative_outline"},
            {"id":"beat-3","role":"build","title":"Build","purpose":"Develop the central idea with the most relevant supporting moments.","evidence":"","source":"creative_outline"},
            {"id":"beat-4","role":"payoff","title":"Payoff","purpose":"Deliver the strongest result, reveal, or emotional takeaway.","evidence":"","source":"creative_outline"},
            {"id":"beat-5","role":"call_to_action","title":"Ending","purpose":"End cleanly; add a call to action only if it suits the creator goal.","evidence":"","source":"creative_outline"},
        ]
        mode = "outline_only"
        notes = ["Add or generate a transcript to make the story structure specific to spoken content."]
    visual_count = sum(1 for asset in assets if isinstance(asset, dict) and asset.get("type") in {"video", "image"})
    if visual_count == 0:
        notes.append("Import video or image assets to connect story beats to footage.")
    return {"mode": mode, "brief": instruction[:500], "visual_asset_count": visual_count, "beats": beats,
        "notes": notes, "notice": "Planning suggestions only. No footage has been visually interpreted and no timeline edits have been applied."}
