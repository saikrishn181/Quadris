"""Unit tests for computer/apps.py."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from computer.apps import open_application, resolve_app_executable
from config.settings import Settings


class TestApps(unittest.TestCase):
    """Tests for approved application resolution and launching."""

    def test_resolve_app_executable(self) -> None:
        """Verify approved app names resolve case-insensitively and unknown apps return None."""
        apps = {"Notepad": "notepad.exe", "Chrome": "chrome.exe"}
        self.assertEqual(resolve_app_executable("notepad", apps), "notepad.exe")
        self.assertEqual(resolve_app_executable("CHROME", apps), "chrome.exe")
        self.assertIsNone(resolve_app_executable("powershell", apps))

    def test_open_application_launches_existing_executable(self) -> None:
        """Verify open_application runs only approved executables and passes no shell."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            fake_exe = Path(tmp_dir) / "notepad.exe"
            fake_exe.write_text("", encoding="utf-8")

            settings = Settings(allowed_apps={"Notepad": str(fake_exe)})
            launched: list[list[str]] = []

            result = open_application(
                "notepad",
                settings=settings,
                launcher=lambda cmd: launched.append(cmd),
            )

            self.assertTrue(result["ok"])
            self.assertEqual(result["app"], "Notepad")
            self.assertEqual(launched, [[str(fake_exe)]])

    def test_open_application_blocks_unapproved_or_missing_app(self) -> None:
        """Verify unapproved apps and missing executables return readable errors."""
        settings = Settings(allowed_apps={"Notepad": "/nonexistent/notepad.exe"})

        blocked = open_application("cmd", settings=settings)
        self.assertFalse(blocked["ok"])
        self.assertIn("not in allowed apps", blocked["error"])

        missing = open_application("notepad", settings=settings)
        self.assertFalse(missing["ok"])
        self.assertIn("not found", missing["error"])
