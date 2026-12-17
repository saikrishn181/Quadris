"""Unit tests for interface/settings.py helpers."""

from __future__ import annotations

import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from config.settings import Settings, SettingsError, load_settings
from interface.settings import (
    build_settings_from_payload,
    format_allowed_apps_text,
    parse_allowed_apps_text,
    persist_updated_settings,
    test_model_connection,
)


class TestInterfaceSettings(unittest.TestCase):
    """Tests for settings form parsing, validation, connection test, and persistence."""

    def test_apps_text_round_trip(self) -> None:
        """Verify formatting and parsing Name=executable lines."""
        apps = {"Notepad": "notepad.exe", "Chrome": "chrome.exe"}
        text = format_allowed_apps_text(apps)
        self.assertEqual(parse_allowed_apps_text(text), apps)

        with self.assertRaises(SettingsError):
            parse_allowed_apps_text("invalid-line-without-equals")

    def test_build_test_and_persist_settings(self) -> None:
        """Verify Settings update, connection check, and JSON + SQLite persistence."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            cfg_path = Path(tmp_dir) / "settings.json"
            db_path = Path(tmp_dir) / "quadris.db"
            base = Settings(allowed_folders=[tmp_dir])

            updated = build_settings_from_payload(
                base,
                {
                    "ai_provider": "mock",
                    "voice_speed": 220,
                    "voice_muted": True,
                    "save_history_enabled": False,
                    "allowed_apps_text": "Notepad=notepad.exe",
                },
            )
            ok, msg = test_model_connection(updated)
            self.assertTrue(ok)
            self.assertIn("working", msg.lower())

            persist_updated_settings(updated, config_path=cfg_path, db_path=db_path)
            loaded = load_settings(cfg_path)
            self.assertEqual(loaded.voice_speed, 220)
            self.assertTrue(loaded.voice_muted)
            self.assertFalse(loaded.save_history_enabled)

            cloud_settings = build_settings_from_payload(
                base,
                {"ai_provider": "cloud", "cloud_model": "gemini-2.5-flash"},
            )
            with patch.dict(os.environ, {}, clear=True):
                ok_cloud, msg_cloud = test_model_connection(cloud_settings)
            self.assertFalse(ok_cloud)
            self.assertIn("QUADRIS_CLOUD_API_KEY", msg_cloud)
