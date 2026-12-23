"""Unit tests for Live Voice Interrupt ('Stop / Wait') and Conversation Mode."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from config.settings import Settings
from core.ai_connector import MockConnector
from core.brain import Brain
from database.database import initialize_database
from interface.dashboard import FLOATING_BAR_HTML_PATH, INDEX_HTML_PATH, QuadrisBridge, WEB_DIR, is_voice_interrupt_command
from safety.action_log import ActionLog
from voice.speech_to_text import TranscriptionResult


class TestVoiceConversation(unittest.TestCase):
    """Tests for multilingual voice interrupts, stop_all trigger, and Conversation Mode UI."""

    def test_voice_interrupt_phrases_en_te_hi(self) -> None:
        """Verify stop/wait/aagu/ruko match while normal commands do not."""
        for phrase in ("stop", "Wait!", "hold on", "stop talking", "aagu", "ruko", "Quadris stop"):
            self.assertTrue(is_voice_interrupt_command(phrase), f"Should match: {phrase}")
        self.assertFalse(is_voice_interrupt_command("open youtube"))
        self.assertFalse(is_voice_interrupt_command("tell me about stop signs"))

    def test_stt_interrupt_emits_event_and_ui_hooks_exist(self) -> None:
        """Verify _on_stt_result emits voice_interrupt and UI exposes Conversation Mode."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "quadris.db"
            initialize_database(db_path)
            events: list[dict[str, object]] = []
            settings = Settings(allowed_folders=[tmp_dir], device_authorized=True)
            log = ActionLog(db_path=db_path)
            brain = Brain(MockConnector(), settings, confirm_fn=lambda t, a: False, action_logger=log.record, db_path=db_path)
            bridge = QuadrisBridge(settings, brain, log, db_path=db_path, emit_event=events.append)
            bridge._on_stt_result(1, TranscriptionResult(ok=True, text="ruko", reason="ok"))
            self.assertTrue(any(e.get("type") == "voice_interrupt" for e in events))
            self.assertFalse(any(e.get("type") == "stt_text" for e in events))

        html = INDEX_HTML_PATH.read_text(encoding="utf-8")
        js = (WEB_DIR / "app.js").read_text(encoding="utf-8")
        bar = FLOATING_BAR_HTML_PATH.read_text(encoding="utf-8")
        self.assertNotIn("conv-mode-toggle", html)
        self.assertIn("isVoiceInterruptCommandJs", js)
        self.assertIn("conversationModeEnabled", js)
        self.assertIn("voice_interrupt", bar)
