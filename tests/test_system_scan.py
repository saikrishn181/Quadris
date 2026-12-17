"""Unit tests for computer/system_scan.py."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from computer.system_scan import scan_device_summary, scan_installed_programs


class TestSystemScan(unittest.TestCase):
    """Tests for shell-free program shortcut, .desktop, and hardware summary scanning."""

    def test_scan_installed_programs_and_summary(self) -> None:
        """Verify scanner collects .desktop and .lnk entries and reports total count cleanly."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            desktop_dir = root / "applications"
            shortcut_dir = root / "start_menu"
            desktop_dir.mkdir()
            shortcut_dir.mkdir()

            (desktop_dir / "code.desktop").write_text(
                "[Desktop Entry]\nName=Visual Studio Code\nExec=code\n",
                encoding="utf-8",
            )
            (desktop_dir / "notepad.desktop").write_text(
                "[Desktop Entry]\nName=Notes\nExec=notes\n",
                encoding="utf-8",
            )
            (shortcut_dir / "Gmail.lnk").write_bytes(b"")

            programs = scan_installed_programs(
                shortcut_roots=[shortcut_dir],
                desktop_roots=[desktop_dir],
            )
            names = [item["name"] for item in programs]
            self.assertIn("Visual Studio Code", names)
            self.assertIn("Notes", names)
            self.assertIn("Gmail", names)

            summary = scan_device_summary(
                shortcut_roots=[shortcut_dir],
                desktop_roots=[desktop_dir],
            )
            self.assertTrue(summary["ok"])
            self.assertEqual(summary["program_count"], 3)
            self.assertIn("total 3 installed programs", summary["message"].lower())
