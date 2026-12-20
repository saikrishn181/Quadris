"""Unit tests for Windows cursor/typing control and interactive Gmail drafting."""

from __future__ import annotations

from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from computer.windows_control import (
    click_screen,
    compute_char_delay_seconds,
    compute_smooth_cursor_path,
    is_allowed_key_name,
    is_sensitive_label,
    move_cursor_smooth,
    press_key,
    read_active_window,
    scroll_screen,
    type_text_human,
)
from config.settings import Settings
from core.ai_connector import MockConnector
from core.brain import Brain
from core.email_draft import (
    build_email_detail_questions,
    build_professional_email_draft,
    detect_brief_email_draft_request,
    parse_ai_email_draft,
)
from core.tools import match_rule_command
from database.database import initialize_database
from interface.dashboard import QuadrisBridge
from safety.action_log import ActionLog
from safety.permissions import requires_confirmation, validate_tool_request


class _FakeWinBackend:
    """In-memory fake Win32 backend recording cursor, click, scroll, and typing events."""

    def __init__(self, width: int = 1920, height: int = 1080) -> None:
        self.width = width
        self.height = height
        self.cursor = (100, 100)
        self.moves: list[tuple[int, int]] = []
        self.clicks: list[tuple[str, bool]] = []
        self.scrolls: list[int] = []
        self.typed_chars: list[str] = []
        self.vk_combos: list[tuple[int, ...]] = []

    def get_screen_size(self) -> tuple[int, int]:
        return self.width, self.height

    def get_cursor_position(self) -> tuple[int, int]:
        return self.cursor

    def set_cursor_position(self, x: int, y: int) -> None:
        self.cursor = (x, y)
        self.moves.append((x, y))

    def mouse_click(self, button: str = "left", double: bool = False) -> None:
        self.clicks.append((button, double))

    def scroll(self, delta: int) -> None:
        self.scrolls.append(delta)

    def send_unicode_char(self, char: str) -> None:
        self.typed_chars.append(char)

    def send_vk_combo(self, vk_codes: tuple[int, ...]) -> None:
        self.vk_combos.append(vk_codes)

    def get_active_window_context(self, max_elements: int = 60) -> dict[str, object]:
        return {
            "ok": True,
            "platform": "win32",
            "title": "Compose Mail - Gmail",
            "screenWidth": self.width,
            "screenHeight": self.height,
            "hasPassword": False,
            "elements": [{"className": "Edit", "label": "Subject", "cx": 400, "cy": 300}],
        }


