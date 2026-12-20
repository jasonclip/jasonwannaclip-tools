# Transitions and Beat Sync

- `clipper join a.mp4 b.mp4 --transition fade --duration 0.5`
  (xfade + acrossfade, inputs normalized to same size/fps/timebase).
- Curated transitions only: fade, fadeblack, fadewhite, dissolve,
  smoothleft/right/up, slideleft, zoomin, hblur, fadegrays.
  Pixelize/slice/wind read amateur on movie footage.
- Story clips: contiguous segment first; transitions only at title /
  end card. Never transition to hide a rough cut.
- `clipper beats music.mp3` -> BPM, beat grid, onsets. Snap cut and
  zoom points to beats (max shift 0.25s); pulse zoom on downbeats
  only for montage, never on dialogue story beats.
- Easing is smoothstep, never linear, for punch-in zoom and entrances.
- 30ms audio fade at every splice to kill pops.
