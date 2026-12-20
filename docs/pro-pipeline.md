# Professional Finishing Pipeline

Order of operations for every clip:

1. `clipper doctor` — confirm FFmpeg filters exist on this machine.
2. `clipper pack transcript.json` — agent reasons over packed phrases,
   silence gaps marked as candidate cut points.
3. Story/highlight selection; contiguous segment for movie/TV.
4. Captions: phrase chunks, sparse gold accent keywords
   (`--accent "secret,never"`), hook <= 6 words, never restating dialogue.
5. Render with finishing: `--grade`, `--lut`, `--grain`,
   `--audio-chain`, easing punch-in zoom, BGM sidechain ducking.
6. Join title/end card with `clipper join --transition fade`.
7. Beat-snap montage cuts with `clipper beats` when music-driven.
8. `clipper qc --pro --contact-sheet` delivery gate; fix and re-measure.
9. Receipt + ledger entry before posting/submitting.

Reference quality remains the approved Cloud Girl v3 guideline cut:
story essence, contiguous segment, subtle expensive finishing.
