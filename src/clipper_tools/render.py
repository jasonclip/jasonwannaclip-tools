from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .media import MediaInfo, loudness_stats, probe, require_binary, run
from .pro import audio_chain_filters, grade_filters, grain_filter, lut_filter

PLATFORMS = {
    "shorts": {"width": 1080, "height": 1920, "max_seconds": 180, "label": "YouTube Shorts"},
    "tiktok": {"width": 1080, "height": 1920, "max_seconds": 600, "label": "TikTok"},
    "reels": {"width": 1080, "height": 1920, "max_seconds": 180, "label": "Instagram Reels"},
}


@dataclass
class RenderOptions:
    start: float = 0.0
    end: float | None = None
    platform: str = "shorts"
    mode: str = "crop"          # crop | blur | fit | split
    focus_x: float = 0.5        # 0=left, 1=right (face/action position)
    focus_y: float = 0.5
    subtitles: str | None = None
    zoom: float = 1.0           # slow punch-in amount, e.g. 1.12
    speed: float = 1.0
    fade: float = 0.25
    sharpen: bool = True
    color_pop: bool = False
    loudnorm: bool = True
    two_pass_loudnorm: bool = True
    bgm: str | None = None
    bgm_volume: float = 0.12
    watermark: str | None = None
    crf: int = 18
    preset: str = "medium"
    fps: int = 30
    extra_video_filters: list[str] = field(default_factory=list)
    grade: str | None = None        # pro grade preset name (see pro.GRADES)
    lut: str | None = None          # .cube 3D LUT path, tetrahedral interp
    grain: int = 0                  # coarse temporal grain strength 1-20
    audio_chain: str | None = None  # dialogue | trailer | clean-voice
    tonemap: str = "auto"  # auto | hable | mobius | reinhard | off


def _escape_filter_path(path: str) -> str:
    # FFmpeg filter argument escaping for Windows and POSIX paths.
    return (
        path.replace("\\", "/")
        .replace(":", r"\:")
        .replace("'", r"\'")
        .replace("[", r"\[")
        .replace("]", r"\]")
        .replace(",", r"\,")
        .replace(";", r"\;")
    )


def build_filtergraph(info: MediaInfo, options: RenderOptions) -> tuple[str, str]:
    """Return (filter_complex, output_label) for a 9:16 render."""
    spec = PLATFORMS.get(options.platform, PLATFORMS["shorts"])
    width, height = spec["width"], spec["height"]
    duration = (options.end - options.start) if options.end else info.duration - options.start
    duration = max(0.5, duration / max(0.25, options.speed))

    filters: list[str] = []
    if options.mode == "blur":
        # Cinematic footage: blurred fill behind the full 16:9 frame.
        filters.append(
            f"[0:v]split=2[bg][fg];"
            f"[bg]scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},gblur=sigma=42,eq=brightness=-0.08[bgv];"
            f"[fg]scale={width}:-2[fgs];"
            f"[bgv][fgs]overlay=(W-w)/2:(H-h)/2[v0]"
        )
    elif options.mode == "fit":
        filters.append(
            f"[0:v]scale={width}:{height}:force_original_aspect_ratio=decrease,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:black[v0]"
        )
    elif options.mode == "split":
        half = height // 2
        filters.append(
            f"[0:v]split=2[left][right];"
            f"[left]crop=iw/2:ih:0:0,scale={width}:{half}:force_original_aspect_ratio=increase,"
            f"crop={width}:{half}[top];"
            f"[right]crop=iw/2:ih:iw/2:0,scale={width}:{half}:force_original_aspect_ratio=increase,"
            f"crop={width}:{half}[bottom];"
            f"[top][bottom]vstack=inputs=2[v0]"
        )
    else:  # crop around the focus point, then scale to 1080x1920
        focus_x = min(1.0, max(0.0, options.focus_x))
        focus_y = min(1.0, max(0.0, options.focus_y))
        filters.append(
            f"[0:v]crop='min(iw,ih*9/16)':'min(ih,iw*16/9)':"
            f"'(iw-ow)*{focus_x:.3f}':'(ih-oh)*{focus_y:.3f}',"
            f"scale={width}:{height}:flags=lanczos[v0]"
        )

    chain = ["[v0]"]
    steps: list[str] = []
    if options.tonemap != "off" and info.is_hdr:
        # HDR (PQ/HLG, bt2020) -> SDR Rec.709 before any grade/caption.
        curve = options.tonemap if options.tonemap in ("hable", "mobius", "reinhard") else "hable"
        steps.append("zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,"
                     f"tonemap=tonemap={curve}:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p")
    if options.zoom and options.zoom > 1.001:
        # Slow punch-in across the whole clip using a time-based crop.
        # Smoothstep easing, never linear: slow start, settle at the end.
        ease = f"(pow(min(t/{duration:.3f},1),2)*(3-2*min(t/{duration:.3f},1)))"
        steps.append(
            f"crop=w='iw/(1+({options.zoom - 1:.4f})*{ease})':"
            f"h='ih/(1+({options.zoom - 1:.4f})*{ease})',"
            f"scale={width}:{height}:flags=lanczos"
        )
    if options.speed != 1.0:
        steps.append(f"setpts=PTS/{options.speed:.4f}")
    # Finishing order is non-commutative: grade -> LUT -> grain ->
    # sharpen -> captions (never graded) -> fade -> extras.
    if options.color_pop:
        steps.append("eq=saturation=1.18:contrast=1.06:brightness=0.01")
    steps.extend(grade_filters(options.grade))
    if options.lut:
        steps.append(lut_filter(options.lut))
    if options.grain:
        steps.append(grain_filter(options.grain))
    if options.sharpen:
        steps.append("cas=strength=0.55")
    if options.subtitles:
        steps.append(f"subtitles='{_escape_filter_path(options.subtitles)}'")
    steps.extend(options.extra_video_filters)
    if options.fade > 0:
        fade_out_start = max(0.0, duration - options.fade)
        steps.append(f"fade=t=in:st=0:d={options.fade:.2f}")
        steps.append(f"fade=t=out:st={fade_out_start:.2f}:d={options.fade:.2f}")
    steps.append(f"fps={options.fps}")
    steps.append("setsar=1")
    steps.append("format=yuv420p")
    filters.append(chain[0] + ",".join(steps) + "[vout]")
    return ";".join(filters), "[vout]"


