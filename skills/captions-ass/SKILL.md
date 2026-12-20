# Captions (ASS Karaoke)

Word-by-word animated captions burned in with FFmpeg/libass.

## Pipeline

1. `clipper transcribe` produces word-level timestamps (faster-whisper).
2. `clipper captions transcript.json --style hormozi --hook "..." --out clip.ass`
   builds an ASS file with karaoke sweep, active-word highlight, and pop.
3. `clipper render --subtitles clip.ass` burns it into the video.

## Styles

- `hormozi` — big uppercase, yellow active word, 4 words per event.
- `clean` — sentence case, calmer, 5 words per event.
- `neon` — magenta highlight, 3 words per event, high energy.
- `minimal` — small and quiet for cinematic footage.

## Rules

- 2-5 words per event; never a full sentence on screen.
- Verify names, numbers, and timing by eye before posting.
- Use `--mask-profanity` when the campaign or platform requires it.
- Fonts must be open-licensed (SIL OFL) if bundled; system fonts are fine
  for local renders.
