"""Unit tests for global Windows hotkey listener and bridge toggle."""

from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

from computer.windows_hotkey import (
    HOTKEY_ID_TOGGLE_BAR,
    HOTKEY_ID_TOGGLE_MIC,
    WindowsHotkeyListener,
    describe_hotkeys,
)
from config.settings import REQUIRED_DESKTOP_PERMISSIONS, Settings
from core.ai_connector import MockConnector
from core.brain import Brain
from database.database import initialize_database
from interface.dashboard import INDEX_HTML_PATH, QuadrisBridge
from safety.action_log import ActionLog


class _FakeWindow:
    def __init__(self) -> None:
        self.shown = False

    def show(self) -> None:
        self.shown = True

    def hide(self) -> None:
        self.shown = False

    def move(self, x: int, y: int) -> None:
        return None

    def resize(self, w: int, h: int) -> None:
        return None


class TestWindowsHotkey(unittest.TestCase):
    """Tests for hotkey descriptions, safe dispatch, non-Windows guard, and bar toggle."""

    def test_describe_and_dispatch_hotkeys(self) -> None:
        """Verify shortcut metadata and callback dispatch."""
        info = describe_hotkeys()
        shortcuts = {item["shortcut"] for item in info}
        self.assertEqual(shortcuts, {"Alt+Q", "Ctrl+Shift+Space"})

        bar_evt = threading.Event()
        mic_evt = threading.Event()
        listener = WindowsHotkeyListener(on_toggle_bar=bar_evt.set, on_toggle_mic=mic_evt.set)
        self.assertTrue(listener.dispatch_hotkey(HOTKEY_ID_TOGGLE_BAR))
        self.assertTrue(listener.dispatch_hotkey(HOTKEY_ID_TOGGLE_MIC))
        self.assertFalse(listener.dispatch_hotkey(999))
        self.assertTrue(bar_evt.wait(timeout=1.0))
        self.assertTrue(mic_evt.wait(timeout=1.0))

        with patch.object(sys, "platform", "linux"):
            ok, msg = listener.start()
            self.assertFalse(ok)
            self.assertIn("Windows", msg)

    def test_toggle_floating_bar_obeys_permission_gate_and_ui_hint(self) -> None:
        """Verify toggle_floating_bar blocks before permissions and toggles after acceptance."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "quadris.db"
            initialize_database(db_path)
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
                require_desktop_permissions=True,
            )
            bar = _FakeWindow()
            bridge.set_floating_bar_window(bar)

            self.assertFalse(bridge.toggle_floating_bar()["ok"])
            bridge.accept_desktop_permissions({k: True for k in REQUIRED_DESKTOP_PERMISSIONS})
            self.assertTrue(bridge.toggle_floating_bar()["visible"])
            self.assertTrue(bar.shown)
            self.assertFalse(bridge.toggle_floating_bar()["visible"])
            self.assertFalse(bar.shown)

        html = INDEX_HTML_PATH.read_text(encoding="utf-8")
        self.assertIn("Alt+Q", html)
        self.assertIn("Ctrl+Shift+Space", html)
