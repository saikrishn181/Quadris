"""Unit tests for interface/dashboard.py (QuadrisBridge and web assets)."""

from __future__ import annotations

from pathlib import Path
import tempfile
import threading
import unittest

import numpy as np

from config.settings import Settings
from core.ai_connector import MockConnector
from core.brain import Brain
from interface.dashboard import INDEX_HTML_PATH, QuadrisBridge, WEB_DIR
from safety.action_log import ActionLog
from voice.recorder import PushToTalkRecorder, SAMPLE_RATE_HZ
from voice.speech_to_text import SpeechToTextEngine
from voice.text_to_speech import SpeechSpeaker
from vision.webcam import WebcamController, WebcamError, WebcamObservation


class _FakeSpeaker(SpeechSpeaker):
    """Silent test speaker tracking stop calls."""

    def __init__(self) -> None:
        super().__init__(muted=False)
        self.stopped = False

    def stop(self) -> None:
        self.stopped = True


class _FakeRecorder(PushToTalkRecorder):
    """Fake recorder simulating push-to-talk audio in RAM."""

    def __init__(self) -> None:
        super().__init__()
        self._active = False

    @property
    def is_recording(self) -> bool:
        return self._active

    def start(self) -> None:
        self._active = True

    def stop_array(self) -> np.ndarray:
        self._active = False
        return 0.2 * np.sin(
            2 * np.pi * 350.0 * np.arange(SAMPLE_RATE_HZ, dtype=np.float32) / SAMPLE_RATE_HZ
        )

    def cancel(self) -> None:
        self._active = False


class _FakeWebcam(WebcamController):
    """Fake RAM-only webcam for bridge permission and off-button tests."""

    def __init__(self) -> None:
        super().__init__()
        self._fake_active = False
        self.stopped_called = False

    @property
    def is_active(self) -> bool:
        return self._fake_active

    def start(self) -> None:
        self._fake_active = True

    def stop(self) -> None:
        self._fake_active = False
        self.stopped_called = True

    def describe_current_expression(self) -> WebcamObservation:
        return WebcamObservation(
            face_count=1,
            cues=["smiling"],
            description="1 face visible; visible expression: smiling.",
        )
class _FakeWhisperSegment:
    text = "open notepad"
    no_speech_prob = 0.01
    avg_logprob = -0.1


class _FakeWhisperModel:
    def transcribe(self, audio: object, **kwargs: object) -> tuple[list[_FakeWhisperSegment], dict[str, str]]:
        return [_FakeWhisperSegment()], {"language": "en"}


