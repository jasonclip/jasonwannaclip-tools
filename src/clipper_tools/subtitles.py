from __future__ import annotations

import re
from dataclasses import dataclass

from .models import Transcript, Word

PROFANITY = {
    "fuck": "f***",
    "fucking": "f***ing",
    "shit": "s***",
    "bitch": "b****",
    "asshole": "a******",
}


@dataclass
class CaptionStyle:
    name: str = "hormozi"
    font: str = "Arial Black"
    font_size: int = 92
    primary: str = "&H00FFFFFF"      # white (ASS is &HAABBGGRR)
    highlight: str = "&H0000F7FF"    # yellow
    outline: str = "&H00000000"
    back: str = "&H64000000"
    outline_width: int = 7
    shadow: int = 2
    margin_v: int = 430
    words_per_event: int = 4
    uppercase: bool = True
    pop: bool = True
    border_style: int = 1  # 1=outline+shadow, 3=opaque box


STYLES: dict[str, CaptionStyle] = {
    "hormozi": CaptionStyle(),
    "clean": CaptionStyle(
        name="clean", font="Arial", font_size=72, highlight="&H0000D7FF",
        outline_width=5, margin_v=390, words_per_event=5, uppercase=False, pop=False,
    ),
    "neon": CaptionStyle(
        name="neon", font="Arial Black", font_size=96, highlight="&H00FF00FF",
        outline_width=8, margin_v=450, words_per_event=3,
    ),
    "boxed": CaptionStyle(
        name="boxed", font="Arial Black", font_size=78, highlight="&H0000F7FF",
        back="&H99000000", outline_width=10, shadow=0, margin_v=410,
        words_per_event=3, border_style=3,
    ),
    "highlight-box": CaptionStyle(
        name="highlight-box", font="Arial Black", font_size=84,
        highlight="&H00000000", primary="&H00FFFFFF", back="&H0000F7FF",
        outline_width=8, shadow=0, margin_v=420, words_per_event=3,
        border_style=3,
    ),
    "typewriter": CaptionStyle(
        name="typewriter", font="Courier New", font_size=68,
        highlight="&H0000F7FF", outline_width=5, margin_v=380,
        words_per_event=2, uppercase=False, pop=False,
    ),
    "lower-third": CaptionStyle(
        name="lower-third", font="Arial", font_size=58, highlight="&H0000D7FF",
        outline_width=4, margin_v=300, words_per_event=6, uppercase=False,
        pop=False,
    ),
    "minimal": CaptionStyle(
        name="minimal", font="Arial", font_size=60, highlight="&H00FFFFFF",
        outline_width=4, margin_v=330, words_per_event=6, uppercase=False, pop=False,
    ),
}


def ass_time(seconds: float) -> str:
    seconds = max(0.0, seconds)
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = seconds % 60
    return f"{hours}:{minutes:02d}:{secs:05.2f}"


def clean_word(text: str, mask_profanity: bool = False) -> str:
    text = text.strip()
    if mask_profanity:
        lowered = re.sub(r"[^a-z']", "", text.lower())
        if lowered in PROFANITY:
            text = PROFANITY[lowered]
    return text.replace("{", "(").replace("}", ")")


def chunk_words(words: list[Word], size: int, max_gap: float = 0.65) -> list[list[Word]]:
    chunks: list[list[Word]] = []
    current: list[Word] = []
    for word in words:
        if not word.text.strip():
            continue
        gap = word.start - current[-1].end if current else 0.0
        sentence_end = current and current[-1].text.rstrip().endswith((".", "!", "?", "…"))
        if current and (len(current) >= size or gap > max_gap or sentence_end):
            chunks.append(current)
            current = []
        current.append(word)
    if current:
        chunks.append(current)
    return chunks


def _event_text(chunk: list[Word], style: CaptionStyle, mask_profanity: bool,
                accent: set[str] | None = None) -> str:
    parts: list[str] = []
    for word in chunk:
        text = clean_word(word.text, mask_profanity)
        if style.uppercase:
            text = text.upper()
        duration_cs = max(8, int(round((word.end - word.start) * 100)))
        # \kf sweeps the highlight colour across the word as it is spoken.
        pop = r"\fscx112\fscy112\t(0,90,\fscx100\fscy100)" if style.pop else ""
        # Sparse accent: 1-2 emotional keywords per line in gold, larger.
        if accent and re.sub(r"[^a-z']", "", text.lower()) in accent:
            pop += r"\1c&H0000D7FF&\fscx118\fscy118"
        parts.append(rf"{{\kf{duration_cs}{pop}}}{text}")
    return " ".join(parts)


