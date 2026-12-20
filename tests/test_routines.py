"""Unit tests for custom quick routines, scheduled reminders, SQLite persistence, and RPC integration."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from api.call import handle_vercel_rpc
from config.settings import Settings
from core.ai_connector import MockConnector
from core.brain import Brain
from core.routines import (
    find_routine_by_name,
    parse_list_command,
    parse_reminder_command,
    parse_run_routine_command,
    parse_save_routine_command,
)
from database.database import (
    delete_reminder,
    delete_routine,
    initialize_database,
    list_reminders,
    list_routines,
    mark_reminder_done,
    upsert_reminder,
    upsert_routine,
)
from interface.dashboard import QuadrisBridge
from safety.action_log import ActionLog


class TestRoutinesAndReminders(unittest.TestCase):
    """Tests for routine/reminder parsing, SQLite CRUD, bridge execution, and Vercel RPC."""

    def test_parse_save_run_and_list_commands(self) -> None:
        """Verify natural language parsing for saving, running, and listing routines/reminders."""
        saved = parse_save_routine_command("Hey Quadris, save routine Morning: open youtube; open gmail")
        self.assertIsNotNone(saved)
        assert saved is not None
        self.assertEqual(saved["name"], "Morning")
        self.assertEqual(saved["steps"], ["open youtube", "open gmail"])

        self.assertEqual(parse_run_routine_command("run morning routine"), "morning")
        self.assertEqual(parse_run_routine_command("run routine Study"), "Study")
        self.assertEqual(parse_list_command("show my routines"), "routines")
        self.assertEqual(parse_list_command("list reminders"), "reminders")
        self.assertIsNotNone(find_routine_by_name([saved], "morning"))

    def test_parse_relative_and_clock_reminders(self) -> None:
        """Verify relative ('in 10 minutes') and absolute ('at 7 PM') reminders."""
        now = datetime(2026, 12, 20, 9, 0, 0, tzinfo=timezone.utc)
        rel = parse_reminder_command("remind me in 10 minutes to drink water", now_dt=now)
        self.assertIsNotNone(rel)
        assert rel is not None
        self.assertEqual(rel["title"], "drink water")
        self.assertIn("09:10:00", rel["due_at"])

        abs_pm = parse_reminder_command("remind me at 7 PM to study", now_dt=now)
        self.assertIsNotNone(abs_pm)
        assert abs_pm is not None
        self.assertEqual(abs_pm["title"], "study")
        self.assertIn("19:00:00", abs_pm["due_at"])

        past_clock = parse_reminder_command("remind me at 8:30 am to check mail", now_dt=now)
        self.assertIsNotNone(past_clock)
        assert past_clock is not None
        self.assertIn("2026-12-21T08:30:00", past_clock["due_at"])

    def test_sqlite_routines_and_reminders_crud(self) -> None:
        """Verify SQLite round-trip CRUD for routines and reminders."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "quadris.db"
            initialize_database(db_path)

            upsert_routine(db_path, {"id": "study", "name": "Study", "steps": ["open docs", "open chrome"]})
            self.assertEqual(len(list_routines(db_path)), 1)
            self.assertTrue(delete_routine(db_path, "study"))
            self.assertEqual(len(list_routines(db_path)), 0)

            upsert_reminder(
                db_path,
                {"id": "rem_1", "title": "Revise OS", "due_at": "2026-12-20T19:00:00+00:00", "done": False},
            )
            self.assertFalse(list_reminders(db_path)[0]["done"])
            self.assertTrue(mark_reminder_done(db_path, "rem_1", True))
            self.assertTrue(list_reminders(db_path)[0]["done"])
            self.assertTrue(delete_reminder(db_path, "rem_1"))
            self.assertEqual(len(list_reminders(db_path)), 0)

    def test_bridge_and_vercel_rpc_handle_routines_and_reminders(self) -> None:
        """Verify both Desktop QuadrisBridge and Vercel RPC return structured routine/reminder results."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "quadris.db"
            events: list[dict[str, object]] = []
            bridge = QuadrisBridge(
                settings=Settings(db_path=str(db_path)),
                brain=Brain(connector=MockConnector(), settings=Settings(), db_path=db_path),
                action_log=ActionLog(db_path=db_path),
                db_path=db_path,
                emit_event=events.append,
            )
            bridge.unlock_app("vrhs.sai.ai.2026-2027")
            self.assertTrue(bridge._handle_routine_or_reminder_chat("save routine Work: open github; open gmail"))
            self.assertEqual(len(bridge.list_routines()), 1)
            self.assertTrue(bridge._handle_routine_or_reminder_chat("remind me in 15 minutes to submit report"))
            self.assertEqual(len(bridge.list_reminders()), 1)

            with patch("interface.dashboard.sync_state_with_supabase", return_value={
                "sessions": [],
                "memory_facts": [],
                "routines": bridge.list_routines(),
                "reminders": bridge.list_reminders(),
                "updated_at": "2026-12-20T09:00:00Z",
            }):
                sync_res = bridge.sync_with_cloud()
            self.assertTrue(sync_res["ok"])
            self.assertEqual(len(sync_res["routines"]), 1)
            self.assertEqual(len(sync_res["reminders"]), 1)

        _, save_res = handle_vercel_rpc(
            "send_message",
            ["save routine Morning: open youtube; open gmail", [], {}],
        )
        self.assertTrue(save_res["result"]["ok"])
        saved_rt = save_res["result"]["routine_saved"]
        self.assertEqual(saved_rt["name"], "Morning")

        _, run_res = handle_vercel_rpc(
            "send_message",
            ["run morning routine", [], {"routines": [saved_rt]}],
        )
        self.assertTrue(run_res["result"]["ok"])
        self.assertEqual(run_res["result"]["run_routine_steps"], ["open youtube", "open gmail"])

        _, rem_res = handle_vercel_rpc(
            "send_message",
            ["remind me in 5 minutes to drink water", [], {}],
        )
        self.assertTrue(rem_res["result"]["ok"])
        self.assertEqual(rem_res["result"]["created_reminder"]["title"], "drink water")
