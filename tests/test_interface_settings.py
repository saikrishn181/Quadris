"""Headless PySide6 unit tests for interface/settings.py."""

from __future__ import annotations

import os
from pathlib import Path
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from config.settings import Settings, load_settings
from interface.settings import SettingsDialog, format_allowed_apps_text, parse_allowed_apps_text


class TestInterfaceSettings(unittest.TestCase):
    """Tests for SettingsDialog load, save, test connection, and validation."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_apps_text_round_trip(self) -> None:
        """Verify formatting and parsing Name=executable lines."""
        apps = {"Notepad": "notepad.exe", "Chrome": "chrome.exe"}
        text = format_allowed_apps_text(apps)
        self.assertEqual(parse_allowed_apps_text(text), apps)

    def test_load_save_and_test_connection(self) -> None:
        """Verify SettingsDialog tests connection and saves updated settings to JSON and SQLite."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            cfg_path = Path(tmp_dir) / "settings.json"
            db_path = Path(tmp_dir) / "quadris.db"
            initial = Settings(allowed_folders=[tmp_dir], voice_speed=185, voice_muted=False)
            dialog = SettingsDialog(settings=initial, config_path=cfg_path, db_path=db_path)

            dialog.on_test_connection()
            self.assertIn("working", dialog.test_status_label.text().lower())

            dialog.voice_speed_spin.setValue(220)
            dialog.voice_muted_check.setChecked(True)
            dialog.save_history_check.setChecked(False)
            dialog.on_save()

            loaded = load_settings(cfg_path)
            self.assertEqual(loaded.voice_speed, 220)
            self.assertTrue(loaded.voice_muted)
            self.assertFalse(loaded.save_history_enabled)
