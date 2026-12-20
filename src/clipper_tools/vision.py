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


# ------------------------------------------------------------------ YuNet
# OpenCV Zoo YuNet (MIT, 0.23MB ONNX, 5 landmarks) — far more accurate
# than Haar on profile/tilted/animated faces. Downloaded on demand (not
# bundled) and verified by SHA-256; any failure falls back to Haar.
YUNET_URL = ("https://github.com/opencv/opencv_zoo/raw/main/models/"
             "face_detection_yunet/face_detection_yunet_2023mar.onnx")
YUNET_SHA256 = "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"
YUNET_FILENAME = "face_detection_yunet_2023mar.onnx"


def yunet_model_path() -> Path:
    import os
    base = os.environ.get("CLIPPER_MODEL_DIR") or str(
        Path.home() / ".cache" / "clipper-tools" / "models")
    return Path(base) / YUNET_FILENAME


def ensure_yunet_model() -> Path:
    """Return verified YuNet model path, downloading on first use."""
    import hashlib
    import urllib.request
    path = yunet_model_path()
    if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == YUNET_SHA256:
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".part")
    urllib.request.urlretrieve(YUNET_URL, tmp)  # noqa: S310 - pinned URL+hash
    digest = hashlib.sha256(tmp.read_bytes()).hexdigest()
    if digest != YUNET_SHA256:
        tmp.unlink(missing_ok=True)
        raise RuntimeError(f"YuNet checksum mismatch: {digest}")
    tmp.replace(path)
    return path


@dataclass
class FaceBox:
    x: float; y: float; w: float; h: float  # normalized 0..1, center x/y
    confidence: float
    samples: int
    engine: str


def _sample_frames(cv2, source, start, end, sample_fps):
    capture = cv2.VideoCapture(str(source))
    if not capture.isOpened():
        raise RuntimeError(f"Could not open video: {source}")
    fps = capture.get(cv2.CAP_PROP_FPS) or 30.0
    width = capture.get(cv2.CAP_PROP_FRAME_WIDTH) or 1
    height = capture.get(cv2.CAP_PROP_FRAME_HEIGHT) or 1
    step = max(1, int(round(fps / sample_fps)))
    index = int(start * fps)
    end_frame = int(end * fps) if end else None
    capture.set(cv2.CAP_PROP_POS_FRAMES, index)
    while True:
        ok, frame = capture.read()
        if not ok or (end_frame is not None and index > end_frame):
            break
        if index % step == 0:
            yield frame, width, height
        index += 1
    capture.release()


def detect_face_box(source, *, start=0.0, end=None, sample_fps=3.0,
                    engine="auto") -> FaceBox:
    """Median largest-face box. engine: auto (YuNet, Haar fallback)|yunet|haar."""
    try:
        import cv2
    except ImportError as error:
        raise RuntimeError('OpenCV missing: pip install -e ".[vision]"') from error
    boxes: list[tuple[float, float, float, float, float]] = []
    used = "haar"
    detector = None
    if engine in ("auto", "yunet"):
        try:
            detector = cv2.FaceDetectorYN.create(
                str(ensure_yunet_model()), "", (320, 320), 0.6, 0.3, 5000)
            used = "yunet"
        except Exception:
            if engine == "yunet":
                raise
            detector = None
    cascade = None
    if detector is None:
        cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    for frame, width, height in _sample_frames(cv2, source, start, end, sample_fps):
        if detector is not None:
            detector.setInputSize((int(width), int(height)))
            _, faces = detector.detect(frame)
            if faces is not None and len(faces):
                f = max(faces, key=lambda r: r[2] * r[3])
                boxes.append(((f[0] + f[2] / 2) / width, (f[1] + f[3] / 2) / height,
                              f[2] / width, f[3] / height, float(f[14])))
        else:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = cascade.detectMultiScale(gray, scaleFactor=1.12, minNeighbors=5)
            if len(faces):
                x, y, w, h = max(faces, key=lambda r: r[2] * r[3])
                boxes.append(((x + w / 2) / width, (y + h / 2) / height,
                              w / width, h / height, 0.5))
    if not boxes:
        return FaceBox(0.5, 0.5, 0.0, 0.0, 0.0, 0, used)
    import statistics
    med = [statistics.median(b[i] for b in boxes) for i in range(5)]
    return FaceBox(round(med[0], 4), round(med[1], 4), round(med[2], 4),
                   round(med[3], 4), round(med[4], 3), len(boxes), used)
