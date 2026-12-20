"""Professional finishing: grades, LUTs, audio chains, transitions,
beat detection, pro QC, and smooth crop paths.

Design notes (researched 2026-12-20, see docs/research.md):
- Grade order is non-commutative: balance -> creative look -> grain ->
  sharpen -> captions -> fade. Captions must never be graded.
- A .cube LUT needs tetrahedral interpolation or gradients band.
- Fine per-pixel grain is erased by platform re-encode and inflates
  bitrate; grain here is coarse and temporal, and off by default.
- Delivery QC measures the encoded file, not the timeline: black,
  freeze, silence, EBU R128 loudness/true-peak, first-frame luma.
- Beat detection is dependency-free (energy onsets + autocorrelation);
  librosa (ISC) is an optional upgrade, see pyproject ``beat`` extra.
"""
from __future__ import annotations

import array
import math
import re
import subprocess
import tempfile
import wave
from pathlib import Path

from .media import probe, require_binary, run, silence_ranges

# ---------------------------------------------------------------- grades
# Each grade is a list of FFmpeg filters applied in order, before captions.
GRADES: dict[str, dict] = {
    "teal-orange": {
        "use": "Blockbuster trailer look; skin stays warm, shadows go teal.",
        "filters": [
            "colorbalance=rs=-0.12:gs=0.02:bs=0.14:rm=0.04:bm=-0.04:rh=0.10:bh=-0.12",
            "eq=contrast=1.08:saturation=1.12",
            "vibrance=intensity=0.18",
        ],
    },
    "warm-film": {
        "use": "Nostalgic family/animation warmth, lifted blacks, soft roll-off.",
        "filters": [
            "curves=all='0/0.03 0.25/0.27 0.75/0.74 1/0.97'",
            "colorbalance=rs=0.06:bs=-0.07:rh=0.04:bh=-0.04",
            "eq=saturation=1.06:contrast=1.02",
        ],
    },
    "cool-noir": {
        "use": "Thriller/mystery: cool shadows, desaturated, hard contrast.",
        "filters": [
            "colorbalance=rs=-0.06:bs=0.10:rh=-0.03:bh=0.05",
            "eq=contrast=1.14:saturation=0.72:brightness=-0.01",
        ],
    },
    "vivid-social": {
        "use": "Feed-stopping punch for bright comedy/family clips.",
        "filters": ["vibrance=intensity=0.35", "eq=contrast=1.07:saturation=1.10"],
    },
    "soft-pastel": {
        "use": "Gentle emotional scenes; low contrast, milky highlights.",
        "filters": [
            "curves=all='0/0.06 0.5/0.52 1/0.94'",
            "eq=saturation=0.88:contrast=0.96",
        ],
    },
    "bleach-bypass": {
        "use": "Gritty war/crime feel: silver-retention contrast, muted color.",
        "filters": ["eq=contrast=1.18:saturation=0.45", "curves=all='0/0 0.3/0.26 0.7/0.76 1/1'"],
    },
    "mono-noir": {
        "use": "True black-and-white with filmic S-curve.",
        "filters": ["hue=s=0", "curves=all='0/0.02 0.3/0.28 0.7/0.74 1/0.98'", "eq=contrast=1.10"],
    },
    "clean-709": {
        "use": "Near-neutral correction only; safest for campaign guideline clips.",
        "filters": ["eq=contrast=1.03:saturation=1.05"],
    },
}


def grade_filters(name: str | None) -> list[str]:
    if not name:
        return []
    if name not in GRADES:
        raise ValueError(f"Unknown grade {name!r}. Choose: {', '.join(sorted(GRADES))}")
    return list(GRADES[name]["filters"])