def render_clip(
    source: str | Path,
    output: str | Path,
    options: RenderOptions | None = None,
    *,
    dry_run: bool = False,
) -> list[str]:
    """Render one vertical clip. Returns the FFmpeg command used."""
    options = options or RenderOptions()
    ffmpeg = require_binary("ffmpeg")
    info = probe(source)
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    filtergraph, video_label = build_filtergraph(info, options)

    command = [ffmpeg, "-y"]
    if options.start:
        command += ["-ss", f"{options.start:.3f}"]
    command += ["-i", str(source)]
    if options.bgm:
        command += ["-stream_loop", "-1", "-i", str(options.bgm)]
    if options.watermark:
        command += ["-i", str(options.watermark)]
    if options.end:
        command += ["-t", f"{max(0.1, (options.end - options.start) / max(0.25, options.speed)):.3f}"]

    audio_filters: list[str] = []
    audio_filters.extend(audio_chain_filters(options.audio_chain))
    if options.speed != 1.0:
        audio_filters.append(f"atempo={min(2.0, max(0.5, options.speed)):.4f}")
    if options.loudnorm and info.has_audio:
        if options.two_pass_loudnorm:
            try:
                stats = loudness_stats(
                    source,
                    start=options.start,
                    duration=(options.end - options.start) if options.end else None,
                )
                audio_filters.append(
                    "loudnorm=I=-14:TP=-1:LRA=11"
                    f":measured_I={stats['input_i']}:measured_TP={stats['input_tp']}"
                    f":measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}"
                    f":offset={stats['target_offset']}:linear=true"
                )
            except Exception:
                audio_filters.append("loudnorm=I=-14:TP=-1:LRA=11")
        else:
            audio_filters.append("loudnorm=I=-14:TP=-1:LRA=11")
        audio_filters.append("aresample=48000")

    if options.bgm and info.has_audio:
        # Duck the music under the dialogue.
        bgm_index = 1
        filtergraph += (
            f";[0:a]{','.join(audio_filters) if audio_filters else 'anull'}[voice];"
            f"[{bgm_index}:a]volume={options.bgm_volume:.3f},aresample=48000[music];"
            f"[music][voice]sidechaincompress=threshold=0.03:ratio=8:attack=40:release=350[ducked];"
            f"[voice][ducked]amix=inputs=2:duration=first:dropout_transition=0[aout]"
        )
        audio_map = "[aout]"
    elif info.has_audio:
        if audio_filters:
            filtergraph += f";[0:a]{','.join(audio_filters)}[aout]"
            audio_map = "[aout]"
        else:
            audio_map = "0:a"
    else:
        audio_map = None

    if options.watermark:
        watermark_index = 2 if options.bgm else 1
        filtergraph = filtergraph.replace("[vout]", "[vpre]", 1)
        filtergraph += (
            f";[{watermark_index}:v]scale=220:-1,format=rgba,"
            f"colorchannelmixer=aa=0.75[wm];[vpre][wm]overlay=W-w-36:36[vout]"
        )

    command += ["-filter_complex", filtergraph, "-map", video_label]
    if audio_map:
        command += ["-map", audio_map, "-c:a", "aac", "-b:a", "192k", "-ar", "48000"]
    command += [
        "-c:v", "libx264", "-preset", options.preset, "-crf", str(options.crf),
        "-profile:v", "high", "-colorspace", "bt709", "-color_primaries", "bt709",
        "-color_trc", "bt709", "-movflags", "+faststart",
        "-metadata", "comment=Rendered with jasonwannaclip-tools",
        str(output),
    ]
    if not dry_run:
        run(command)
    return command
