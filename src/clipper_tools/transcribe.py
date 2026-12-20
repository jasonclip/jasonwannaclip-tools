from __future__ import annotations

import json
from pathlib import Path

from .media import extract_audio
from .models import Segment, Transcript, Word


def transcribe(
    source: str | Path,
    *,
    model: str = "small",
    language: str = "en",
    device: str = "auto",
    compute_type: str | None = None,
    beam_size: int = 5,
) -> Transcript:
    """Transcribe with faster-whisper and word-level timestamps.

    Requires the optional dependency: ``pip install -e .[transcribe]``.
    Models download once into the local Hugging Face cache; nothing is
    bundled into the repo.
    """
    try:
        from faster_whisper import WhisperModel
    except ImportError as error:
        raise RuntimeError(
            "faster-whisper is not installed. Run: pip install -e \".[transcribe]\""
        ) from error

    source = Path(source)
    audio = source
    if source.suffix.lower() not in {".wav", ".mp3", ".m4a", ".flac", ".ogg"}:
        audio = extract_audio(source, Path(".cache") / f"{source.stem}.16k.wav")

    if compute_type is None:
        compute_type = "float16" if device == "cuda" else "int8"
    whisper = WhisperModel(model, device=device, compute_type=compute_type)
    segments, info = whisper.transcribe(
        str(audio),
        language=language,
        beam_size=beam_size,
        word_timestamps=True,
        vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 350},
    )
    result_segments: list[Segment] = []
    for segment in segments:
        words = [
            Word(
                text=word.word.strip(),
                start=round(word.start, 3),
                end=round(word.end, 3),
                probability=round(word.probability, 4) if word.probability else None,
            )
            for word in (segment.words or [])
        ]
        result_segments.append(
            Segment(
                text=segment.text.strip(),
                start=round(segment.start, 3),
                end=round(segment.end, 3),
                words=words,
            )
        )
    return Transcript(
        language=getattr(info, "language", language) or language,
        segments=result_segments,
        source=str(source),
    )


def save_transcript(transcript: Transcript, path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(transcript.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def load_transcript(path: str | Path) -> Transcript:
    return Transcript.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))