def transcript_to_ass(
    transcript: Transcript,
    style_name: str = "hormozi",
    *,
    hook: str | None = None,
    hook_seconds: float = 3.0,
    clip_start: float = 0.0,
    mask_profanity: bool = False,
    accent_words: list[str] | None = None,
    width: int = 1080,
    height: int = 1920,
    margin_v: int | None = None,
    face_y: float | None = None,
    face_h: float = 0.25,
) -> str:
    """Build a word-by-word karaoke ASS subtitle file for a 9:16 clip.

    ``clip_start`` shifts transcript timestamps so the clip starts at zero.
    """
    style = STYLES.get(style_name, STYLES["hormozi"])
    if margin_v is None and face_y is not None:
        margin_v = caption_margin_v(face_y, face_h, height=height,
                                    default=style.margin_v)
    effective_margin = style.margin_v if margin_v is None else margin_v
    words = [
        Word(w.text, max(0.0, w.start - clip_start), max(0.0, w.end - clip_start), w.probability)
        for w in transcript.words
        if w.end > clip_start
    ]
    if not words:
        # Fall back to segment-level timing, splitting words evenly.
        for segment in transcript.segments:
            tokens = segment.text.split()
            if not tokens:
                continue
            span = max(0.1, segment.end - segment.start) / len(tokens)
            for index, token in enumerate(tokens):
                start = segment.start + index * span - clip_start
                words.append(Word(token, max(0.0, start), max(0.0, start + span)))

    header = f"""[Script Info]
Title: Jasonwannaclip captions
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,{style.font},{style.font_size},{style.highlight},{style.primary},{style.outline},{style.back},-1,0,0,0,100,100,0,0,{style.border_style},{style.outline_width},{style.shadow},2,70,70,{effective_margin},1
Style: Hook,{style.font},104,&H0000F7FF,&H00FFFFFF,&H00000000,&H96000000,-1,0,0,0,100,100,0,0,3,6,0,8,80,80,250,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    if hook:
        hook_text = clean_word(hook, mask_profanity).upper().replace("\n", r"\N")
        lines.append(
            rf"Dialogue: 1,{ass_time(0)},{ass_time(hook_seconds)},Hook,,0,0,0,,"
            rf"{{\fad(120,180)\fscx90\fscy90\t(0,160,\fscx100\fscy100)}}{hook_text}"
        )
    for chunk in chunk_words(words, style.words_per_event):
        start = chunk[0].start
        end = max(chunk[-1].end + 0.12, start + 0.35)
        lines.append(
            f"Dialogue: 0,{ass_time(start)},{ass_time(end)},Caption,,0,0,0,,"
            + _event_text(chunk, style, mask_profanity,
                          {w.lower() for w in (accent_words or [])})
        )
    return "\n".join(lines) + "\n"


def transcript_to_srt(transcript: Transcript, clip_start: float = 0.0) -> str:
    def srt_time(seconds: float) -> str:
        seconds = max(0.0, seconds)
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        millis = int(round((seconds - int(seconds)) * 1000))
        return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"

    blocks = []
    for index, segment in enumerate(transcript.segments, 1):
        blocks.append(
            f"{index}\n{srt_time(segment.start - clip_start)} --> "
            f"{srt_time(segment.end - clip_start)}\n{segment.text}\n"
        )
    return "\n".join(blocks)


def caption_margin_v(face_y: float, face_h: float = 0.25, *,
                     height: int = 1920, default: int = 430) -> int:
    """Face-aware caption MarginV (alignment 2 = from bottom).

    Default caption baseline sits ~430px from the bottom. If the face
    occupies that band, move captions above the face (larger MarginV),
    clamped so they stay below the top safe zone and above platform UI.
    If the face is high, captions can sit a little lower (more frame).
    """
    face_top = (face_y - face_h / 2) * height
    face_bottom = (face_y + face_h / 2) * height
    caption_top = height - default - 180  # approx two-line caption block
    if face_bottom <= caption_top:
        return default
    # Place caption block bottom 60px above the face top.
    margin = int(height - (face_top - 60))
    return max(default, min(margin, height - 320))
