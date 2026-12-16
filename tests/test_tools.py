"""Unit tests for core/tools.py."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from config.settings import Settings
from core.tools import (
    execute_tool_safely,
    get_approved_tools,
    get_tool_spec,
    match_rule_command,
)
from safety.action_log import ActionLog


class TestTools(unittest.TestCase):
    """Tests for approved v1 tools, rule matching, safety gating, and cancel handling."""

    def test_get_approved_tools_and_no_delete_or_terminal(self) -> None:
        """Verify exactly the 4 approved v1 tools exist and no delete/terminal tool exists."""
        names = {tool["name"] for tool in get_approved_tools()}
        self.assertEqual(
            names,
            {"open_application", "search_files", "create_folder", "web_search"},
        )
        self.assertIsNone(get_tool_spec("delete_file"))
        self.assertIsNone(get_tool_spec("run_terminal"))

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
            target = str(Path(tmp_dir) / "NewFolder")
            settings = Settings(allowed_folders=[tmp_dir])
            log = ActionLog()
            ran = []

            def fake_create(args: dict[str, object], cfg: Settings) -> dict[str, object]:
                ran.append(args)
                return {"ok": True, "message": "Created."}

            result = execute_tool_safely(
                tool_name="create_folder",
                arguments={"path": target},
                settings=settings,
                handlers={"create_folder": fake_create},
                confirm_fn=lambda name, args: False,
                action_log=log,
            )

            self.assertFalse(result["ok"])
            self.assertEqual(result["status"], "cancelled")
            self.assertEqual(ran, [])
            entries = log.recent()
            self.assertEqual(len(entries), 1)
            self.assertEqual(entries[0]["status"], "cancelled")
            self.assertFalse(entries[0]["approved"])

    def test_approved_tool_runs_and_logs_result(self) -> None:
        """Verify valid and confirmed tool executes handler and logs outcome."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            target = str(Path(tmp_dir) / "NewFolder")
            settings = Settings(allowed_folders=[tmp_dir])
            log = ActionLog()

            result = execute_tool_safely(
                tool_name="create_folder",
                arguments={"path": target},
                settings=settings,
                handlers={
                    "create_folder": lambda args, cfg: {"ok": True, "message": f"Created {args['path']}"}
                },
                confirm_fn=lambda name, args: True,
                action_log=log,
            )

            self.assertTrue(result["ok"])
            self.assertEqual(result["status"], "ok")
            self.assertIn("Created", result["message"])
            entries = log.recent()
            self.assertEqual(len(entries), 1)
            self.assertEqual(entries[0]["tool"], "create_folder")
            self.assertTrue(entries[0]["approved"])
            self.assertEqual(entries[0]["status"], "ok")