class TestWindowsControl(unittest.TestCase):
    """Tests for smooth cursor, bounds validation, human-paced typing, safety, and Gmail flow."""

    def test_smooth_cursor_and_bounds_check(self) -> None:
        """Verify easing ends cleanly on target and out-of-bounds moves are rejected."""
        path = compute_smooth_cursor_path(0, 0, 500, 300, steps=20)
        self.assertEqual(len(path), 20)
        self.assertEqual(path[-1], (500, 300))

        backend = _FakeWinBackend()
        bad = move_cursor_smooth(5000, 100, backend=backend, sleep_fn=lambda _: None)
        self.assertFalse(bad["ok"])
        self.assertIn("outside screen bounds", bad["error"])

        ok = click_screen(640, 480, button="left", double=True, backend=backend, sleep_fn=lambda _: None)
        self.assertTrue(ok["ok"])
        self.assertEqual(backend.cursor, (640, 480))
        self.assertEqual(backend.clicks, [("left", True)])

        scrolled = scroll_screen(3, direction="down", backend=backend)
        self.assertTrue(scrolled["ok"])
        self.assertEqual(backend.scrolls, [-360])

    def test_human_paced_typing_unicode_and_cancel(self) -> None:
        """Verify char-by-char typing preserves Unicode, adds punctuation pauses, and stops on cancel."""
        backend = _FakeWinBackend()
        delays: list[float] = []
        res = type_text_human(
            "Hello, తెలుగు!",
            press_enter=True,
            chars_per_second=40.0,
            backend=backend,
            sleep_fn=delays.append,
        )
        self.assertTrue(res["ok"])
        self.assertEqual("".join(backend.typed_chars), "Hello, తెలుగు!")
        self.assertEqual(len(backend.vk_combos), 1)
        self.assertGreater(
            compute_char_delay_seconds(".", 40.0),
            compute_char_delay_seconds("a", 40.0),
        )

        cancel_evt = threading.Event()
        backend2 = _FakeWinBackend()

        def _stop_after_three(_delay: float) -> None:
            if len(backend2.typed_chars) >= 3:
                cancel_evt.set()

        stopped = type_text_human(
            "Hello world",
            backend=backend2,
            sleep_fn=_stop_after_three,
            cancel_event=cancel_evt,
        )
        self.assertFalse(stopped["ok"])
        self.assertTrue(stopped.get("cancelled"))
        self.assertEqual(len(backend2.typed_chars), 3)

    def test_safe_keys_and_sensitive_confirmation_rules(self) -> None:
        """Verify win+r is blocked, safe keys work, and sensitive clicks/keys ask confirmation."""
        backend = _FakeWinBackend()
        self.assertFalse(is_allowed_key_name("win+r")[0])
        self.assertFalse(press_key("win+r", backend=backend)["ok"])
        self.assertTrue(press_key("ctrl+s", backend=backend)["ok"])

        settings = Settings()
        self.assertFalse(validate_tool_request("press_key", {"key": "win+r"}, settings)[0])
        self.assertTrue(validate_tool_request("press_key", {"key": "enter"}, settings)[0])
        self.assertTrue(is_sensitive_label("Pay Now"))
        self.assertTrue(requires_confirmation("click_screen", {"x": 100, "y": 100, "label": "Pay Now"}))
        self.assertTrue(requires_confirmation("press_key", {"key": "ctrl+enter"}))
        self.assertFalse(requires_confirmation("click_screen", {"x": 100, "y": 100, "label": "Search"}))

        ctx = read_active_window(backend=backend)
        self.assertTrue(ctx["ok"])
        self.assertEqual(ctx["title"], "Compose Mail - Gmail")

        settings_rules = match_rule_command("move cursor 320 240", settings)
        self.assertIsNotNone(settings_rules)
        self.assertEqual(settings_rules.name, "move_cursor")
        self.assertEqual(settings_rules.arguments, {"x": 320, "y": 240})

        type_rule = match_rule_command("type hello quadris and press enter", settings)
        self.assertIsNotNone(type_rule)
        self.assertEqual(type_rule.name, "type_text")
        self.assertTrue(type_rule.arguments["press_enter"])

    def test_email_draft_asks_details_then_composes_and_types_on_windows(self) -> None:
        """Verify brief holiday Gmail draft asks details first, then composes polished mail and types."""
        brief = detect_brief_email_draft_request("Draft a Gmail about tomorrow is a holiday")
        self.assertIsNotNone(brief)
        questions = build_email_detail_questions(brief["topic"], brief["recipient"])
        self.assertIn("occasion or reason", questions.lower())
        self.assertIsNone(
            detect_brief_email_draft_request("Open Gmail and draft a mail to a@b.com saying Hi there")
        )

        subject, body = build_professional_email_draft(
            topic="tomorrow is a holiday",
            details="Sankranti festival, classes resume Monday, thanks Sai",
            recipient="team@example.com",
        )
        self.assertIn("Holiday", subject)
        self.assertIn("I am writing to inform you", body)
        self.assertIn("Sankranti festival", body)
        self.assertIn("Sai", body)
        parsed_sub, parsed_body = parse_ai_email_draft("Subject: Office Closed\n\nHello Team,\nClosed.", "Fallback")
        self.assertEqual(parsed_sub, "Office Closed")
        self.assertIn("Hello Team", parsed_body)

        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "quadris.db"
            initialize_database(db_path)
            events: list[dict[str, object]] = []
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
                emit_event=events.append,
            )
            with patch("interface.dashboard.webbrowser.open") as mock_open, patch(
                "interface.dashboard.sys.platform", "win32"
            ), patch("interface.dashboard.time.sleep"), patch(
                "interface.dashboard.win_read_active_window",
                return_value={"ok": True, "hasPassword": False, "title": "Gmail"},
            ), patch(
                "interface.dashboard.type_text_human",
                return_value={"ok": True, "message": "Typed naturally."},
            ) as mock_type, patch(
                "interface.dashboard.win_press_key",
                return_value={"ok": True},
            ):
                handled_1 = bridge._handle_interactive_email_draft(1, "Draft a Gmail about tomorrow is a holiday")
                self.assertTrue(handled_1)
                self.assertEqual(mock_open.call_count, 0)
                self.assertTrue(
                    any("occasion or reason" in str(e.get("text", "")).lower() for e in events)
                )

                events.clear()
                handled_2 = bridge._handle_interactive_email_draft(
                    2,
                    "Sankranti festival, classes resume Monday, team@example.com, thanks Sai",
                )
                self.assertTrue(handled_2)
                mock_open.assert_called_once()
                opened_url = mock_open.call_args.args[0]
                self.assertIn("to=team%40example.com", opened_url)
                self.assertNotIn("body=", opened_url)
                self.assertEqual(mock_type.call_count, 2)
