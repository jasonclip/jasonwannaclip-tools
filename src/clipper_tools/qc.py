from __future__ import annotations

from pathlib import Path

from .media import probe
from .render import PLATFORMS


def qc_clip(path: str | Path, platform: str = "shorts") -> dict:
    """Validate a rendered clip before posting."""
    info = probe(path)
    spec = PLATFORMS.get(platform, PLATFORMS["shorts"])
    checks = {
        "exists": Path(path).exists(),
        "vertical_9_16": bool(
            info.width and info.height and abs(info.width / info.height - 9 / 16) < 0.02
        ),
        "resolution_ok": bool(info.width and info.width >= 720),
        "duration_ok": 3 <= info.duration <= spec["max_seconds"],
        "has_audio": info.has_audio,
        "fps_ok": bool(info.fps and info.fps >= 24),
    }
    warnings: list[str] = []
    if info.duration < 15:
        warnings.append("Clip is under 15 seconds; many campaigns require 15s+.")
    if info.duration > 60:
        warnings.append("Clip is over 60 seconds; check the campaign length rule.")
    if not info.has_audio:
        warnings.append("No audio track; captions alone usually underperform.")
    return {
        "file": str(path),
        "platform": spec["label"],
        "duration": round(info.duration, 2),
        "resolution": f"{info.width}x{info.height}",
        "fps": info.fps,
        "checks": checks,
        "passed": all(checks.values()),
        "warnings": warnings,
    }