def validate_lut(path: str | Path) -> dict:
    """Validate an Adobe .cube 3D LUT before trusting it in a render."""
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    size = None
    rows = 0
    for line in text.splitlines():
        line = line.strip()
        if line.upper().startswith("LUT_3D_SIZE"):
            size = int(line.split()[-1])
        elif line and not line.startswith(("#", "TITLE", "DOMAIN", "LUT_")):
            parts = line.split()
            if len(parts) == 3:
                try:
                    [float(p) for p in parts]
                    rows += 1
                except ValueError:
                    pass
    if size is None:
        raise ValueError(f"{path} has no LUT_3D_SIZE header; not a 3D .cube LUT")
    expected = size ** 3
    if rows != expected:
        raise ValueError(f"{path}: LUT_3D_SIZE {size} expects {expected} rows, found {rows}")
    return {"path": str(path), "size": size, "rows": rows, "valid": True}


def lut_filter(path: str | Path) -> str:
    validate_lut(path)
    escaped = (
        str(path).replace("\\", "/").replace(":", r"\:").replace("'", r"\'")
        .replace("[", r"\[").replace("]", r"\]").replace(",", r"\,").replace(";", r"\;")
    )
    # Tetrahedral interpolation: smoother gradients, no hue-transition banding.
    return f"lut3d=file='{escaped}':interp=tetrahedral"


def grain_filter(strength: int = 6) -> str:
    """Coarse temporal grain. Fine grain dies in platform re-encode."""
    strength = max(1, min(20, strength))
    return f"noise=alls={strength}:allf=t+u"


# ------------------------------------------------------------ audio chains
# Applied before loudnorm. Dialogue first: rumble out, gentle denoise,
# de-ess, even dynamics; loudnorm then sets the delivery level.
AUDIO_CHAINS: dict[str, dict] = {
    "dialogue": {
        "use": "Movie/TV dialogue clarity without pumping.",
        "filters": [
            "highpass=f=70",
            "afftdn=nf=-22:tn=1",
            "deesser=i=0.35",
            "acompressor=threshold=-18dB:ratio=3:attack=8:release=160:makeup=2",
        ],
    },
    "trailer": {
        "use": "Trailer weight: keep lows, glue dynamics, true-peak safety.",
        "filters": [
            "highpass=f=35",
            "acompressor=threshold=-16dB:ratio=2.5:attack=12:release=220:makeup=1.5",
            "alimiter=limit=0.89:attack=5:release=60",
        ],
    },
    "clean-voice": {
        "use": "Noisy source speech; stronger spectral denoise, keep 85% mix.",
        "filters": [
            "highpass=f=80",
            "afftdn=nf=-28:tn=1:mix=0.85",
            "deesser=i=0.45",
            "speechnorm=e=6.25:r=0.0001:l=1",
        ],
    },
    "none": {"use": "No processing beyond loudnorm.", "filters": []},
}


def audio_chain_filters(name: str | None) -> list[str]:
    if not name:
        return []
    if name not in AUDIO_CHAINS:
        raise ValueError(
            f"Unknown audio chain {name!r}. Choose: {', '.join(sorted(AUDIO_CHAINS))}"
        )
    return list(AUDIO_CHAINS[name]["filters"])


# -------------------------------------------------------------- transitions
# Curated xfade subset for short-form. Full FFmpeg builds ship 40-58;
# most (pixelize, slices, wind) read as amateur on movie footage.
TRANSITIONS: dict[str, str] = {
    "fade": "Cross-dissolve; default for story beats and end cards.",
    "fadeblack": "Dip to black; time passage / act break.",
    "fadewhite": "Flash to white; dream, memory, impact.",
    "dissolve": "Pixel dissolve; dreamy, use sparingly.",
    "smoothleft": "Smooth push left; energetic scene change.",
    "smoothright": "Smooth push right.",
    "smoothup": "Smooth push up; rising action.",
    "slideleft": "Hard slide; social-native, comedy.",
    "zoomin": "Zoom into next shot; hook-to-payoff.",
    "circleopen": "Iris open; retro/cartoon only.",
    "hblur": "Blur transition; soft emotional shift.",
    "fadegrays": "Through grayscale; flashback cue.",
}


