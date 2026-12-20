"""Unit tests for the Windows always-on-top floating bottom command bar."""

from __future__ import annotations

from pathlib import Path
import re
import tempfile
import unittest

from config.settings import REQUIRED_DESKTOP_PERMISSIONS, Settings
from core.ai_connector import MockConnector
from core.brain import Brain
from database.database import initialize_database
from interface.dashboard import FLOATING_BAR_HTML_PATH, FLOATING_BAR_SIZES, QuadrisBridge
from interface.web_server import ALLOWED_BRIDGE_METHODS
from safety.action_log import ActionLog


class _FakeBarWindow:
    """Fake pywebview Window tracking show, hide, move, resize, and JS event calls."""

    def __init__(self) -> None:
        self.shown = False
        self.moves: list[tuple[int, int]] = []
        self.resizes: list[tuple[int, int]] = []
        self.scripts: list[str] = []

    def show(self) -> None:
        self.shown = True

    def hide(self) -> None:
        self.shown = False

    def restore(self) -> None:
        self.shown = True

    def move(self, x: int, y: int) -> None:
        self.moves.append((x, y))

    def resize(self, width: int, height: int) -> None:
        self.resizes.append((width, height))

    def evaluate_js(self, script: str) -> None:
        self.scripts.append(script)


class TestFloatingBar(unittest.TestCase):
    """Tests for Windows floating bottom bar HTML asset, bridge controls, and event syncing."""

    def test_floating_bar_asset_is_monochrome_and_comment_free(self) -> None:
        """Verify floating_bar.html contains drag/menu/size/position controls and zero comments."""
        self.assertTrue(FLOATING_BAR_HTML_PATH.is_file())
        html = FLOATING_BAR_HTML_PATH.read_text(encoding="utf-8")
        self.assertIn("pywebview-drag-region", html)
        self.assertIn("bar-menu-btn", html)
        self.assertIn("data-bar-pos", html)
        self.assertIn("data-bar-size", html)
        self.assertIn("quadrisBarOnEvent", html)
        self.assertNotIn("<!--", html)
        self.assertNotIn("/*", html)
        self.assertIsNone(re.search(r"^\s*//", html, re.MULTILINE))
        self.assertNotIn("https://", html)

    def test_floating_bar_controls_and_permission_gate(self) -> None:
        """Verify floating bar requires accepted permissions, resizes, moves, hides, and syncs events."""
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
            main_win = _FakeBarWindow()
            bar_win = _FakeBarWindow()
            bridge.set_window(main_win)
            bridge.set_floating_bar_window(bar_win)

            blocked = bridge.start_floating_bar()
            self.assertFalse(blocked["ok"])
            self.assertFalse(bar_win.shown)

            bridge.accept_desktop_permissions({k: True for k in REQUIRED_DESKTOP_PERMISSIONS})
            started = bridge.start_floating_bar()
            self.assertTrue(started["ok"])
            self.assertTrue(bar_win.shown)
            self.assertTrue(bar_win.resizes)
            self.assertTrue(bar_win.moves)

            resized = bridge.resize_floating_bar("large")
            self.assertTrue(resized["ok"])
            self.assertEqual((resized["width"], resized["height"]), FLOATING_BAR_SIZES["large"])

            moved = bridge.move_floating_bar("top")
            self.assertTrue(moved["ok"])
            self.assertEqual(moved["y"], 18)

            bridge._emit({"type": "chat_message", "sender": "Quadris", "text": "Hello from bar", "is_error": False})
            self.assertTrue(any("Hello from bar" in s for s in bar_win.scripts))

            hidden = bridge.stop_floating_bar()
            self.assertTrue(hidden["ok"])
            self.assertFalse(bar_win.shown)

            shown_main = bridge.show_main_window()
            self.assertTrue(shown_main["ok"])
            self.assertTrue(main_win.shown)

        for method in (
            "start_floating_bar",
            "stop_floating_bar",
            "resize_floating_bar",
            "move_floating_bar",
            "show_main_window",
        ):
            self.assertIn(method, ALLOWED_BRIDGE_METHODS)
