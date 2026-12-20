from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass
class FocusPoint:
    x: float  # 0..1 across the frame
    y: float
    confidence: float
    samples: int


def detect_focus(
    source: str | Path,
    *,
    start: float = 0.0,
    end: float | None = None,
    sample_fps: float = 3.0,
) -> FocusPoint:
    """Estimate where the main face/action sits, for smart 9:16 cropping.

    Uses OpenCV Haar cascades from the optional ``vision`` extra so the core
    tool stays dependency-free. Falls back to frame centre when no face is
    found, which is the right default for cinematic wide shots.
    """
    try:
        import cv2
    except ImportError as error:
        raise RuntimeError(
            "OpenCV is not installed. Run: pip install -e \".[vision]\""
        ) from error

    capture = cv2.VideoCapture(str(source))
    if not capture.isOpened():
        raise RuntimeError(f"Could not open video: {source}")
    fps = capture.get(cv2.CAP_PROP_FPS) or 30.0
    width = capture.get(cv2.CAP_PROP_FRAME_WIDTH) or 1
    height = capture.get(cv2.CAP_PROP_FRAME_HEIGHT) or 1
    cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    cascade = cv2.CascadeClassifier(cascade_path)

    step = max(1, int(round(fps / sample_fps)))
    frame_index = int(start * fps)
    end_frame = int(end * fps) if end else None
    capture.set(cv2.CAP_PROP_POS_FRAMES, frame_index)

    weighted_x = weighted_y = weight_total = 0.0
    samples = 0
    while True:
        ok, frame = capture.read()
        if not ok or (end_frame is not None and frame_index > end_frame):
            break
        if frame_index % step == 0:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = cascade.detectMultiScale(gray, scaleFactor=1.12, minNeighbors=5)
            if len(faces):
                # Largest face wins; weight by area so close-ups dominate.
                x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
                weight = float(w * h)
                weighted_x += ((x + w / 2) / width) * weight
                weighted_y += ((y + h / 2) / height) * weight
                weight_total += weight
                samples += 1
        frame_index += 1
    capture.release()

    if not weight_total:
        return FocusPoint(x=0.5, y=0.5, confidence=0.0, samples=0)
    return FocusPoint(
        x=round(min(1.0, max(0.0, weighted_x / weight_total)), 4),
        y=round(min(1.0, max(0.0, weighted_y / weight_total)), 4),
        confidence=round(min(1.0, samples / 12), 3),
        samples=samples,
    )
