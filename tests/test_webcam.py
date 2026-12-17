"""Unit tests for vision/webcam.py."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import tempfile
import unittest

import numpy as np

from vision.webcam import WebcamController, WebcamError, summarize_visible_expression


@dataclass
class _FakeCategory:
    category_name: str
    score: float


class _FakeDetectionResult:
    def __init__(self, face_blendshapes: list[list[_FakeCategory]]) -> None:
        self.face_blendshapes = face_blendshapes


class _FakeDetector:
    def __init__(self, blendshapes: list[list[_FakeCategory]]) -> None:
        self._blendshapes = blendshapes

    def detect(self, mp_image: object) -> _FakeDetectionResult:
        return _FakeDetectionResult(self._blendshapes)


class _FakeMPImage:
    def __init__(self, image_format: object, data: np.ndarray) -> None:
        self.image_format = image_format
        self.data = data


class _FakeImageFormat:
    SRGB = "SRGB"


class _FakeMediaPipe:
    Image = _FakeMPImage
    ImageFormat = _FakeImageFormat


class _FakeCapture:
    def __init__(self, opened: bool = True, frame_ok: bool = True) -> None:
        self._opened = opened
        self._frame_ok = frame_ok
        self.released = False

    def isOpened(self) -> bool:
        return self._opened

    def read(self) -> tuple[bool, np.ndarray | None]:
        if not self._frame_ok:
            return False, None
        return True, np.zeros((48, 64, 3), dtype=np.uint8)

    def release(self) -> None:
        self.released = True


class _FakeCV2:
    COLOR_BGR2RGB = 4
    IMWRITE_JPEG_QUALITY = 1

    def __init__(self, capture: _FakeCapture) -> None:
        self._capture = capture

    def VideoCapture(self, index: int) -> _FakeCapture:
        return self._capture

    def cvtColor(self, frame: np.ndarray, code: int) -> np.ndarray:
        return frame[:, :, ::-1]

    def resize(self, frame: np.ndarray, dsize: tuple[int, int]) -> np.ndarray:
        w, h = dsize
        return np.zeros((h, w, 3), dtype=np.uint8)

    def imencode(
        self, ext: str, frame: np.ndarray, params: list[int] | None = None
    ) -> tuple[bool, np.ndarray]:
        return True, np.frombuffer(b"fake-jpeg-bytes", dtype=np.uint8)


class TestWebcam(unittest.TestCase):
    """Tests for RAM-only webcam capture and visible-only expression descriptions."""

    def test_summarize_visible_expression_never_claims_feelings(self) -> None:
        """Verify descriptions only report visible cues and never emotion/feeling words."""
        no_face = summarize_visible_expression(0, {})
        self.assertIn("No face visible", no_face.description)

        smile = summarize_visible_expression(1, {"mouthSmileLeft": 0.72, "mouthSmileRight": 0.68})
        self.assertIn("smiling", smile.description)
        for forbidden in ("happy", "sad", "angry", "feeling", "emotion"):
            self.assertNotIn(forbidden, smile.description.lower())

        neutral = summarize_visible_expression(1, {"mouthSmileLeft": 0.05})
        self.assertIn("neutral visible expression", neutral.description)

    def test_webcam_lifecycle_ram_only_and_stop_releases(self) -> None:
        """Verify camera starts off, reads RAM frame, writes no disk files, and releases on stop."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            cap = _FakeCapture(opened=True, frame_ok=True)
            detector = _FakeDetector(
                [[_FakeCategory("mouthSmileLeft", 0.75), _FakeCategory("mouthSmileRight", 0.75)]]
            )
            controller = WebcamController(
                model_path=Path(tmp_dir) / "face_landmarker.task",
                cv2_module=_FakeCV2(cap),
                mp_module=_FakeMediaPipe(),
                detector_override=detector,
            )

            self.assertFalse(controller.is_active)
            controller.start()
            self.assertTrue(controller.is_active)

            obs = controller.describe_current_expression()
            self.assertEqual(obs.face_count, 1)
            self.assertIn("smiling", obs.description)
            self.assertEqual(list(Path(tmp_dir).iterdir()), [])

            controller.stop()
            self.assertFalse(controller.is_active)
            self.assertTrue(cap.released)

    def test_read_preview_jpeg_base64_encodes_in_ram_only(self) -> None:
        """Verify live preview returns a data:image/jpeg URL without touching disk."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            cap = _FakeCapture(opened=True, frame_ok=True)
            controller = WebcamController(
                model_path=Path(tmp_dir) / "face_landmarker.task",
                cv2_module=_FakeCV2(cap),
            )
            with self.assertRaises(WebcamError):
                controller.read_preview_jpeg_base64()

            controller.start()
            data_url = controller.read_preview_jpeg_base64(max_width=320, jpeg_quality=70)
            self.assertTrue(data_url.startswith("data:image/jpeg;base64,"))
            self.assertEqual(list(Path(tmp_dir).iterdir()), [])
            controller.stop()

    def test_missing_or_busy_camera_raises_readable_error(self) -> None:
        """Verify unavailable webcam raises WebcamError cleanly."""
        cap = _FakeCapture(opened=False)
        controller = WebcamController(cv2_module=_FakeCV2(cap))
        with self.assertRaises(WebcamError) as ctx:
            controller.start()
        self.assertIn("Could not open webcam", str(ctx.exception))
        self.assertTrue(cap.released)
