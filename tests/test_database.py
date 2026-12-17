"""Unit tests for database/database.py using a temporary SQLite database."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from database.database import (
    DatabaseSecurityError,
    delete_conversation_history,
    fetch_action_records,
    fetch_all_conversation,
    fetch_cloud_usage,
    fetch_recent_conversation,
    initialize_database,
    load_settings_from_db,
    record_cloud_usage,
    reset_cloud_usage,
    save_action_record,
    save_conversation_message,
    save_settings_to_db,
)
from safety.action_log import ActionLog


class TestDatabase(unittest.TestCase):
    """Tests for SQLite persistence of conversation history, settings, and action logs."""

    def test_initialize_and_action_records_round_trip(self) -> None:
        """Verify action records save and fetch cleanly from a temporary SQLite database."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "test_quadris.db"
            initialize_database(db_path)

            action_log = ActionLog(db_path=db_path)
            action_log.record("open_application", {"name": "Notepad"}, True, "ok", "Opened Notepad.")
            save_action_record(
                db_path,
                {
                    "tool": "create_folder",
                    "arguments": {"path": "Documents/Demo"},
                    "approved": False,
                    "status": "cancelled",
                    "result": "Cancelled by user.",
                },
            )

            records = fetch_action_records(db_path, limit=10)
            self.assertEqual(len(records), 2)
            self.assertEqual(records[0]["tool"], "open_application")
            self.assertTrue(records[0]["approved"])
            self.assertEqual(records[1]["tool"], "create_folder")
            self.assertFalse(records[1]["approved"])

    def test_conversation_history_recent_limit_view_and_delete(self) -> None:
        """Verify recent messages slice, full history view, and deletion."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "test_quadris.db"
            for idx in range(6):
                save_conversation_message(db_path, "user", f"msg {idx}")

            all_rows = fetch_all_conversation(db_path)
            self.assertEqual(len(all_rows), 6)

            recent_rows = fetch_recent_conversation(db_path, limit=3)
            self.assertEqual([r["content"] for r in recent_rows], ["msg 3", "msg 4", "msg 5"])

            deleted = delete_conversation_history(db_path)
            self.assertEqual(deleted, 6)
            self.assertEqual(fetch_all_conversation(db_path), [])

    def test_settings_round_trip(self) -> None:
        """Verify saving and loading settings in SQLite."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "test_quadris.db"
            save_settings_to_db(
                db_path,
                {"ai_provider": "mock", "history_limit": 30, "save_history_enabled": False},
            )
            loaded = load_settings_from_db(db_path)
            self.assertEqual(loaded["ai_provider"], "mock")
            self.assertEqual(loaded["history_limit"], 30)
            self.assertFalse(loaded["save_history_enabled"])

    def test_blocks_passwords_api_keys_and_audio(self) -> None:
        """Verify SQLite storage rejects passwords, API keys, and binary audio bytes."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "test_quadris.db"
            with self.assertRaises(DatabaseSecurityError):
                save_settings_to_db(db_path, {"api_key": "sk-secret"})
            with self.assertRaises(DatabaseSecurityError):
                save_settings_to_db(db_path, {"password": "hunter2"})
            with self.assertRaises(DatabaseSecurityError):
                save_action_record(
                    db_path,
                    {"tool": "voice", "arguments": {"audio_bytes": b"\x00\x01"}, "approved": True, "status": "ok"},
                )

    def test_cloud_usage_record_and_reset(self) -> None:
        """Verify SQLite Cloud API usage counters increment, capture rate headers, and reset."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "test_quadris.db"
            initial = fetch_cloud_usage(db_path)
            self.assertEqual(initial["requests_used"], 0)
            updated = record_cloud_usage(
                db_path,
                request_delta=2,
                units_delta=45,
                rate_limit=500,
                rate_remaining=498,
            )
            self.assertEqual(updated["requests_used"], 2)
            self.assertEqual(updated["total_units"], 45)
            self.assertEqual(updated["rate_limit"], 500)
            self.assertEqual(updated["rate_remaining"], 498)
            reset = reset_cloud_usage(db_path)
            self.assertEqual(reset["requests_used"], 0)
            self.assertEqual(reset["total_units"], 0)
            self.assertIsNone(reset["rate_limit"])
            with self.assertRaises(DatabaseSecurityError):
                save_conversation_message(db_path, "user", b"\x00\x01")  # type: ignore[arg-type]
