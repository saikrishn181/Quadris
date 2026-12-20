"""Unit tests for the Windows system tray icon and Start with Windows helper."""

from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

from computer.windows_tray import (
    MENU_ID_EXIT,
    MENU_ID_OPEN,
    MENU_ID_TOGGLE_BAR,
    WindowsTrayIcon,
    build_startup_command,
    is_start_with_windows_enabled,
    set_start_with_windows,
)
from config.settings import REQUIRED_DESKTOP_PERMISSIONS, Settings
from core.ai_connector import MockConnector
from core.brain import Brain
from database.database import initialize_database
from interface.dashboard import INDEX_HTML_PATH, QuadrisBridge
from interface.web_server import ALLOWED_BRIDGE_METHODS
from safety.action_log import ActionLog


class _FakeMainWin:
    def __init__(self) -> None:
        self.shown = True

    def hide(self) -> None:
        self.shown = False

    def show(self) -> None:
        self.shown = True


class TestWindowsTray(unittest.TestCase):
    """Tests for startup command quoting, Linux guards, tray menu dispatch, and UI controls."""

    def test_startup_command_and_non_windows_guards(self) -> None:
        """Verify frozen/source startup commands quote cleanly and Linux stays safe."""
        frozen_cmd = build_startup_command(is_frozen=True, executable=r"C:\Apps\Quadris.exe")
        self.assertEqual(frozen_cmd, '"C:\\Apps\\Quadris.exe"')
        src_cmd = build_startup_command(is_frozen=False, executable="pythonw.exe", script_path="main.py")
        self.assertIn('"pythonw.exe"', src_cmd)
        self.assertIn("main.py", src_cmd)

        with patch.object(sys, "platform", "linux"):
            self.assertFalse(is_start_with_windows_enabled())
            res = set_start_with_windows(True)
            self.assertFalse(res["ok"])

    def test_tray_dispatch_and_bridge_controls(self) -> None:
        """Verify tray menu dispatch and hide_main_window / startup permission gating."""
        opened = threading.Event()
        toggled = threading.Event()
        exited = threading.Event()
        tray = WindowsTrayIcon(opened.set, toggled.set, exited.set)
        self.assertTrue(tray.dispatch_command(MENU_ID_OPEN))
        self.assertTrue(tray.dispatch_command(MENU_ID_TOGGLE_BAR))
        self.assertTrue(tray.dispatch_command(MENU_ID_EXIT))
        self.assertFalse(tray.dispatch_command(42))
        self.assertTrue(opened.wait(timeout=1.0))
        self.assertTrue(toggled.wait(timeout=1.0))
        self.assertTrue(exited.wait(timeout=1.0))

        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "quadris.db"
            initialize_database(db_path)
            settings = Settings(allowed_folders=[tmp_dir], device_authorized=True)
            log = ActionLog(db_path=db_path)
            brain = Brain(MockConnector(), settings, confirm_fn=lambda t, a: False, action_logger=log.record, db_path=db_path)
            bridge = QuadrisBridge(settings, brain, log, db_path=db_path, require_desktop_permissions=True)
            win = _FakeMainWin()
            bridge.set_window(win)

            self.assertFalse(bridge.set_windows_startup(True)["ok"])
            bridge.accept_desktop_permissions({k: True for k in REQUIRED_DESKTOP_PERMISSIONS})
            self.assertTrue(bridge.hide_main_window()["ok"])
            self.assertFalse(win.shown)

        for method in ("get_windows_startup_status", "set_windows_startup", "hide_main_window"):
            self.assertIn(method, ALLOWED_BRIDGE_METHODS)
        html = INDEX_HTML_PATH.read_text(encoding="utf-8")
        self.assertIn("win-hide-main-btn", html)
        self.assertIn("win-startup-toggle", html)
