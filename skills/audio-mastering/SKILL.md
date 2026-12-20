# Audio Mastering (Pro)

- Chains (`--audio-chain`): dialogue (highpass 70Hz, afftdn, de-ess,
  3:1 compression), trailer (keep lows, glue, limiter), clean-voice
  (stronger denoise at 85% mix so speech does not go robotic).
- Chain runs BEFORE two-pass loudnorm to -14 LUFS / -1 dBTP.
- BGM ducking via sidechaincompress; music is a bed, not a competitor.
- Verify with `clipper qc --pro`: integrated -18..-12 LUFS band,
  true peak <= -1 dBTP, no silent segment >= 1s.
- RNNoise (BSD-3) via FFmpeg `arnndn` needs a .rnnn model file;
  DeepFilterNet (MIT) / Resemble Enhance (Apache-2.0) are optional
  external upgrades. Demucs code is MIT but weights are
  scientific-use only: do not ship stem separation commercially.
- Campaigns banning added music/SFX: no BGM, no whoosh, period.