class TestDashboard(unittest.TestCase):
    """Tests for QuadrisBridge auth lock, events, confirmation flow, Stop, STT, and UI assets."""

    def test_frontend_assets_exist_and_include_auth_gate_and_jarvis_hud(self) -> None:
        """Verify JARVIS HUD HTML/CSS/JS assets include auth gate, responsive styles, and no plaintext secret."""
        self.assertTrue(INDEX_HTML_PATH.is_file())
        self.assertTrue((WEB_DIR / "styles.css").is_file())
        self.assertTrue((WEB_DIR / "app.js").is_file())
        html_text = INDEX_HTML_PATH.read_text(encoding="utf-8")
        css_text = (WEB_DIR / "styles.css").read_text(encoding="utf-8")
        js_text = (WEB_DIR / "app.js").read_text(encoding="utf-8")
        self.assertIn("auth-gate", html_text)
        self.assertIn("reactor-mini", html_text)
        self.assertIn("camera-stage", html_text)
        self.assertIn("camera-video", html_text)
        self.assertIn("camera-frame-img", html_text)
        self.assertIn("100dvh", css_text)
        self.assertIn("createPreviewBridge", js_text)
        self.assertIn("SpeechRecognition", js_text)
        self.assertIn("getUserMedia", js_text)
        self.assertIn("sha256Hex", js_text)
        self.assertNotIn("vrhs.sai.ai.2026-2027", js_text)
        self.assertNotIn("https://", html_text)

    def test_first_launch_password_gate_blocks_until_unlocked(self) -> None:
        """Verify new bridge starts locked and blocks tools/settings/history until password succeeds."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "quadris.db"
            settings = Settings(allowed_folders=[tmp_dir], voice_muted=True, device_authorized=False)
            bridge = QuadrisBridge(
                settings=settings,
                brain=Brain(connector=MockConnector(), settings=settings, db_path=db_path),
                action_log=ActionLog(db_path=db_path),
                speaker=_FakeSpeaker(),
                db_path=db_path,
                emit_event=lambda e: None,
            )

            self.assertFalse(bridge.is_unlocked)
            self.assertFalse(bridge.get_initial_state()["unlocked"])
            self.assertFalse(bridge.send_message("open notepad")["ok"])
            self.assertFalse(bridge.get_settings()["ok"])
            self.assertFalse(bridge.unlock_app("wrong")["ok"])
            self.assertFalse(bridge.is_unlocked)

            self.assertTrue(bridge.unlock_app("vrhs.sai.ai.2026-2027")["ok"])
            self.assertTrue(bridge.is_unlocked)
            self.assertTrue(settings.device_authorized)

            bridge.lock_app()
            self.assertFalse(bridge.is_unlocked)

    def test_send_message_and_empty_ignored_and_confirmation_default_no(self) -> None:
        """Verify bridge ignores blanks, runs Brain in background, and respects confirmation No."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "quadris.db"
            settings = Settings(allowed_folders=[tmp_dir], voice_muted=True, device_authorized=True)
            connector = MockConnector()
            action_log = ActionLog(db_path=db_path)
            events: list[dict[str, object]] = []
            done_event = threading.Event()

            def collect_event(event: dict[str, object]) -> None:
                events.append(event)
                if event.get("type") == "status" and event.get("status") == "Ready" and any(
                    e.get("type") == "chat_message" for e in events
                ):
                    done_event.set()

            holder: dict[str, QuadrisBridge] = {}
            brain = Brain(
                connector=connector,
                settings=settings,
                confirm_fn=lambda tool, args: holder["bridge"].request_user_confirmation(tool, args),
                action_logger=action_log.record,
                db_path=db_path,
            )
            bridge = QuadrisBridge(
                settings=settings,
                brain=brain,
                action_log=action_log,
                speaker=_FakeSpeaker(),
                db_path=db_path,
                emit_event=collect_event,
            )
            holder["bridge"] = bridge

            self.assertFalse(bridge.send_message("   ")["ok"])

            target = Path(tmp_dir) / "ShouldNotExist"
            connector.queue_tool_request("create_folder", {"path": str(target)})
            connector.queue_text("Cancelled folder creation.")

            def auto_deny_listener(event: dict[str, object]) -> None:
                collect_event(event)
                if event.get("type") == "confirm_request":
                    bridge.resolve_confirmation(int(event["confirm_id"]), False)

            bridge._emit_override = auto_deny_listener
            self.assertTrue(bridge.send_message("make a folder")["ok"])
            self.assertTrue(done_event.wait(timeout=3.0))
            self.assertFalse(target.exists())
            self.assertTrue(
                any(e.get("type") == "chat_message" and "Cancelled" in str(e.get("text")) for e in events)
            )

    def test_push_to_talk_stt_and_stop_all(self) -> None:
        """Verify mic toggle emits stt_text and stop_all halts speaker and recording."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "quadris.db"
            settings = Settings(allowed_folders=[tmp_dir], voice_muted=True, device_authorized=True)
            events: list[dict[str, object]] = []
            stt_done = threading.Event()

            def on_event(event: dict[str, object]) -> None:
                events.append(event)
                if event.get("type") == "stt_text":
                    stt_done.set()

            speaker = _FakeSpeaker()
            recorder = _FakeRecorder()
            stt = SpeechToTextEngine(model_factory=lambda *a, **kw: _FakeWhisperModel())
            bridge = QuadrisBridge(
                settings=settings,
                brain=Brain(connector=MockConnector(), settings=settings, db_path=db_path),
                action_log=ActionLog(db_path=db_path),
                recorder=recorder,
                stt_engine=stt,
                speaker=speaker,
                db_path=db_path,
                emit_event=on_event,
            )

            start_res = bridge.toggle_microphone()
            self.assertTrue(start_res["recording"])
            stop_res = bridge.toggle_microphone()
            self.assertFalse(stop_res["recording"])
            self.assertTrue(stt_done.wait(timeout=3.0))
            self.assertTrue(
                any(
                    e.get("type") == "stt_text"
                    and e.get("text") == "open notepad"
                    and e.get("auto_send") is True
                    for e in events
                )
            )

            bridge.stop_all()
            self.assertTrue(speaker.stopped)

    def test_camera_requires_permission_and_turns_off_via_toggle_or_stop(self) -> None:
        """Verify camera asks permission first, shows camera active on approve, and turns off cleanly."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "quadris.db"
            settings = Settings(allowed_folders=[tmp_dir], voice_muted=True, device_authorized=True)
            events: list[dict[str, object]] = []
            cam_done = threading.Event()
            webcam = _FakeWebcam()

            bridge = QuadrisBridge(
                settings=settings,
                brain=Brain(connector=MockConnector(), settings=settings, db_path=db_path),
                action_log=ActionLog(db_path=db_path),
                speaker=_FakeSpeaker(),
                webcam=webcam,
                db_path=db_path,
            )

            def on_event_approve(event: dict[str, object]) -> None:
                events.append(event)
                if event.get("type") == "confirm_request":
                    bridge.resolve_confirmation(int(event["confirm_id"]), True)
                if event.get("type") == "chat_message" and "visible expression" in str(event.get("text")):
                    cam_done.set()

            bridge._emit_override = on_event_approve
            bridge.toggle_camera()
            self.assertTrue(cam_done.wait(timeout=3.0))
            self.assertTrue(webcam.is_active)
            self.assertTrue(any(e.get("type") == "camera" and e.get("active") is True for e in events))

            bridge.toggle_camera()
            self.assertFalse(webcam.is_active)
            self.assertTrue(webcam.stopped_called)

    def test_analyze_camera_expression_emits_camera_cue(self) -> None:
        """Verify analyze_camera_expression updates camera_cue while camera is active."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "quadris.db"
            settings = Settings(allowed_folders=[tmp_dir], voice_muted=True, device_authorized=True)
            events: list[dict[str, object]] = []
            webcam = _FakeWebcam()
            bridge = QuadrisBridge(
                settings=settings,
                brain=Brain(connector=MockConnector(), settings=settings, db_path=db_path),
                action_log=ActionLog(db_path=db_path),
                speaker=_FakeSpeaker(),
                webcam=webcam,
                db_path=db_path,
                emit_event=events.append,
            )

            self.assertFalse(bridge.analyze_camera_expression()["ok"])
            webcam.start()
            res = bridge.analyze_camera_expression()
            self.assertTrue(res["ok"])
            self.assertIn("smiling", res["description"])
            self.assertTrue(any(e.get("type") == "camera_cue" for e in events))
            bridge.stop_all()

    def test_camera_preview_stays_active_even_if_expression_model_unavailable(self) -> None:
        """Verify live camera preview stays on if start() works even when expression check fails."""
        class _PreviewOnlyWebcam(_FakeWebcam):
            def describe_current_expression(self) -> WebcamObservation:
                raise WebcamError("Offline model unavailable")

        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "quadris.db"
            settings = Settings(allowed_folders=[tmp_dir], voice_muted=True, device_authorized=True)
            events: list[dict[str, object]] = []
            cam_done = threading.Event()
            webcam = _PreviewOnlyWebcam()

            bridge = QuadrisBridge(
                settings=settings,
                brain=Brain(connector=MockConnector(), settings=settings, db_path=db_path),
                action_log=ActionLog(db_path=db_path),
                speaker=_FakeSpeaker(),
                webcam=webcam,
                db_path=db_path,
            )

            def on_event(event: dict[str, object]) -> None:
                events.append(event)
                if event.get("type") == "confirm_request":
                    bridge.resolve_confirmation(int(event["confirm_id"]), True)
                if event.get("type") == "chat_message" and "Live preview active" in str(event.get("text")):
                    cam_done.set()

            bridge._emit_override = on_event
            bridge.send_message("open camera")
            self.assertTrue(cam_done.wait(timeout=3.0))
            self.assertTrue(webcam.is_active)
            self.assertTrue(any(e.get("type") == "camera" and e.get("active") is True for e in events))
            bridge.stop_all()

    def test_get_settings_exposes_key_flag_without_leaking_secret_and_web_open_url(self) -> None:
        """Verify get_settings hides raw secrets and --web mode emits open_url cleanly."""
        import os
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "quadris.db"
            settings = Settings(allowed_folders=[tmp_dir], voice_muted=True, device_authorized=True)
            events: list[dict[str, object]] = []
            done = threading.Event()

            def on_event(event: dict[str, object]) -> None:
                events.append(event)
                if event.get("type") == "chat_message":
                    done.set()

            bridge = QuadrisBridge(
                settings=settings,
                brain=Brain(connector=MockConnector(), settings=settings, db_path=db_path),
                action_log=ActionLog(db_path=db_path),
                speaker=_FakeSpeaker(),
                db_path=db_path,
                emit_event=on_event,
            )
            bridge.set_browser_tts(True)

            with patch.dict(os.environ, {"QUADRIS_CLOUD_API_KEY": "secret-should-not-leak"}, clear=True):
                form_data = bridge.get_settings()
            self.assertTrue(form_data["cloud_key_configured"])
            self.assertNotIn("secret-should-not-leak", str(form_data))

            bridge.send_message("open youtube and search for AI")
            self.assertTrue(done.wait(timeout=3.0))
            self.assertTrue(
                any(
                    e.get("type") == "open_url"
                    and e.get("url") == "https://www.youtube.com/results?search_query=AI"
                    for e in events
                )
            )