def join_clips(
    first: str | Path,
    second: str | Path,
    output: str | Path,
    *,
    transition: str = "fade",
    duration: float = 0.5,
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
    dry_run: bool = False,
    jl_cut: float = 0.0,
) -> list[str]:
    """Join two clips with an xfade + audio acrossfade.

    xfade demands identical resolution/fps/timebase, so both inputs are
    normalized first. Offset = first duration - transition duration.

    jl_cut: J/L-cut audio offset in seconds. Positive = J-cut (clip 2
    audio starts jl_cut before the picture transition ends, audio leads);
    negative = L-cut (clip 1 audio lingers |jl_cut| over clip 2 picture).
    0 = plain acrossfade. Use a short transition (0.1-0.3s) for J/L feel.
    """
    if transition not in TRANSITIONS:
        raise ValueError(
            f"Unknown transition {transition!r}. Choose: {', '.join(sorted(TRANSITIONS))}"
        )
    ffmpeg = require_binary("ffmpeg")
    first_info = probe(first)
    offset = max(0.1, first_info.duration - duration)
    norm = (
        f"scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},fps={fps},format=yuv420p,setsar=1"
    )
    video = (
        f"[0:v]{norm}[v0];[1:v]{norm}[v1];"
        f"[v0][v1]xfade=transition={transition}:duration={duration:.3f}:offset={offset:.3f},format=yuv420p,setsar=1[vout];"
    )
    if jl_cut == 0:
        audio = (f"[0:a]aresample=48000[a0];[1:a]aresample=48000[a1];"
                 f"[a0][a1]acrossfade=d={duration:.3f}:c1=tri:c2=tri[aout]")
    else:
        second_info = probe(second)
        if abs(jl_cut) >= min(first_info.duration, second_info.duration):
            raise ValueError("jl_cut must be shorter than both clips")
        cut = offset + duration  # picture fully on clip 2
        if jl_cut > 0:  # J: clip2 audio leads into clip1 picture
            a1_end, a2_start = cut - jl_cut, cut - jl_cut
            total = first_info.duration + second_info.duration - duration
        else:
            # L: picture cuts early, clip1 audio plays out over clip2.
            # (Audio cannot extend past its own file, so shift picture.)
            offset = max(0.1, first_info.duration - duration + jl_cut)
            video = (f"[0:v]{norm}[v0];[1:v]{norm}[v1];"
                     f"[v0][v1]xfade=transition={transition}:duration={duration:.3f}:"
                     f"offset={offset:.3f},format=yuv420p,setsar=1[vout];")
            a1_end, a2_start = first_info.duration, first_info.duration
            total = offset + second_info.duration
        fade = 0.03
        audio = (
            f"[0:a]aresample=48000,atrim=0:{a1_end:.3f},asetpts=PTS-STARTPTS,"
            f"afade=t=out:st={max(0.0, a1_end - fade):.3f}:d={fade}[a0];"
            f"[1:a]aresample=48000,asetpts=PTS-STARTPTS,"
            f"afade=t=in:st=0:d={fade},adelay={int(a2_start * 1000)}:all=1[a1];"
            f"[a0][a1]amix=inputs=2:duration=longest:normalize=0,atrim=0:{total:.3f}[aout]"
        )
    graph = video + audio
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    command = [
        ffmpeg, "-y", "-i", str(first), "-i", str(second),
        "-filter_complex", graph, "-map", "[vout]", "-map", "[aout]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-profile:v", "high", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-movflags", "+faststart", str(output),
    ]
    if not dry_run:
        run(command)
    return command


# ------------------------------------------------------------------- beats
def _decode_mono_wav(source: str | Path, rate: int = 22050) -> tuple[list[float], int]:
    ffmpeg = require_binary("ffmpeg")
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp_path = tmp.name
    try:
        run([ffmpeg, "-y", "-i", str(source), "-vn", "-ac", "1", "-ar", str(rate),
             "-c:a", "pcm_s16le", tmp_path])
        with wave.open(tmp_path, "rb") as wav:
            frames = wav.readframes(wav.getnframes())
            sample_rate = wav.getframerate()
        samples = array.array("h")
        samples.frombytes(frames[: len(frames) - (len(frames) % 2)])
        return [s / 32768.0 for s in samples], sample_rate
    finally:
        Path(tmp_path).unlink(missing_ok=True)


