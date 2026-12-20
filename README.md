# Jasonwannaclip Tools

A powerful, self-owned clipper toolkit for YouTube Shorts, TikTok, and
Instagram Reels — built for entertainment/movie-TV clipping campaigns
targeting a US audience. Clone it anywhere, run it anywhere: Windows,
macOS, or Linux. No subscription, no watermark, no lock-in.

## What it does

- **Transcribe** footage with word-level timestamps (faster-whisper).
- **Find highlights** with a transparent five-axis score: hook, emotional
  payoff, quotability, self-contained story, density. Edges snap to
  sentence boundaries.
- **Karaoke captions** in ASS format with active-word highlight, pop
  animation, hook overlay, and four built-in styles.
- **Smart reframe** to 1080x1920: YuNet face detection (MIT model,
  downloaded on demand with SHA-256 check, Haar fallback), face-focus
  crop, cinematic blur-fill,
  letterbox, or split-screen.
- **Effects**: slow punch-in zoom, color pop, speed control, background
  music ducked under dialogue, watermark, fades, sharpening.
- **Audio**: two-pass loudness normalization to -14 LUFS, silence
  detection.
- **QC gate** before posting: aspect, resolution, duration, audio, fps.
- **Campaign ledger**: campaigns, clips, permission basis, verified views,
  estimated earnings, payout tracking (SQLite).
- **Warm-up log** with feed-test results per account.
- **Web dashboard** on `http://127.0.0.1:8765/`.
- **Story-arc planning** (`clipper story`): one contiguous segment,
  premise -> turn -> payoff, hook/story overlays, no internal cuts.
  See `docs/editing-playbook.md`.
- **Cinematic trailer preset** (`--preset cinematic-trailer`): clean,
  emotional, music-driven trailer feel, not maximal effects.
- **Pro finishing** (`clipper grades`): 8 color-grade presets, validated
  .cube LUTs (tetrahedral), coarse film grain, 3 audio mastering chains,
  smoothstep-easing punch-in zoom, CAS sharpening.
- **Transitions + beat sync**: `clipper join` xfade/acrossfade with a
  curated transition set; `clipper beats` BPM/beat-grid/onsets with no
  extra dependency.
- **Delivery QC** (`clipper qc --pro`): black/freeze/silence detection,
  EBU R128 loudness + true peak, first-frame poster luma, contact sheet.
  `clipper doctor` checks FFmpeg capabilities; `clipper pack` compacts a
  transcript for agent reasoning.
- **Caption styles**: hormozi, clean, neon, minimal, boxed,
  highlight-box, typewriter, lower-third, plus sparse gold accent words.
- **Pro finishing v0.2.0**: 8 grade presets, .cube LUT, film grain,
  audio mastering chains, HDR tonemap, curated transitions, beat
  detection, dead-air tighten, delivery QC (`clipper qc --pro`).
- **Playbooks**: `docs/editing-craft-playbook.md` (hook, pacing,
  composition, typography, color, sound) and
  `docs/algorithm-strategy.md` (TikTok/Shorts ranking, US geography,
  hashtags, caption, SEO, clipper campaign strategy).
- **Agent skills** in `skills/` so an AI assistant can operate the whole
  pipeline with the same rules.

## Quick start

Requirements: Python 3.11+ and FFmpeg on PATH.

```bash
git clone https://github.com/jasonclip/jasonwannaclip-tools.git
cd jasonwannaclip-tools
python -m venv .venv
# Windows: .venv\Scripts\activate   |   macOS/Linux: source .venv/bin/activate
pip install -e ".[all]"
```

Full pipeline — transcribe, rank highlights, caption, render top 3 clips:

```bash
clipper make campaign-footage.mp4 --out-dir output --limit 3 --style hormozi
```

Step by step:

```bash
clipper transcribe footage.mp4 --model small
clipper highlights footage.transcript.json --min 15 --max 45
clipper story footage.transcript.json --target 43 --keywords "hero,fly,world"
clipper captions footage.transcript.json --hook "Nobody noticed this scene" --start 42 --out clip.ass
clipper render footage.mp4 --out clip.mp4 --start 42 --end 78 --subtitles clip.ass --auto-focus --zoom 1.12
clipper render footage.mp4 --out clip.mp4 --start 42 --end 78 --grade warm-film --audio-chain dialogue --grain 6
clipper join clip.mp4 endcard.mp4 --out final.mp4 --transition fade
clipper join a.mp4 b.mp4 --out j.mp4 --duration 0.2 --jl-cut 0.8   # J-cut
clipper join a.mp4 b.mp4 --out l.mp4 --duration 0.2 --jl-cut -0.8  # L-cut
clipper focus footage.mp4 --engine auto   # YuNet box x/y/w/h
clipper captions t.json --video footage.mp4 --out c.ass  # face-aware Y
clipper beats music.mp3
clipper qc final.mp4 --platform tiktok --pro --contact-sheet sheet.jpg
clipper doctor
clipper serve            # dashboard at http://127.0.0.1:8765/
```

## Architecture

FFmpeg is the render engine. Python coordinates everything and stays
dependency-free at the core; heavy ML pieces are optional extras:

| Extra | Adds |
|---|---|
| `transcribe` | faster-whisper word timestamps |
| `transcribe-pro` | WhisperX forced alignment + diarization |
| `vision` | OpenCV face-focus detection |
| `scenes` | PySceneDetect scene boundaries |
| `vad` | Silero voice-activity detection |
| `all` | transcribe + vision + scenes + subtitle helpers |

Design choices and the GitHub research behind them are documented in
[docs/research.md](docs/research.md). License notes for every component
are in [docs/licenses.md](docs/licenses.md).

## Rules this tool enforces

- Only clip footage a campaign brief authorizes; record the permission.
- Warm accounts up before posting; pass the feed test first.
- Human approval before joining campaigns, connecting accounts, spending,
  or posting.
- Earnings are estimates until the marketplace confirms them.

## License

MIT. See [LICENSE](LICENSE) and [NOTICE](NOTICE) for adapted concepts.
FFmpeg itself is LGPL/GPL depending on build; install it separately
rather than bundling it.
