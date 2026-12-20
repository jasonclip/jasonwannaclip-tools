# Color Grade (Pro)

- `clipper grades` lists presets. Render: `--grade teal-orange`,
  `--lut look.cube`, `--grain 6`.
- Order is non-commutative: balance -> creative look -> grain ->
  sharpen (CAS) -> captions -> fade. Captions are never graded.
- .cube LUTs are validated (LUT_3D_SIZE rows) and applied with
  tetrahedral interpolation; trilinear bands on hue transitions.
- Preset choice: teal-orange trailer, warm-film family/animation,
  cool-noir thriller, vivid-social comedy, soft-pastel emotional,
  bleach-bypass gritty, mono-noir B&W, clean-709 guideline-safe.
- Grain: coarse temporal only (`--grain 4-8`). Fine grain is erased by
  platform re-encode and inflates bitrate 50-120%.
- Campaign guideline clips: clean-709 or no grade unless brief allows
  creative edits. Never stack two looks.
- LUT files are assets with their own license; record provenance.