def detect_beats(source: str | Path, *, min_bpm: float = 60, max_bpm: float = 180) -> dict:
    """Dependency-free beat/onset detection for cut-on-the-beat editing.

    Energy-flux onsets + autocorrelation tempo + phase-aligned beat grid.
    Good enough to snap transitions/zooms to music; for frame-exact
    downbeats install the optional librosa extra and cross-check.
    """
    samples, rate = _decode_mono_wav(source)
    if len(samples) < rate:
        raise ValueError("Audio too short for beat detection (need 1s+)")
    hop = 512
    energies: list[float] = []
    for i in range(0, len(samples) - hop, hop):
        window = samples[i:i + hop]
        energies.append(sum(s * s for s in window) / hop)
    flux = [0.0] + [max(0.0, energies[i] - energies[i - 1]) for i in range(1, len(energies))]
    if max(flux) <= 0:
        raise ValueError("No onsets found; audio may be silent or ambient")
    mean = sum(flux) / len(flux)
    flux = [f - mean for f in flux]
    # Onsets: local maxima above an adaptive threshold.
    onsets: list[float] = []
    threshold = 1.6 * (sum(abs(f) for f in flux) / len(flux))
    for i in range(1, len(flux) - 1):
        if flux[i] > threshold and flux[i] >= flux[i - 1] and flux[i] >= flux[i + 1]:
            t = i * hop / rate
            if not onsets or t - onsets[-1] > 0.12:
                onsets.append(round(t, 3))
    # Tempo by autocorrelation of the flux envelope.
    fps_env = rate / hop
    best_lag, best_score = None, -1e18
    for bpm in range(int(min_bpm), int(max_bpm) + 1):
        lag = int(round(60.0 / bpm * fps_env))
        if lag < 1 or lag >= len(flux):
            continue
        score = sum(flux[i] * flux[i - lag] for i in range(lag, len(flux)))
        if score > best_score:
            best_lag, best_score = lag, score
    bpm = 60.0 / (best_lag / fps_env) if best_lag else 0.0
    # Octave correction: autocorrelation loves half-tempo. If doubling
    # stays in range and its lag still correlates strongly, prefer it.
    while bpm and bpm * 2 <= max_bpm:
        lag2 = int(round(60.0 / (bpm * 2) * fps_env))
        if lag2 < 1 or lag2 >= len(flux):
            break
        score2 = sum(flux[i] * flux[i - lag2] for i in range(lag2, len(flux)))
        if score2 >= 0.55 * best_score:
            bpm, best_lag, best_score = bpm * 2, lag2, score2
        else:
            break
    period = 60.0 / bpm if bpm else 0.5
    # Phase: grid offset that lands closest to the strongest onsets.
    best_phase, best_hit = 0.0, -1
    for step in range(20):
        phase = period * step / 20
        hits = sum(1 for t in onsets if abs((t - phase) % period) < 0.06
                   or abs((t - phase) % period - period) < 0.06)
        if hits > best_hit:
            best_phase, best_hit = phase, hits
    duration = len(samples) / rate
    beats, t = [], best_phase
    while t < duration:
        beats.append(round(t, 3))
        t += period
    return {
        "bpm": round(bpm, 1),
        "period_seconds": round(period, 3),
        "beats": beats,
        "onsets": onsets[:200],
        "duration": round(duration, 2),
        "method": "energy-flux onsets + autocorrelation (stdlib); "
                  "cross-check with librosa for frame-exact downbeats",
    }


def snap_to_beat(time_s: float, beats: list[float], *, max_shift: float = 0.25) -> float:
    """Snap a cut point to the nearest beat if it is close enough."""
    if not beats:
        return time_s
    nearest = min(beats, key=lambda b: abs(b - time_s))
    return nearest if abs(nearest - time_s) <= max_shift else time_s


