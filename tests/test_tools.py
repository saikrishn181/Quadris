"""Unit tests for core/tools.py."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from config.settings import Settings
from core.tools import (
    execute_tool_safely,
    get_approved_tools,
    get_default_handlers,
    get_tool_spec,
    match_rule_command,
)
from safety.action_log import ActionLog


class TestTools(unittest.TestCase):
    """Tests for approved v1 tools, rule matching, safety gating, and cancel handling."""

    def test_get_approved_tools_and_no_delete_or_terminal(self) -> None:
        """Verify only the approved tools exist and no delete/terminal tool exists."""
        names = {tool["name"] for tool in get_approved_tools()}
        self.assertEqual(
            names,
            {
                "open_application",
                "search_files",
                "create_folder",
                "web_search",
                "describe_webcam_expression",
            },
        )
        self.assertIsNone(get_tool_spec("delete_file"))
        self.assertIsNone(get_tool_spec("run_terminal"))
        self.assertEqual(set(get_default_handlers().keys()), names)

    def test_rule_command_matches_open_notepad_without_model(self) -> None:
        """Verify direct commands like 'open notepad' map to approved tool requests."""
        settings = Settings()
        req = match_rule_command("open notepad", settings)
        self.assertIsNotNone(req)
        self.assertEqual(req.name, "open_application")
        self.assertEqual(req.arguments, {"name": "Notepad"})

        self.assertIsNone(match_rule_command("open powershell", settings))

    def test_cancel_prevents_execution_and_logs_cancellation(self) -> None:
        """Verify cancelling confirmation stops execution and records the cancellation."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            target = Path(tmp_dir) / "NewFolder"
            settings = Settings(allowed_folders=[tmp_dir])
            log = ActionLog()

            result = execute_tool_safely(
                tool_name="create_folder",
                arguments={"path": str(target)},
                settings=settings,
                confirm_fn=lambda name, args: False,
                action_log=log,
            )

            self.assertFalse(result["ok"])
            self.assertEqual(result["status"], "cancelled")
            self.assertFalse(target.exists())
            entries = log.recent()
            self.assertEqual(len(entries), 1)
            self.assertEqual(entries[0]["status"], "cancelled")
            self.assertFalse(entries[0]["approved"])

    def test_approved_tool_runs_default_computer_handler_and_logs_result(self) -> None:
        """Verify valid and confirmed create_folder creates the folder on disk and logs it."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            target = Path(tmp_dir) / "NewFolder"
            settings = Settings(allowed_folders=[tmp_dir])
            log = ActionLog()

            result = execute_tool_safely(
                tool_name="create_folder",
                arguments={"path": str(target)},
                settings=settings,
                confirm_fn=lambda name, args: True,
                action_log=log,
            )

            self.assertTrue(result["ok"])
            self.assertEqual(result["status"], "ok")
            self.assertTrue(target.is_dir())
            entries = log.recent()
            self.assertEqual(len(entries), 1)
            self.assertEqual(entries[0]["tool"], "create_folder")
            self.assertTrue(entries[0]["approved"])
            self.assertEqual(entries[0]["status"], "ok")
