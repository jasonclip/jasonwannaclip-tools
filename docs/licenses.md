# License notes

This repo's own code is MIT.

| Component | License | Notes |
|---|---|---|
| FFmpeg | LGPL-2.1+, GPL if built with libx264/libx265 | Install separately; do not bundle a GPL build into a closed installer without meeting GPL obligations. |
| faster-whisper | MIT | Whisper model weights are MIT. |
| WhisperX | BSD-2-Clause | Alignment/diarization models have their own terms; pyannote models are gated. |
| pysubs2 | MIT | Optional subtitle helper. |
| OpenCV | Apache-2.0 | YuNet weights are MIT. |
| PySceneDetect | BSD-3-Clause | Scene detection extra. |
| Silero VAD | MIT | Voice activity extra. |
| yt-dlp | Unlicense source, GPLv3+ binary | Not a dependency. Downloading never grants footage rights. |

Avoided as core dependencies:

- **Ultralytics YOLO** — AGPL-3.0 or enterprise license.
- **InsightFace pretrained weights** — non-commercial restrictions.
- **podcli code** — AGPL-3.0; concepts only.
- **Remotion skills content** — no clear license in the skills repo;
  Remotion framework has its own license. Reference only.

Always check separately: library code, model weights, fonts, music,
SFX, stickers, and footage. Campaign permission covers only that
campaign's material within its rules.

Round-2 additions:

| Component | License | Notes |
|---|---|---|
| librosa (optional `beat` extra) | ISC | Beat/onset cross-check only. |
| RNNoise / arnndn models | BSD-3-Clause | Model file not bundled; user supplies. |
| DeepFilterNet (external, optional) | MIT or Apache-2.0 | Speech denoise upgrade path. |
| MediaPipe (future tracking extra) | Apache-2.0 | Not yet a dependency. |
| .cube LUT files | Per-file | Assets, not code; record provenance per LUT. |

Avoided: Demucs pretrained weights (scientific use only, code MIT),
tscaps templates (AGPL-3.0), agentshot code (GPL-3.0), HyperFrames /
kinocut code copied into MIT core (Apache-2.0; concepts reimplemented).
