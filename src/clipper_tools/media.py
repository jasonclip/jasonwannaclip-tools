from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path


class MediaError(RuntimeError):
    pass


def require_binary(name: str) -> str:
    path = shutil.which(name)
    if not path:
        raise MediaError(
            f"{name} was not found on PATH. Install FFmpeg first: "
            "Windows `winget install Gyan.FFmpeg`, macOS `brew install ffmpeg`, "
            "Ubuntu `sudo apt install ffmpeg`."
        )
    return path


def run(command: list[str], *, capture: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(command, text=True, capture_output=capture)
    if result.returncode != 0:
        tail = (result.stderr or result.stdout or "")[-3000:]
        raise MediaError(f"Command failed ({result.returncode}): {' '.join(command[:4])}…\n{tail}")
    return result


@dataclass
class MediaInfo:
    path: str
    duration: float
    width: int | None
    height: int | None
    fps: float | None
    has_audio: bool
    video_codec: str | None
    audio_codec: str | None
    color_transfer: str | None = None
    color_primaries: str | None = None

    @property
    def is_hdr(self) -> bool:
        return self.color_transfer in ("smpte2084", "arib-std-b67") or \
            self.color_primaries == "bt2020"

    @property
    def is_vertical(self) -> bool:
        return bool(self.width and self.height and self.height > self.width)


def probe(path: str | Path) -> MediaInfo:
    ffprobe = require_binary("ffprobe")
    result = run([
        ffprobe, "-v", "error", "-show_format", "-show_streams",
        "-of", "json", str(path),
    ])
    data = json.loads(result.stdout)
    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), {})
    audio = next((s for s in streams if s.get("codec_type") == "audio"), {})
    fps = None
    rate = video.get("avg_frame_rate") or video.get("r_frame_rate")
    if rate and "/" in str(rate):
        numerator, denominator = str(rate).split("/", 1)
        if float(denominator):
            fps = round(float(numerator) / float(denominator), 3)
    duration = float(data.get("format", {}).get("duration") or video.get("duration") or 0)
    return MediaInfo(
        path=str(path),
        duration=duration,
        width=video.get("width"),
        height=video.get("height"),
        fps=fps,
        has_audio=bool(audio),
        video_codec=video.get("codec_name"),
        audio_codec=audio.get("codec_name"),
        color_transfer=video.get("color_transfer"),
        color_primaries=video.get("color_primaries"),
    )


def extract_audio(source: str | Path, output: str | Path) -> Path:
    ffmpeg = require_binary("ffmpeg")
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    run([
        ffmpeg, "-y", "-i", str(source), "-vn", "-ac", "1", "-ar", "16000",
        "-c:a", "pcm_s16le", str(output),
    ])
    return output


def loudness_stats(source: str | Path, start: float = 0.0, duration: float | None = None) -> dict:
    """First pass of FFmpeg loudnorm; returns measured values for pass two."""
    ffmpeg = require_binary("ffmpeg")
    command = [ffmpeg, "-hide_banner", "-nostats"]
    if start:
        command += ["-ss", f"{start:.3f}"]
    command += ["-i", str(source)]
    if duration:
        command += ["-t", f"{duration:.3f}"]
    command += ["-vn", "-af", "loudnorm=I=-14:TP=-1:LRA=11:print_format=json", "-f", "null", "-"]
    result = subprocess.run(command, text=True, capture_output=True)
    stderr = result.stderr or ""
    begin = stderr.rfind("{")
    end = stderr.rfind("}")
    if begin == -1 or end == -1:
        raise MediaError("Could not measure loudness; the clip may have no audio.")
    return json.loads(stderr[begin:end + 1])


def silence_ranges(
    source: str | Path,
    *,
    noise_db: float = -35.0,
    min_silence: float = 0.45,
    start: float = 0.0,
    duration: float | None = None,
) -> list[tuple[float, float]]:
    """Detect silent ranges with FFmpeg silencedetect (no ML dependency)."""
    ffmpeg = require_binary("ffmpeg")
    command = [ffmpeg, "-hide_banner", "-nostats"]
    if start:
        command += ["-ss", f"{start:.3f}"]
    command += ["-i", str(source)]
    if duration:
        command += ["-t", f"{duration:.3f}"]
    command += [
        "-vn", "-af", f"silencedetect=noise={noise_db}dB:d={min_silence}",
        "-f", "null", "-",
    ]
    result = subprocess.run(command, text=True, capture_output=True)
    ranges: list[tuple[float, float]] = []
    pending: float | None = None
    for line in (result.stderr or "").splitlines():
        if "silence_start:" in line:
            pending = float(line.rsplit("silence_start:", 1)[1].strip())
        elif "silence_end:" in line and pending is not None:
            end = float(line.rsplit("silence_end:", 1)[1].split("|")[0].strip())
            ranges.append((pending, end))
            pending = None
    return ranges
