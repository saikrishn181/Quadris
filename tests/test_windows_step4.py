"""Unit tests for Step 4: PNG vision fallback, Windows desktop agent, wake word, and alerts."""

from __future__ import annotations

from pathlib import Path
import struct
import tempfile
import threading
import unittest
from unittest.mock import patch

import numpy as np

from computer.windows_agent import run_windows_multistep_task
from computer.windows_control import capture_screen_png_base64, encode_rgb_png
from config.settings import REQUIRED_DESKTOP_PERMISSIONS, Settings
from core.ai_connector import AIResponse, ConnectorError, MockConnector, ToolRequest
from core.brain import Brain
from database.database import initialize_database
from interface.dashboard import QuadrisBridge
from interface.web_server import ALLOWED_BRIDGE_METHODS
from safety.action_log import ActionLog
from voice.speech_to_text import SpeechToTextEngine, TranscriptionResult
from voice.wake_word import WindowsWakeWordListener, contains_wake_word, strip_wake_prefix


class _FakeVisionConnector:
    """Fake connector failing once on image input to prove text-only retry fallback."""

    def __init__(self, responses: list[AIResponse | Exception]) -> None:
        self._responses = list(responses)
        self.calls: list[list[dict[str, object]]] = []

    def chat(self, messages: list[dict[str, object]], tools: list[dict[str, object]]) -> AIResponse:
        self.calls.append(messages)
        nxt = self._responses.pop(0)
        if isinstance(nxt, Exception):
            raise nxt
        return nxt


class _FakeSTT(SpeechToTextEngine):
    """Fake STT engine returning preset transcript text."""

    def __init__(self, text: str) -> None:
        super().__init__()
        self._text = text
        self.calls = 0

    def transcribe(self, audio: object, sample_rate: int = 16000, language_mode: str | None = None) -> TranscriptionResult:
        self.calls += 1
        return TranscriptionResult(ok=True, text=self._text, reason="ok", detected_language="en")