# --------------------------------------------------------- smooth crop path
def smooth_crop_path(
    points: list[tuple[float, float]],
    *,
    alpha: float = 0.18,
    max_step: float = 0.02,
    dead_zone: float = 0.01,
) -> list[tuple[float, float]]:
    """Turn jittery per-frame face positions into a camera-like crop path.

    Exponential smoothing + velocity clamp + dead zone: the crop holds
    still for small movements and pans slowly for real ones, like a
    professional reframing pass (and unlike raw face-tracking jitter).
    """
    if not points:
        return []
    smoothed = [points[0]]
    cx, cy = points[0]
    for x, y in points[1:]:
        if abs(x - cx) < dead_zone:
            x = cx
        if abs(y - cy) < dead_zone:
            y = cy
        nx = cx + alpha * (x - cx)
        ny = cy + alpha * (y - cy)
        nx = cx + max(-max_step, min(max_step, nx - cx))
        ny = cy + max(-max_step, min(max_step, ny - cy))
        cx, cy = min(1.0, max(0.0, nx)), min(1.0, max(0.0, ny))
        smoothed.append((round(cx, 4), round(cy, 4)))
    return smoothed


# ------------------------------------------------------------------ pro QC
def _ffmpeg_stderr(args: list[str]) -> str:
    ffmpeg = require_binary("ffmpeg")
    result = subprocess.run([ffmpeg, "-hide_banner", "-nostats", *args],
                            text=True, capture_output=True)
    return result.stderr or ""


def _parse_ranges(stderr: str, kind: str) -> list[dict]:
    ranges = []
    pattern = re.compile(
        rf"{kind}_start:\s*([\d.]+).*?{kind}_end:\s*([\d.]+).*?{kind}_duration:\s*([\d.]+)",
        re.S,
    )
    for start, end, dur in pattern.findall(stderr):
        ranges.append({"start": float(start), "end": float(end), "duration": float(dur)})
    return ranges


def qc_pro(path: str | Path, platform: str = "shorts",
           contact_sheet: str | Path | None = None) -> dict:
    """Delivery QC on the encoded file: black/freeze/silence/loudness/luma."""
    from .qc import qc_clip

    base = qc_clip(path, platform)
    info = probe(path)
    black = _parse_ranges(
        _ffmpeg_stderr(["-i", str(path), "-vf", "blackdetect=d=0.1:pix_th=0.10",
                        "-an", "-f", "null", "-"]), "black")
    freeze_stderr = _ffmpeg_stderr(
        ["-i", str(path), "-vf", "freezedetect=n=-60dB:d=1.0", "-an", "-f", "null", "-"])
    freeze = []
    starts = re.findall(r"freeze_start:\s*([\d.]+)", freeze_stderr)
    ends = re.findall(r"freeze_end:\s*([\d.]+)", freeze_stderr)
    for s, e in zip(starts, ends):
        freeze.append({"start": float(s), "end": float(e),
                       "duration": round(float(e) - float(s), 2)})
    silent = [{"start": round(s, 2), "end": round(e, 2)}
              for s, e in silence_ranges(path, noise_db=-45.0, min_silence=1.0)] \
        if info.has_audio else []
    loudness = {}
    if info.has_audio:
        stderr = _ffmpeg_stderr(["-i", str(path), "-vn", "-af", "ebur128=peak=true",
                                 "-f", "null", "-"])
        for key, label in [("integrated_lufs", r"I:\s*(-?[\d.]+)\s*LUFS"),
                           ("loudness_range_lu", r"LRA:\s*([\d.]+)\s*LU"),
                           ("true_peak_dbtp", r"Peak:\s*(-?[\d.]+)\s*dBFS")]:
            hits = re.findall(label, stderr)
            if hits:
                loudness[key] = float(hits[-1])
    # First frame is the feed poster: warn if it is near-black.
    first_luma = None
    stderr = _ffmpeg_stderr(
        ["-i", str(path), "-frames:v", "1", "-vf", "signalstats,metadata=print",
         "-f", "null", "-"])
    hit = re.search(r"lavfi\.signalstats\.YAVG=([\d.]+)", stderr)
    if hit:
        first_luma = float(hit.group(1))
    crop_stderr = _ffmpeg_stderr(
        ["-i", str(path), "-vf", "cropdetect=limit=24:round=2:reset=0",
         "-frames:v", "30", "-an", "-f", "null", "-"])
    crop_hits = re.findall(r"crop=(\d+):(\d+):(\d+):(\d+)", crop_stderr)
    detected_crop = None
    if crop_hits:
        w, h, x, y = (int(v) for v in crop_hits[-1])
        if info.width and info.height and (w < info.width - 4 or h < info.height - 4):
            detected_crop = {"w": w, "h": h, "x": x, "y": y}
    sheet = None
    if contact_sheet:
        ffmpeg = require_binary("ffmpeg")
        sheet = str(contact_sheet)
        Path(sheet).parent.mkdir(parents=True, exist_ok=True)
        run([ffmpeg, "-y", "-i", str(path), "-vf",
             "fps=1/2,scale=270:480,tile=4x4:margin=4:padding=4",
             "-frames:v", "1", sheet])
    problems: list[str] = []
    if black:
        problems.append(f"{len(black)} black segment(s) >=0.1s: {black[:3]}")
    if freeze:
        problems.append(f"{len(freeze)} frozen segment(s) >=1s: {freeze[:3]}")
    if silent:
        problems.append(f"{len(silent)} silent segment(s) >=1s: {silent[:3]}")
    tp = loudness.get("true_peak_dbtp")
    if tp is not None and tp > -1.0:
        problems.append(f"True peak {tp} dBTP above -1.0 ceiling")
    integrated = loudness.get("integrated_lufs")
    if integrated is not None and not (-18.0 <= integrated <= -12.0):
        problems.append(f"Integrated loudness {integrated} LUFS outside -18..-12 band")
    if detected_crop:
        problems.append(f"Hidden letterbox/pillarbox detected: content is "
                        f"{detected_crop['w']}x{detected_crop['h']} at "
                        f"{detected_crop['x']},{detected_crop['y']}")
    if first_luma is not None and first_luma < 38:
        problems.append(f"First frame mean luma {first_luma} < 38 (dark poster frame)")
    return {
        **base,
        "pro": {
            "black_segments": black,
            "freeze_segments": freeze,
            "silent_segments": silent,
            "loudness": loudness,
            "first_frame_luma": first_luma,
            "detected_crop": detected_crop,
            "is_hdr": info.is_hdr,
            "contact_sheet": sheet,
            "problems": problems,
            "passed": base["passed"] and not problems,
        },
    }


