# GitHub research behind this toolkit

Researched 2026-12-20. Concepts were adapted and rewritten; no code was
copied from AGPL or unlicensed sources.

## Agent skills studied

- **Melvynx/video-agent-skills** (MIT) — Shorts/Reels/TikTok pipeline,
  1-3 word captions with active-word highlight, hook from frame 0,
  -14 LUFS, MP4 + SRT + post text output.
- **iamaanahmad/agents-video-editing-skills** (MIT) — modular one-skill-
  per-capability layout and skill validation.
- **pycodebr/heditor** (MIT) — named creative styles per genre.
- **social-media-skills/video-editing-skill** (MIT) — approval cut list
  before rendering.
- **6missedcalls/video-editing-skill** (MIT) — atomic composable FFmpeg
  operations, Hormozi/minimal caption styles.
- **kmilo93sd/agent-video-editor** (MIT) — editorial judgment rules,
  pacing/hook rules, QC that rejects rule-breaking renders, CC0 assets.
- **sebetancurch/auto-caption** (MIT) — Whisper word timestamps to
  animated ASS karaoke captions.
- **remotion-dev/skills** and **zhuyansen/awesome-claude-video-skills** —
  reference only; no clear license, nothing copied.

## Open-source clipper projects studied

- **NaufalRizqullah/opensource-clipping** (MIT) — ASS karaoke subtitles,
  face-tracking auto-framing, BGM ducking, hook teaser.
- **fralapo/clippyme** (MIT) — five-axis viral scoring rubric
  (hook, emotional payoff, quotability, self-contained, density),
  sentence-boundary snapping, offline fallback ranking.
- **GrepCut/OpenClipper** (MIT) — scene-aware reframing for movie
  footage, vocal isolation, batch render queue.
- **JeremySNR/cutawan** (MIT) — caption style variety, provider-flexible
  AI so the tool is never locked to one API.
- **Anil-matcha/AI-Youtube-Shorts-Generator** (MIT) — highlight JSON
  format with score, hook, and reason; its paid API mode was rejected.
- **nmbrthirteen/podcli** (AGPL-3.0) — concept inspiration only
  (agent-native operation, anti-duplicate scoring); no code used.
- **ClipsAI/clipsai** (MIT, unmaintained) — offline topic segmentation
  concept.

## Library stack chosen

FFmpeg (render) + faster-whisper (word timestamps) + ASS/libass
(karaoke) + OpenCV YuNet/Haar (face focus) + PySceneDetect (scenes) +
Silero VAD (silence) + SQLite (ledger). MoviePy was rejected as the
render engine (too slow for batch) and Ultralytics YOLO as a core
dependency (AGPL-3.0). Details in [licenses.md](licenses.md).
