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
    calculate_limit_summary,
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
                    "save_history_enabled": False,
                    "allowed_apps_text": "Notepad=notepad.exe",
                },
            )
            ok, msg = test_model_connection(updated)
            self.assertTrue(ok)
            self.assertIn("working", msg.lower())

            persist_updated_settings(updated, config_path=cfg_path, db_path=db_path)
            loaded = load_settings(cfg_path)
            self.assertFalse(loaded.save_history_enabled)

            cloud_settings = build_settings_from_payload(
                base,
                {"ai_provider": "cloud", "cloud_model": "gemini-2.5-flash"},
            )
            with patch.dict(os.environ, {}, clear=True):
                ok_cloud, msg_cloud = test_model_connection(cloud_settings)
            self.assertFalse(ok_cloud)
            self.assertIn("QUADRIS_CLOUD_API_KEY", msg_cloud)

    def test_calculate_limit_summary_and_payload_limits(self) -> None:
        """Verify used/remaining percentage math and validation of limit fields."""
        summary = calculate_limit_summary(used=5, limit=20)
        self.assertEqual(summary["used_pct"], 25.0)
        self.assertEqual(summary["remaining_pct"], 75.0)
        self.assertEqual(summary["remaining"], 15)

        capped = calculate_limit_summary(used=30, limit=20)
        self.assertEqual(capped["used_pct"], 100.0)
        self.assertEqual(capped["remaining_pct"], 0.0)
        self.assertEqual(capped["remaining"], 0)

        with tempfile.TemporaryDirectory() as tmp_dir:
            base = Settings(allowed_folders=[tmp_dir])
            updated = build_settings_from_payload(
                base,
                {"history_limit": "40", "cloud_request_limit": "500"},
            )
            self.assertEqual(updated.history_limit, 40)
            self.assertEqual(updated.cloud_request_limit, 500)

            with self.assertRaises(SettingsError):
                build_settings_from_payload(base, {"cloud_request_limit": "0"})