# ------------------------------------------------------- agent workflow kit
def pack_transcript(transcript, *, max_chars: int = 12000) -> str:
    """Compact word-timestamp transcript for agent reasoning.

    Inspired by the packed-transcript pattern (browser-use/video-use,
    MIT): an LLM should reason over ~12KB of timed phrases, not a raw
    word dump. Silence gaps >=0.4s are marked as candidate cut points.
    """
    lines, used = [], 0
    prev_end = None
    for seg in transcript.segments:
        if prev_end is not None and seg.start - prev_end >= 0.4:
            lines.append(f"  [gap {seg.start - prev_end:.1f}s @ {prev_end:.1f}]")
        line = f"[{seg.start:6.1f}-{seg.end:6.1f}] {seg.text.strip()}"
        if used + len(line) > max_chars:
            lines.append("  [...truncated; raise max_chars or split the source]")
            break
        lines.append(line)
        used += len(line) + 1
        prev_end = seg.end
    return "\n".join(lines) + "\n"


def doctor() -> dict:
    """Capability check: what this machine's FFmpeg can actually do."""
    import shutil
    import subprocess as sp

    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    filters = set()
    version = None
    if ffmpeg:
        out = sp.run([ffmpeg, "-hide_banner", "-filters"], text=True,
                     capture_output=True).stdout
        for line in out.splitlines():
            parts = line.split()
            if len(parts) >= 3 and "->" in parts[2]:
                filters.add(parts[1])
        version = sp.run([ffmpeg, "-version"], text=True,
                         capture_output=True).stdout.splitlines()[0]
    wanted = ["xfade", "acrossfade", "lut3d", "haldclut", "subtitles",
              "loudnorm", "ebur128", "blackdetect", "freezedetect",
              "afftdn", "arnndn", "deesser", "sidechaincompress", "cas",
              "vibrance", "curves", "noise", "scdet", "signalstats"]
    return {
        "ffmpeg": ffmpeg, "ffprobe": ffprobe, "version": version,
        "filters": {name: name in filters for name in wanted},
        "ready": bool(ffmpeg and ffprobe and all(
            name in filters for name in
            ["xfade", "lut3d", "subtitles", "loudnorm", "ebur128"])),
    }


