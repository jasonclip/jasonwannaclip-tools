# Audio and QC

## Audio

- Loudness target: -14 LUFS integrated, -1 dBTP true peak (two-pass
  `loudnorm` by default in `clipper render`).
- `clipper silence clip.mp4` lists dead air; trim long pauses but keep
  80-200 ms padding so words are not clipped.
- Duck background music under dialogue instead of lowering everything.

## QC gate

Run `clipper qc clip.mp4 --platform shorts` before posting. It checks:

- 9:16 aspect and at least 720p width
- Duration within platform and campaign limits
- Audio track present
- Frame rate at least 24 fps

Also verify by eye: first frame, hook text, caption spelling, crop,
safe zones, title, hashtags, campaign credit, and disclosure.
A clip that fails QC does not get posted.
