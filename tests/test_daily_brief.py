"""Unit tests for Personal Daily Brief mode across Windows, Web, and Android API."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import tempfile
import unittest

from api.call import handle_vercel_rpc
from config.settings import Settings
from core.ai_connector import MockConnector
from core.brain import Brain
from core.daily_brief import build_daily_brief, is_daily_brief_request
from database.database import initialize_database
from interface.dashboard import INDEX_HTML_PATH, QuadrisBridge
from interface.web_server import ALLOWED_BRIDGE_METHODS
from safety.action_log import ActionLog


class TestDailyBrief(unittest.TestCase):
    """Tests for trigger detection, brief formatting, desktop bridge RPC, and Vercel API."""

    def test_trigger_phrases_and_formatter(self) -> None:
        """Verify exact requested phrases match and brief separates today vs upcoming items."""
        for phrase in (
            "Give me today's brief",
            "What are the today?",
            "What's on today?",
            "Good morning Quadris",
            "daily brief",
            "brief me",
        ):
            self.assertTrue(is_daily_brief_request(phrase), f"Should match: {phrase}")
        self.assertFalse(is_daily_brief_request("open youtube"))
        self.assertFalse(is_daily_brief_request("draft a gmail about holiday"))

        now = datetime(2026, 12, 20, 9, 30)
        text = build_daily_brief(
            reminders=[
                {"title": "Standup", "due_at": "2026-12-20T10:15", "done": False},
                {"title": "Finished task", "due_at": "2026-12-20T08:00", "done": True},
                {"title": "Pay rent", "due_at": "2026-12-25T09:00", "done": False},
            ],
            routines=[{"name": "Morning", "steps": ["open gmail"]}],
            chats=[{"title": "Project Plan"}],
            memory_facts=[{"key": "friend_email", "value": "a@example.com"}],
            now=now,
        )
        self.assertIn("Good morning!", text)
        self.assertIn("Standup (10:15)", text)
        self.assertNotIn("Finished task", text)
        self.assertIn("Morning", text)
        self.assertIn("Project Plan", text)
        self.assertIn("1 more reminder", text)

    def test_bridge_and_vercel_daily_brief(self) -> None:
        """Verify QuadrisBridge.get_daily_brief, allowlist, Vercel API, and UI button."""
        self.assertIn("get_daily_brief", ALLOWED_BRIDGE_METHODS)
        self.assertNotIn("daily-brief-btn", INDEX_HTML_PATH.read_text(encoding="utf-8"))

        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "quadris.db"
            initialize_database(db_path)
            settings = Settings(allowed_folders=[tmp_dir], device_authorized=True)
            log = ActionLog(db_path=db_path)
            brain = Brain(MockConnector(), settings, confirm_fn=lambda t, a: False, action_logger=log.record, db_path=db_path)
            bridge = QuadrisBridge(settings, brain, log, db_path=db_path)
            bridge.save_routine("Work", ["open chrome"])
            res = bridge.get_daily_brief()
            self.assertTrue(res["ok"])
            self.assertIn("Work", res["brief"])

        _, api_res = handle_vercel_rpc(
            "send_message",
            [
                "What are the today?",
                [],
                {"routines": [{"name": "Study", "steps": ["open docs"]}], "reminders": []},
            ],
        )
        self.assertTrue(api_res["result"]["ok"])
        self.assertIn("Study", api_res["result"]["reply"])
