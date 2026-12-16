"""Unit tests for safety/action_log.py."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

from safety.action_log import ActionLog


class TestActionLog(unittest.TestCase):
    """Tests for recording time, tool, arguments, decision, and result."""

    def test_record_and_recent_actions_in_memory(self) -> None:
        """Verify logged entries store timestamp, tool, arguments, status, and result."""
        log = ActionLog()
        log.record("open_application", {"name": "Notepad"}, True, "ok", "Opened Notepad.")
        log.record("create_folder", {"path": "Documents/Demo"}, False, "cancelled", "Cancelled.")

        recent = log.recent(limit=10)
        self.assertEqual(len(recent), 2)
        self.assertEqual(recent[0]["tool"], "open_application")
        self.assertEqual(recent[0]["arguments"], {"name": "Notepad"})
        self.assertEqual(recent[0]["result"], "Opened Notepad.")
        self.assertTrue(recent[0]["timestamp"])
        self.assertEqual(recent[1]["status"], "cancelled")
        self.assertFalse(recent[1]["approved"])

    def test_record_persists_to_jsonl_file(self) -> None:
        """Verify ActionLog writes entries cleanly to a file when log_path is given."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            log_file = Path(tmp_dir) / "actions.jsonl"
            writer_log = ActionLog(log_path=log_file)
            writer_log.record("web_search", {"query": "python"}, True, "ok", "Opened search.")

            reader_log = ActionLog(log_path=log_file)
            entries = reader_log.recent(limit=5)
            self.assertEqual(len(entries), 1)
            self.assertEqual(entries[0]["tool"], "web_search")

            raw_line = json.loads(log_file.read_text(encoding="utf-8").strip())
            self.assertEqual(raw_line["result"], "Opened search.")