class TestWindowsStep4(unittest.TestCase):
    """Tests for Windows screenshot guard, multi-step runner, wake word, and notifications."""

    def test_png_encoder_and_password_screenshot_guard(self) -> None:
        """Verify stdlib PNG output is valid and screenshots stay blocked on password screens."""
        rgb = bytes([255, 0, 0, 0, 255, 0, 0, 0, 255, 255, 255, 255])
        png = encode_rgb_png(rgb, 2, 2)
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertIn(b"IHDR", png)
        self.assertIn(b"IDAT", png)
        self.assertTrue(png.endswith(b"IEND\xaeB`\x82"))
        width, height = struct.unpack(">II", png[16:24])
        self.assertEqual((width, height), (2, 2))
        self.assertIsNone(capture_screen_png_base64(has_password=True))

    def test_multistep_agent_vision_fallback_and_safety(self) -> None:
        """Verify text-only fallback on vision error, blocked win+r, confirmation, and cancel."""
        conn = _FakeVisionConnector(
            [
                ConnectorError("vision unsupported"),
                AIResponse(tool_request=ToolRequest("move_cursor", {"x": 200, "y": 150})),
                AIResponse(tool_request=ToolRequest("finish_task", {"summary": "Cursor positioned."})),
            ]
        )
        executed: list[str] = []
        result = run_windows_multistep_task(
            "move to search box",
            conn,
            Settings(),
            screen_reader=lambda: {"title": "Canvas", "screenWidth": 1280, "screenHeight": 720, "hasPassword": False, "elements": []},
            screenshot_fn=lambda has_password=False: None if has_password else "ZmFrZQ==",
            step_executor=lambda req, cfg, evt: (executed.append(req.name) or {"ok": True, "message": "Moved"}),
        )
        self.assertTrue(result["ok"])
        self.assertEqual(result["summary"], "Cursor positioned.")
        self.assertIn("image_base64", conn.calls[0][1])
        self.assertNotIn("image_base64", conn.calls[1][1])
        self.assertEqual(executed, ["move_cursor"])

        pwd_shots: list[bool] = []
        pwd_conn = _FakeVisionConnector([AIResponse(tool_request=ToolRequest("finish_task", {"summary": "Done"}))])
        run_windows_multistep_task(
            "check login",
            pwd_conn,
            Settings(),
            screen_reader=lambda: {"title": "Login", "screenWidth": 1280, "screenHeight": 720, "hasPassword": True, "elements": []},
            screenshot_fn=lambda has_password=False: pwd_shots.append(has_password) or "should-not-happen",
        )
        self.assertEqual(pwd_shots, [])
        self.assertNotIn("image_base64", pwd_conn.calls[0][1])

        bad_conn = _FakeVisionConnector([AIResponse(tool_request=ToolRequest("press_key", {"key": "win+r"}))])
        blocked = run_windows_multistep_task(
            "open run",
            bad_conn,
            Settings(),
            screen_reader=lambda: {"title": "Desktop", "elements": [{"label": "a"}] * 8},
        )
        self.assertFalse(blocked["ok"])
        self.assertIn("blocked", blocked["summary"].lower())

        cancel_evt = threading.Event()
        cancel_evt.set()
        cancelled = run_windows_multistep_task("stop now", _FakeVisionConnector([]), Settings(), cancel_event=cancel_evt)
        self.assertTrue(cancelled.get("cancelled"))

    def test_wake_word_detection_and_silence_skipping(self) -> None:
        """Verify 'Quadris'/'Qadris' match, inline command strips, and silent chunks skip Whisper."""
        self.assertTrue(contains_wake_word("Hey Quadris"))
        self.assertTrue(contains_wake_word("qadris open notepad"))
        self.assertFalse(contains_wake_word("hello world"))
        self.assertEqual(strip_wake_prefix("Quadris, open notepad"), "open notepad")
        self.assertEqual(strip_wake_prefix("Qadris"), "")

        woken: list[str] = []
        stt = _FakeSTT("Qadris open calculator")
        listener = WindowsWakeWordListener(stt_engine=stt, on_wake=woken.append)

        silent = np.zeros(1600, dtype=np.float32)
        self.assertFalse(listener.process_audio_chunk(silent))
        self.assertEqual(stt.calls, 0)

        loud = (0.2 * np.ones(1600, dtype=np.float32))
        self.assertTrue(listener.process_audio_chunk(loud))
        self.assertEqual(stt.calls, 1)
        self.assertEqual(woken, ["open calculator"])

    def test_bridge_step4_rpcs_and_allowlist(self) -> None:
        """Verify wake word, task runner, and notifications obey permissions and server allowlist."""
        for method in ("set_windows_wake_word", "run_windows_task", "show_notification"):
            self.assertIn(method, ALLOWED_BRIDGE_METHODS)

        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "quadris.db"
            initialize_database(db_path)
            events: list[dict[str, object]] = []
            settings = Settings(allowed_folders=[tmp_dir], device_authorized=True)
            log = ActionLog(db_path=db_path)
            brain = Brain(
                connector=MockConnector(),
                settings=settings,
                confirm_fn=lambda t, a: False,
                action_logger=log.record,
                db_path=db_path,
            )
            bridge = QuadrisBridge(
                settings=settings,
                brain=brain,
                action_log=log,
                db_path=db_path,
                emit_event=events.append,
                require_desktop_permissions=True,
            )
            self.assertFalse(bridge.set_windows_wake_word(True)["ok"])
            self.assertFalse(bridge.run_windows_task("check screen")["ok"])

            bridge.accept_desktop_permissions({k: True for k in REQUIRED_DESKTOP_PERMISSIONS})
            with patch("interface.dashboard.show_desktop_notification", return_value={"ok": True, "native": False, "message": "Hi"}):
                note_res = bridge.show_notification("Reminder", "Drink water")
            self.assertTrue(note_res["ok"])
            self.assertTrue(any(e.get("type") == "notification" for e in events))
