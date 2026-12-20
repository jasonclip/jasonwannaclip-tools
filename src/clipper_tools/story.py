"""Story-arc planning: one contiguous segment, context intact.

Lesson from the Cloud Girl test clips (2026-12-20): stitching chunks at
dialogue timestamps makes rough, awkward cuts and chops context. The
approved cut was one continuous story segment with hook/story labels as
overlays and a gentle fade to the title/end card. This planner therefore
selects ONE contiguous window and describes its beats; it never proposes
internal cuts.
"""
from __future__ import annotations

from .models import Transcript


def plan_story(transcript: Transcript, target_seconds: float = 43.0,
               keywords: list[str] | None = None) -> dict:
    keywords = [k.lower() for k in (keywords or [])]
    segments = transcript.segments
    if not segments:
        raise ValueError("transcript has no segments")
    best = None
    for i, seg in enumerate(segments):
        start = max(0.0, seg.start - 1.0)  # breathing room before first line
        end = start + target_seconds
        window = [s for s in segments if s.end > start and s.start < end]
        text = " ".join(s.text for s in window).lower()
        words = len(text.split())
        kw = sum(text.count(k) for k in keywords)
        # Prefer dense dialogue + keyword hits; penalize long dead gaps.
        gaps = sum(max(0.0, window[j + 1].start - window[j].end - 2.5)
                   for j in range(len(window) - 1))
        score = words + 25 * kw - 8 * gaps
        if best is None or score > best[0]:
            best = (score, start, end, window)
    _, start, end, window = best
    # Snap end to a sentence boundary near the target so context is not cut.
    for seg in window:
        if seg.end >= end - 3 and seg.text.rstrip().endswith((".", "!", "?")):
            end = min(seg.end + 0.8, end + 3)
            break
    duration = end - start
    beats = []
    labels = ["HOOK: state the premise in one line",
              "TURN: what changes / what is at stake",
              "PAYOFF: mission, emotion, or punchline"]
    for n in range(3):
        b_start = start + duration * n / 3
        b_end = start + duration * (n + 1) / 3
        text = " ".join(s.text for s in window if s.end > b_start and s.start < b_end)
        beats.append({"beat": n + 1, "label": labels[n],
                      "start": round(b_start, 2), "end": round(b_end, 2),
                      "overlay_at": round(b_start - start + 0.3, 2),
                      "dialogue": text.strip()})
    return {
        "mode": "contiguous-story-segment",
        "start": round(start, 2), "end": round(end, 2),
        "duration": round(duration, 2),
        "internal_cuts": 0,
        "beats": beats,
        "rules": [
            "Let the first beat run its full 12-13s until context is complete.",
            "Hook/story labels are overlays, never a reason to cut.",
            "Only transition is a gentle fade to title/end card.",
            "Keep logos, titles, release dates and end card intact.",
            "Guideline version: no added music/SFX unless the brief allows it.",
            "Cinematic = trailer feel: clean, emotional, music-driven, "
            "subtle grade/vignette/letterbox, slow-fading elegant text. "
            "Not maximal effects.",
        ],
    }