def tighten_silence(
    source: str | Path,
    output: str | Path,
    *,
    margin: float = 0.2,
    noise_db: float = -35.0,
    min_silence: float = 0.6,
    dry_run: bool = False,
) -> dict:
    """Cut dead air, keeping a breathing margin around speech.

    Concept from WyattBlue/auto-editor (Unlicense): label silent vs
    active, pad kept sections by --margin (0.2s default). Added here:
    30ms audio fades at every splice so joins never pop. For movie/TV
    story clips use sparingly: dramatic pauses are story, not dead air.
    """
    ffmpeg = require_binary("ffmpeg")
    info = probe(source)
    silences = silence_ranges(source, noise_db=noise_db, min_silence=min_silence)
    keeps: list[tuple[float, float]] = []
    cursor = 0.0
    for start, end in silences:
        keep_end = max(cursor, start + margin)
        if keep_end - cursor > 0.15:
            keeps.append((cursor, keep_end))
        cursor = max(cursor, end - margin)
    if info.duration - cursor > 0.15:
        keeps.append((cursor, info.duration))
    if not keeps:
        keeps = [(0.0, info.duration)]
    parts, labels = [], []
    for i, (s, e) in enumerate(keeps):
        dur = e - s
        parts.append(
            f"[0:v]trim=start={s:.3f}:end={e:.3f},setpts=PTS-STARTPTS[v{i}];"
            f"[0:a]atrim=start={s:.3f}:end={e:.3f},asetpts=PTS-STARTPTS,"
            f"afade=t=in:st=0:d=0.03,afade=t=out:st={max(0.0, dur - 0.03):.3f}:d=0.03[a{i}]"
        )
        labels.append(f"[v{i}][a{i}]")
    graph = ";".join(parts) + ";" + "".join(labels) + \
        f"concat=n={len(keeps)}:v=1:a=1[vout][aout]"
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    command = [ffmpeg, "-y", "-i", str(source), "-filter_complex", graph,
               "-map", "[vout]", "-map", "[aout]", "-c:v", "libx264",
               "-preset", "medium", "-crf", "18", "-profile:v", "high",
               "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
               "-movflags", "+faststart", str(output)]
    if not dry_run:
        run(command)
    kept = sum(e - s for s, e in keeps)
    return {"kept_segments": [{"start": round(s, 2), "end": round(e, 2)} for s, e in keeps],
            "source_seconds": round(info.duration, 2),
            "kept_seconds": round(kept, 2),
            "removed_seconds": round(info.duration - kept, 2),
            "command": command if dry_run else None}


# ------------------------------------------------------------- safe zones
# Conservative universal safe box for 1080x1920 (platform UI changes;
# numbers from multiple non-official sources, validate on a real phone).
SAFE_ZONE = {"x_min": 60, "x_max": 900, "y_min": 250, "y_max": 1440,
             "caption_baseline_y": (1300, 1420), "caption_max_width": 800}


def check_safe_zone(x: float, y: float, width: float = 0, height: float = 0) -> dict:
    """Check a caption/face box (pixels on 1080x1920) against safe zone."""
    problems = []
    if x < SAFE_ZONE["x_min"]:
        problems.append(f"x={x} left of safe {SAFE_ZONE['x_min']}")
    if x + width > SAFE_ZONE["x_max"]:
        problems.append(f"right edge {x + width} into action rail (>{SAFE_ZONE['x_max']})")
    if y < SAFE_ZONE["y_min"]:
        problems.append(f"y={y} under top UI (<{SAFE_ZONE['y_min']})")
    if y + height > SAFE_ZONE["y_max"]:
        problems.append(f"bottom {y + height} into description drawer (>{SAFE_ZONE['y_max']})")
    return {"safe": not problems, "problems": problems, "zone": SAFE_ZONE}
