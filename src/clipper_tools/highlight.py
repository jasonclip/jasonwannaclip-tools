from __future__ import annotations

import re

from .models import ClipCandidate, Segment, Transcript

HOOK_WORDS = {
    "wait", "secret", "never", "always", "nobody", "everyone", "impossible",
    "truth", "lying", "betrayed", "killed", "dead", "alive", "remember",
    "listen", "look", "stop", "run", "danger", "love", "hate", "sorry",
    "promise", "finally", "suddenly", "actually", "really", "why", "how",
}
EMOTION_WORDS = {
    "love", "hate", "afraid", "scared", "angry", "cry", "tears", "happy",
    "hurt", "pain", "sorry", "please", "help", "dream", "hope", "fear",
    "beautiful", "terrible", "amazing", "shocked", "surprise",
}
PAYOFF_WORDS = {
    "because", "so", "then", "finally", "turns", "revealed", "realized",
    "decided", "chose", "won", "lost", "found", "truth", "answer",
}


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z']+", text.lower())


def _score_window(segments: list[Segment], keywords: set[str]) -> dict[str, float]:
    text = " ".join(segment.text for segment in segments)
    tokens = _tokens(text)
    token_set = set(tokens)
    duration = max(1.0, segments[-1].end - segments[0].start)
    first = segments[0].text

    hook = 0.25
    if "?" in first or "!" in first:
        hook += 0.25
    hook += min(0.3, 0.1 * len(token_set & HOOK_WORDS))
    if len(_tokens(first)) <= 9:
        hook += 0.1
    if any(char.isdigit() for char in first):
        hook += 0.1

    emotion = min(1.0, 0.2 + 0.16 * len(token_set & EMOTION_WORDS) + 0.08 * text.count("!"))
    quotability = 0.3
    if 18 <= len(tokens) <= 70:
        quotability += 0.3
    if any(len(_tokens(segment.text)) <= 8 for segment in segments):
        quotability += 0.2
    if token_set & keywords:
        quotability += 0.2

    payoff = min(1.0, 0.25 + 0.15 * len(token_set & PAYOFF_WORDS))
    if segments[-1].text.rstrip().endswith((".", "!", "?")):
        payoff += 0.15

    density = min(1.0, (len(tokens) / duration) / 3.2)  # ~3.2 words/sec is dense
    return {
        "hook": round(min(1.0, hook), 3),
        "emotional_payoff": round(min(1.0, emotion), 3),
        "quotability": round(min(1.0, quotability), 3),
        "self_contained": round(min(1.0, payoff), 3),
        "density": round(density, 3),
    }


def find_candidates(
    transcript: Transcript,
    *,
    min_seconds: float = 15.0,
    max_seconds: float = 45.0,
    limit: int = 10,
    keywords: list[str] | None = None,
) -> list[ClipCandidate]:
    """Rank clip windows with a transparent five-axis heuristic.

    Edges snap to segment (sentence) boundaries so clips never start or end
    mid-sentence. This is the offline fallback; an LLM can re-rank the same
    candidates later without changing the output format.
    """
    keyword_set = {word.lower() for word in (keywords or [])}
    segments = [s for s in transcript.segments if s.text.strip()]
    candidates: list[ClipCandidate] = []
    for start_index, first in enumerate(segments):
        window: list[Segment] = []
        for segment in segments[start_index:]:
            if segment.end - first.start > max_seconds and window:
                break
            window.append(segment)
            duration = window[-1].end - window[0].start
            if duration < min_seconds:
                continue
            scores = _score_window(window, keyword_set)
            total = round(
                0.30 * scores["hook"]
                + 0.25 * scores["emotional_payoff"]
                + 0.20 * scores["quotability"]
                + 0.15 * scores["self_contained"]
                + 0.10 * scores["density"],
                4,
            )
            text = " ".join(s.text for s in window).strip()
            hook = window[0].text.strip()
            if len(hook) > 64:
                hook = hook[:61].rsplit(" ", 1)[0] + "…"
            candidates.append(
                ClipCandidate(
                    start=round(window[0].start, 3),
                    end=round(window[-1].end, 3),
                    hook=hook,
                    text=text,
                    scores=scores,
                    total_score=total,
                    reason=(
                        f"hook {scores['hook']:.2f}, emotion {scores['emotional_payoff']:.2f}, "
                        f"quotability {scores['quotability']:.2f}, payoff {scores['self_contained']:.2f}"
                    ),
                )
            )
    candidates.sort(key=lambda c: c.total_score, reverse=True)
    selected: list[ClipCandidate] = []
    for candidate in candidates:
        overlaps = any(
            candidate.start < chosen.end and chosen.start < candidate.end
            for chosen in selected
        )
        if not overlaps:
            selected.append(candidate)
        if len(selected) >= limit:
            break
    return selected
