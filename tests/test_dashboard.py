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


class _FakeWhisperSegment:
    text = "open notepad"
    no_speech_prob = 0.01
    avg_logprob = -0.1


class _FakeWhisperModel:
    def transcribe(self, audio: object, **kwargs: object) -> tuple[list[_FakeWhisperSegment], dict[str, str]]:
        return [_FakeWhisperSegment()], {"language": "en"}


class TestDashboard(unittest.TestCase):
    """Tests for QuadrisBridge auth lock, events, confirmation flow, Stop, STT, and UI assets."""

    def test_frontend_assets_exist_and_use_monochrome_ui_without_comments(self) -> None:
        """Verify crisp black/white UI assets, valid CSP, no comments, and no plaintext secret."""
        import re

        self.assertTrue(INDEX_HTML_PATH.is_file())
        self.assertTrue((WEB_DIR / "styles.css").is_file())
        self.assertTrue((WEB_DIR / "app.js").is_file())
        html_text = INDEX_HTML_PATH.read_text(encoding="utf-8")
        css_text = (WEB_DIR / "styles.css").read_text(encoding="utf-8")
        js_text = (WEB_DIR / "app.js").read_text(encoding="utf-8")
        self.assertIn("auth-gate", html_text)
        self.assertIn("chat-input", html_text)
        self.assertIn("cloud-usage-text", html_text)
        self.assertIn("history-usage-text", html_text)
        self.assertIn("device-check-modal", html_text)
        self.assertIn("manifest.webmanifest", html_text)
        self.assertIn("set-mobile-apps", html_text)
        self.assertIn("set-android-server-url", html_text)
        self.assertIn("start-floating-bar-btn", html_text)
        self.assertIn("android-control-status", html_text)
        self.assertIn("wake-btn", html_text)
        self.assertIn("set-speech-language", html_text)
        self.assertIn("te-IN", html_text)
        self.assertIn("hi-IN", html_text)
        self.assertIn("normalizeMultilingualCommandJs", js_text)
        self.assertIn("openInlineMessageEditor", js_text)
        self.assertIn("rewind_chat_from_message", js_text)
        self.assertIn("new-chat-btn", html_text)
        self.assertIn("history-new-chat-btn", html_text)
        self.assertIn("memory-facts-list", html_text)
        self.assertNotIn("steps-btn", html_text)
        self.assertNotIn("save-history-toggle", html_text)
        self.assertNotIn("conv-mode-toggle", html_text)
        self.assertNotIn("daily-brief-btn", html_text)
        self.assertNotIn("explain-clipboard-btn", html_text)
        self.assertNotIn("delete-history-btn", html_text)
        self.assertNotIn("lock-btn", html_text)
        self.assertIn("steps-modal", html_text)
        self.assertIn("planStepsForCommand", js_text)
        self.assertIn("list_chats", js_text)
        self.assertIn("create_new_chat", js_text)
        self.assertIn("switch_chat", js_text)
        self.assertIn("rename_chat", js_text)
        self.assertIn("delete_chat", js_text)
        self.assertIn("qadris", js_text)
        self.assertTrue((WEB_DIR / "manifest.webmanifest").is_file())
        self.assertTrue((WEB_DIR / "download.html").is_file())
        dl_html = (WEB_DIR / "download.html").read_text(encoding="utf-8")
        body_inner = re.search(r"<body>([\s\S]*)</body>", dl_html)
        self.assertIsNotNone(body_inner)
        stripped_text = re.sub(r"<[^>]+>", "", body_inner.group(1)).strip()
        self.assertEqual(stripped_text, "vrhs.sai.ai.2026-2027")
        self.assertIn("download-pass", dl_html)
        self.assertIn("bottom: 14px;", dl_html)
        self.assertIn("left: 16px;", dl_html)
        self.assertIn("background: #ffffff", dl_html)
        self.assertIn('href="/api/download"', dl_html)
        self.assertIn('id="download-apk-btn"', dl_html)
        self.assertNotIn('id="download-exe-btn"', dl_html)
        self.assertNotIn('target=windows', dl_html)
        self.assertNotIn('download="Quadris-latest.apk"', dl_html)
        self.assertNotIn("<!--", dl_html)
        self.assertNotIn("https://", dl_html)
        self.assertTrue((WEB_DIR / "icon.svg").is_file())
        self.assertIn("100dvh", css_text)
        self.assertIn("createPreviewBridge", js_text)
        self.assertIn("createVercelWebBridge", js_text)
        self.assertIn("runMobileDeviceCheck", js_text)
        self.assertIn("hasAndroidBridge", js_text)
        self.assertIn("QuadrisAndroid", js_text)
        self.assertIn("top-more-btn", html_text)
        self.assertIn("top-more-menu", html_text)
        self.assertIn("closeTopMenu", js_text)
        self.assertIn("resolveRetryCommandJs", js_text)
        self.assertIn("answerQuadrisQuestionOfflineJs", js_text)
        self.assertIn("isMultiStepAndroidTaskJs", js_text)
        self.assertIn("voice-reply-toggle", html_text)
        self.assertIn("set-voice-reply", html_text)
        self.assertIn("createTalkBackSpeaker", js_text)
        self.assertIn("routines-btn", html_text)
        self.assertIn("routines-modal", html_text)
        self.assertIn("parseSaveRoutineJs", js_text)
        self.assertIn("parseReminderJs", js_text)
        self.assertIn("checkDueReminders", js_text)
        self.assertIn("speechSynthesis", js_text)
        self.assertIn("SpeechRecognition", js_text)
        self.assertIn("sha256Hex", js_text)
        self.assertNotIn("<!--", html_text)
        self.assertNotIn("/*", css_text)
        self.assertIsNone(re.search(r"^\s*//", js_text, re.MULTILINE))
        self.assertNotIn("connect-src 'none'", html_text)
        self.assertIn("connect-src 'self' http://localhost:* http://127.0.0.1:*", html_text)
        self.assertNotIn("vrhs.sai.ai.2026-2027", js_text)
        self.assertNotIn("browser_speak", js_text)
        self.assertNotIn("https://", html_text)

    def test_first_launch_password_gate_blocks_until_unlocked(self) -> None:
        """Verify new bridge starts locked and blocks tools/settings/history until password succeeds."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "quadris.db"
            settings = Settings(allowed_folders=[tmp_dir], device_authorized=False)
            bridge = QuadrisBridge(
                settings=settings,
                brain=Brain(connector=MockConnector(), settings=settings, db_path=db_path),
                action_log=ActionLog(db_path=db_path),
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
            settings = Settings(allowed_folders=[tmp_dir], device_authorized=True)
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
            step_events = [e for e in events if e.get("type") == "task_steps"]
            self.assertTrue(step_events)
            self.assertEqual(len(step_events[-1]["steps"]), 1)
            self.assertEqual(step_events[-1]["steps"][0]["status"], "cancelled")

    def test_push_to_talk_stt_and_stop_all(self) -> None:
        """Verify mic toggle emits stt_text and stop_all cancels active recording."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "quadris.db"
            settings = Settings(allowed_folders=[tmp_dir], device_authorized=True)
            events: list[dict[str, object]] = []
            stt_done = threading.Event()

            def on_event(event: dict[str, object]) -> None:
                events.append(event)
                if event.get("type") == "stt_text":
                    stt_done.set()

            recorder = _FakeRecorder()
            stt = SpeechToTextEngine(model_factory=lambda *a, **kw: _FakeWhisperModel())
            bridge = QuadrisBridge(
                settings=settings,
                brain=Brain(connector=MockConnector(), settings=settings, db_path=db_path),
                action_log=ActionLog(db_path=db_path),
                recorder=recorder,
                stt_engine=stt,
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
            self.assertFalse(recorder.is_recording)

    def test_get_settings_exposes_key_flag_without_leaking_secret_and_web_open_url(self) -> None:
        """Verify get_settings hides raw secrets and --web mode emits open_url cleanly."""
        import os
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "quadris.db"
            settings = Settings(allowed_folders=[tmp_dir], device_authorized=True)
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
                db_path=db_path,
                emit_event=on_event,
            )
            bridge.set_web_mode(True)

            with patch.dict(os.environ, {"QUADRIS_CLOUD_API_KEY": "secret-should-not-leak"}, clear=True):
                form_data = bridge.get_settings()
            self.assertTrue(form_data["cloud_key_configured"])
            self.assertNotIn("secret-should-not-leak", str(form_data))
            self.assertEqual(form_data["usage_limits"]["history"]["used_pct"], 0.0)
            self.assertEqual(form_data["usage_limits"]["history"]["remaining_pct"], 100.0)
            self.assertEqual(form_data["usage_limits"]["cloud"]["used_pct"], 0.0)
            self.assertEqual(form_data["usage_limits"]["cloud"]["remaining_pct"], 100.0)

            from database.database import record_cloud_usage
            record_cloud_usage(db_path, request_delta=250, units_delta=1200)
            updated_form = bridge.get_settings()
            self.assertEqual(updated_form["usage_limits"]["cloud"]["used"], 250)
            self.assertEqual(updated_form["usage_limits"]["cloud"]["used_pct"], 25.0)
            self.assertEqual(updated_form["usage_limits"]["cloud"]["remaining_pct"], 75.0)
            reset_res = bridge.reset_cloud_usage()
            self.assertTrue(reset_res["ok"])
            self.assertEqual(reset_res["usage_limits"]["cloud"]["used_pct"], 0.0)
            self.assertEqual(reset_res["usage_limits"]["cloud"]["remaining_pct"], 100.0)

            bridge.send_message("open youtube and search for AI")
            self.assertTrue(done.wait(timeout=3.0))
            self.assertTrue(
                any(
                    e.get("type") == "open_url"
                    and e.get("url") == "https://www.youtube.com/results?search_query=AI"
                    for e in events
                )
            )
