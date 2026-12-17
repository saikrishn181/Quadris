"""RAM-only OpenCV + MediaPipe webcam capture and visible expression descriptions.

Never saves images or video to disk, never records, and describes only
observable facial cues without claiming to know user feelings or emotions.
"""

from __future__ import annotations

import base64
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
import threading
from typing import Any
import urllib.request

import numpy as np

DEFAULT_MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/face_landmarker/"
    "face_landmarker/float16/1/face_landmarker.task"
)
DEFAULT_MODEL_PATH = Path("data/models/face_landmarker.task")


class WebcamError(RuntimeError):
    """Raised when the webcam cannot open, read a frame, or load the landmarker."""


@dataclass(frozen=True)
class WebcamObservation:
    """Observable facial expression summary (strictly visual, never emotional)."""

    face_count: int
    cues: list[str]
    description: str


def summarize_visible_expression(
    face_count: int,
    blendshape_scores: dict[str, float] | None = None,
) -> WebcamObservation:
    """Convert MediaPipe blendshape scores into purely visible, non-emotional descriptions."""
    if face_count <= 0:
        return WebcamObservation(
            face_count=0,
            cues=[],
            description="No face visible in the camera frame.",
        )

    scores = blendshape_scores or {}
    cues: list[str] = []

    smile_score = (float(scores.get("mouthSmileLeft", 0.0)) + float(scores.get("mouthSmileRight", 0.0))) / 2.0
    if smile_score >= 0.45:
        cues.append("smiling")

    jaw_open = float(scores.get("jawOpen", 0.0))
    if jaw_open >= 0.45:
        cues.append("mouth open")

    brow_up = max(
        float(scores.get("browInnerUp", 0.0)),
        (float(scores.get("browOuterUpLeft", 0.0)) + float(scores.get("browOuterUpRight", 0.0))) / 2.0,
    )
    if brow_up >= 0.45:
        cues.append("eyebrows raised")

    brow_down = (float(scores.get("browDownLeft", 0.0)) + float(scores.get("browDownRight", 0.0))) / 2.0
    if brow_down >= 0.45:
        cues.append("brows furrowed")

    eye_blink = (float(scores.get("eyeBlinkLeft", 0.0)) + float(scores.get("eyeBlinkRight", 0.0))) / 2.0
    if eye_blink >= 0.55:
        cues.append("eyes closed or blinking")

    if not cues:
        cues.append("neutral visible expression")

    face_label = "1 face visible" if face_count == 1 else f"{face_count} faces visible"
    joined = ", ".join(cues)
    return WebcamObservation(
        face_count=face_count,
        cues=cues,
        description=f"{face_label}; visible expression: {joined}.",
    )


def ensure_face_landmarker_model(
    model_path: Path = DEFAULT_MODEL_PATH,
    download_fn: Callable[[str, Path], None] | None = None,
) -> Path:
    """Return path to the MediaPipe face_landmarker.task file, downloading once if missing."""
    if model_path.is_file():
        return model_path

    model_path.parent.mkdir(parents=True, exist_ok=True)
    if download_fn is not None:
        download_fn(DEFAULT_MODEL_URL, model_path)
        return model_path

    try:
        with urllib.request.urlopen(DEFAULT_MODEL_URL, timeout=30) as response:
            data = response.read()
        model_path.write_bytes(data)
    except Exception as exc:
        raise WebcamError(
            f"FaceLandmarker model file not found at '{model_path}' and download failed: {exc}"
        ) from exc
    return model_path


def _load_cv2() -> Any:
    """Import OpenCV lazily with a readable install error."""
    try:
        import cv2
    except ImportError as exc:
        raise WebcamError(
            "opencv-python-headless is not installed. Run 'pip install -r requirements.txt' inside .venv."
        ) from exc
    return cv2


def _load_mediapipe() -> Any:
    """Import MediaPipe lazily with a readable install error."""
    try:
        import mediapipe as mp
    except ImportError as exc:
        raise WebcamError(
            "mediapipe is not installed. Run 'pip install -r requirements.txt' inside .venv."
        ) from exc
    return mp


