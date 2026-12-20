"""Unit tests for the Whisper tiny/base/small model size switch in Settings."""

from __future__ import annotations

import unittest

from config.settings import Settings, SettingsError
from interface.dashboard import INDEX_HTML_PATH, WEB_DIR
from interface.settings import build_settings_from_payload
from voice.speech_to_text import SpeechToTextEngine


class TestSttModelSwitch(unittest.TestCase):
    """Tests for Whisper model size validation, lazy reload, and Settings UI wiring."""

    def test_settings_validates_allowed_stt_model_sizes(self) -> None:
        """Verify tiny/base/small pass case-insensitively and unknown sizes fail."""
        self.assertEqual(Settings(stt_model_size="TINY").stt_model_size, "tiny")
        self.assertEqual(Settings(stt_model_size="base").stt_model_size, "base")
        self.assertEqual(Settings(stt_model_size="Small").stt_model_size, "small")
        with self.assertRaises(SettingsError):
            Settings(stt_model_size="large-v99")

    def test_payload_merge_and_lazy_model_cache_invalidation(self) -> None:
        """Verify payload preserves/updates stt_model_size and STT clears cache only on change."""
        base = Settings(stt_model_size="base")
        updated = build_settings_from_payload(base, {"stt_model_size": "tiny"})
        self.assertEqual(updated.stt_model_size, "tiny")

        engine = SpeechToTextEngine(model_size="base")
        sentinel = object()
        engine._model = sentinel
        engine.set_model_size("base")
        self.assertIs(engine._model, sentinel)
        engine.set_model_size("tiny")
        self.assertEqual(engine.model_size, "tiny")
        self.assertIsNone(engine._model)

    def test_ui_exposes_stt_model_dropdown(self) -> None:
        """Verify Settings HTML and JS expose tiny/base/small selector cleanly."""
        html = INDEX_HTML_PATH.read_text(encoding="utf-8")
        js = (WEB_DIR / "app.js").read_text(encoding="utf-8")
        self.assertIn("set-stt-model-size", html)
        self.assertIn('value="tiny"', html)
        self.assertIn('value="base"', html)
        self.assertIn('value="small"', html)
        self.assertIn("setSttModelSize", js)
        self.assertIn("stt_model_size", js)
