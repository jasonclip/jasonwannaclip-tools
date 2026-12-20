from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class Word:
    text: str
    start: float
    end: float
    probability: float | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Word":
        return cls(
            text=str(data.get("text") or data.get("word") or "").strip(),
            start=float(data["start"]),
            end=float(data["end"]),
            probability=data.get("probability"),
        )


@dataclass
class Segment:
    text: str
    start: float
    end: float
    words: list[Word] = field(default_factory=list)
    speaker: str | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Segment":
        return cls(
            text=str(data.get("text", "")).strip(),
            start=float(data["start"]),
            end=float(data["end"]),
            words=[Word.from_dict(w) for w in data.get("words", [])],
            speaker=data.get("speaker"),
        )


@dataclass
class Transcript:
    language: str = "en"
    segments: list[Segment] = field(default_factory=list)
    source: str | None = None

    @property
    def words(self) -> list[Word]:
        return [word for segment in self.segments for word in segment.words]

    @property
    def text(self) -> str:
        return " ".join(segment.text for segment in self.segments).strip()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Transcript":
        # Accept faster-whisper style, WhisperX style, and our own format.
        raw_segments = data.get("segments", [])
        return cls(
            language=str(data.get("language", "en")),
            segments=[Segment.from_dict(s) for s in raw_segments],
            source=data.get("source"),
        )


@dataclass
class ClipCandidate:
    start: float
    end: float
    hook: str
    text: str
    scores: dict[str, float]
    total_score: float
    reason: str

    @property
    def duration(self) -> float:
        return round(self.end - self.start, 3)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["duration"] = self.duration
        return data
