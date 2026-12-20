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

## Round 2 (2026-12-20, professional finishing)

New candidates studied; concepts reimplemented, no code copied.
Full report: workspace/clipper-work/research-2026-12-20/part1-repo-skills.md

- **heygen-com/hyperframes** (Apache-2.0) — HTML->MP4 motion graphics,
  registry blocks, reverse-any-video beat map. Optional module only.
- **browser-use/video-use** (MIT) — packed transcript, timeline view,
  EDL, self-eval at cut boundaries, 30ms splice fades. Adopted: pack.
- **kajisho5/ffmpeg-skill** (MIT) — typed tools, probe->edit->verify,
  doctor capability check. Adopted: doctor + structured QC returns.
- **KyaniteLabs/kinocut** (Apache-2.0) — video receipt, quality gates.
- **haidrrrry/claude-remotion-skill** (MIT) — motion rules: easing not
  linear, layered grade+grain+vignette. Adopted: smoothstep zoom.
- **MakeMyClip/editor** (MIT) — J/L-cuts, hook title, punch presets.
- **andriidrok1/autobroll** (MIT) — phrase-aware captions, sparse
  accent words, face-aware caption Y. Adopted: --accent.
- **WyattBlue/auto-editor** (Unlicense) — silence labels + margin.
  Adopted: `clipper tighten`.
- **MarioRodrigues10/shorts**, **Domica/CapRust**,
  **aniruddhaadak80/OpenCaptions**, **xniperbuilds/ripclips** (all MIT)
  — caption style variety, LUT import, RNNoise denoise, face reframe.
- **tomastimelock/color-fx** (MIT, archived), **Lumonopolis/lut-match**
  (MIT) — film-stock grades as LUTs, skin-protected .cube fitting.
  Adopted: grade presets + validated tetrahedral LUT application.
- **librosa** (ISC) — beat/onset reference; stdlib detector shipped,
  librosa as optional `beat` extra. **CPJKU/beat_this** (MIT) noted.
- **xiph/rnnoise** (BSD-3), **Rikorose/DeepFilterNet** (MIT/Apache),
  Resemble Enhance (Apache-2.0) — denoise ladder beyond afftdn.
- **MediaPipe** (Apache-2.0) — future subject tracking; smooth crop
  path shipped now so tracking output will not jitter.
- Concept only: **francozanardi/tscaps** (AGPL-3.0),
  **hormuz-labs/agentshot** (GPL-3.0),
  **synthixx/motion-graphics-master-skill** (license ambiguous),
  **adefossez/demucs** weights (scientific use only).