class WebcamController:
    """Thread-safe RAM-only webcam reader and MediaPipe expression descriptor."""

    def __init__(
        self,
        camera_index: int = 0,
        model_path: Path = DEFAULT_MODEL_PATH,
        cv2_module: Any | None = None,
        mp_module: Any | None = None,
        detector_override: Any | None = None,
    ) -> None:
        """Initialize camera state (always OFF until explicitly started)."""
        self.camera_index = camera_index
        self.model_path = Path(model_path)
        self._cv2_module = cv2_module
        self._mp_module = mp_module
        self._detector = detector_override
        self._lock = threading.Lock()
        self._capture: Any | None = None
        self._active = False

    @property
    def is_active(self) -> bool:
        """Return True while the webcam is open."""
        with self._lock:
            return self._active

    def _get_cv2(self) -> Any:
        return self._cv2_module or _load_cv2()

    def _get_detector(self) -> Any:
        if self._detector is not None:
            return self._detector
        mp = self._mp_module or _load_mediapipe()
        model_file = ensure_face_landmarker_model(self.model_path)
        from mediapipe.tasks import python as mp_python
        from mediapipe.tasks.python import vision as mp_vision

        base_options = mp_python.BaseOptions(model_asset_path=str(model_file))
        options = mp_vision.FaceLandmarkerOptions(
            base_options=base_options,
            running_mode=mp_vision.RunningMode.IMAGE,
            num_faces=1,
            output_face_blendshapes=True,
        )
        self._detector = mp_vision.FaceLandmarker.create_from_options(options)
        return self._detector

    def start(self) -> None:
        """Open the webcam in RAM (must be explicitly confirmed by user first)."""
        cv2 = self._get_cv2()
        with self._lock:
            if self._active and self._capture is not None:
                return
            cap = cv2.VideoCapture(self.camera_index)
            if not cap or not cap.isOpened():
                if cap is not None:
                    cap.release()
                raise WebcamError(
                    "Could not open webcam. Check that a camera is connected, not used by another app, and allowed in Windows Privacy settings."
                )
            self._capture = cap
            self._active = True

    def stop(self) -> None:
        """Release the webcam immediately and clear active state."""
        with self._lock:
            cap = self._capture
            self._capture = None
            self._active = False

        if cap is not None:
            try:
                cap.release()
            except Exception:
                pass

    def _read_rgb_frame(self) -> np.ndarray:
        """Read one frame into RAM as a C-contiguous RGB uint8 array and drop raw BGR frame."""
        cv2 = self._get_cv2()
        with self._lock:
            cap = self._capture
            active = self._active
        if not active or cap is None:
            raise WebcamError("Camera is off.")

        ok, bgr_frame = cap.read()
        if not ok or bgr_frame is None:
            raise WebcamError("Could not read a frame from the webcam.")

        rgb_frame = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2RGB)
        return np.ascontiguousarray(rgb_frame, dtype=np.uint8)

    def _detect_blendshapes(self, rgb_frame: np.ndarray) -> tuple[int, dict[str, float]]:
        """Run MediaPipe FaceLandmarker on an in-memory RGB frame."""
        detector = self._get_detector()
        if self._mp_module is not None:
            mp = self._mp_module
        else:
            mp = _load_mediapipe()

        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
        result = detector.detect(mp_image)
        blendshapes_list = getattr(result, "face_blendshapes", None) or []
        if not blendshapes_list:
            return 0, {}

        first_face = blendshapes_list[0]
        scores = {
            str(cat.category_name): float(cat.score)
            for cat in first_face
        }
        return len(blendshapes_list), scores

    def describe_current_expression(self) -> WebcamObservation:
        """Analyze one RAM frame while camera is active (never writes files)."""
        rgb_frame = self._read_rgb_frame()
        try:
            face_count, scores = self._detect_blendshapes(rgb_frame)
            return summarize_visible_expression(face_count, scores)
        finally:
            del rgb_frame

    def read_preview_jpeg_base64(self, max_width: int = 320, jpeg_quality: int = 70) -> str:
        """Read one RAM frame and encode it as a compact JPEG data URL for UI preview only."""
        cv2 = self._get_cv2()
        with self._lock:
            cap = self._capture
            active = self._active
        if not active or cap is None:
            raise WebcamError("Camera is off.")

        ok, bgr_frame = cap.read()
        if not ok or bgr_frame is None:
            raise WebcamError("Could not read a frame from the webcam.")

        preview_frame = bgr_frame
        try:
            height, width = bgr_frame.shape[:2]
            if width > max_width > 0 and height > 0:
                new_height = max(1, int(round(height * (max_width / float(width)))))
                preview_frame = cv2.resize(bgr_frame, (max_width, new_height))
            quality_flag = getattr(cv2, "IMWRITE_JPEG_QUALITY", 1)
            encoded_ok, buffer = cv2.imencode(
                ".jpg", preview_frame, [int(quality_flag), int(jpeg_quality)]
            )
            if not encoded_ok:
                raise WebcamError("Could not encode webcam preview frame.")
            payload = base64.b64encode(buffer.tobytes()).decode("ascii")
            return f"data:image/jpeg;base64,{payload}"
        finally:
            del bgr_frame
            del preview_frame

    def capture_once_and_describe(self) -> WebcamObservation:
        """Open camera briefly for one RAM frame, describe visible cues, and release immediately."""
        was_active = self.is_active
        if not was_active:
            self.start()
        try:
            return self.describe_current_expression()
        finally:
            if not was_active:
                self.stop()
