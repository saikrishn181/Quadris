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
                "open_website",
                "search_files",
                "create_folder",
                "create_note",
                "draft_email",
                "scan_device_programs",
                "web_search",
                "move_cursor",
                "click_screen",
                "type_text",
                "press_key",
                "scroll_screen",
                "read_active_window",
            },
        )
        self.assertIsNone(get_tool_spec("delete_file"))
        self.assertIsNone(get_tool_spec("run_terminal"))
        self.assertIsNone(get_tool_spec("run_command"))
        self.assertIsNone(get_tool_spec("shell"))
        self.assertEqual(set(get_default_handlers().keys()), names)

    def test_rule_command_matches_open_notepad_without_model(self) -> None:
        """Verify direct and polite app/website/search/folder commands map without an AI model."""
        settings = Settings()
        req = match_rule_command("open notepad", settings)
        self.assertIsNotNone(req)
        self.assertEqual(req.name, "open_application")
        self.assertEqual(req.arguments, {"name": "Notepad"})

        polite_app = match_rule_command("Hey Quadris, please can you open calc?", settings)
        self.assertIsNotNone(polite_app)
        self.assertEqual(polite_app.name, "open_application")
        self.assertEqual(polite_app.arguments, {"name": "Calculator"})

        chrome_app = match_rule_command("launch google chrome please", settings)
        self.assertIsNotNone(chrome_app)
        self.assertEqual(chrome_app.name, "open_application")
        self.assertEqual(chrome_app.arguments, {"name": "Chrome"})

        yt_req = match_rule_command("please open youtube", settings)
        self.assertIsNotNone(yt_req)
        self.assertEqual(yt_req.name, "open_website")
        self.assertEqual(yt_req.arguments, {"url": "https://www.youtube.com"})

        yt_search_req = match_rule_command("open youtube and search for AI", settings)
        self.assertIsNotNone(yt_search_req)
        self.assertEqual(yt_search_req.name, "open_website")
        self.assertEqual(
            yt_search_req.arguments,
            {"url": "https://www.youtube.com/results?search_query=AI"},
        )

        yt_search_alt = match_rule_command("search AI on youtube", settings)
        self.assertIsNotNone(yt_search_alt)
        self.assertEqual(yt_search_alt.name, "open_website")
        self.assertEqual(
            yt_search_alt.arguments,
            {"url": "https://www.youtube.com/results?search_query=AI"},
        )

        spotify_play = match_rule_command("open Spotify and play Kalyani song", settings)
        self.assertIsNotNone(spotify_play)
        self.assertEqual(spotify_play.name, "open_website")
        self.assertEqual(
            spotify_play.arguments,
            {"url": "https://open.spotify.com/search/Kalyani%20song"},
        )

        spotify_rev = match_rule_command("play Kalyani on Spotify", settings)
        self.assertIsNotNone(spotify_rev)
        self.assertEqual(spotify_rev.name, "open_website")
        self.assertEqual(
            spotify_rev.arguments,
            {"url": "https://open.spotify.com/search/Kalyani"},
        )

        gh_req = match_rule_command("visit github.com", settings)
        self.assertIsNotNone(gh_req)
        self.assertEqual(gh_req.name, "open_website")
        self.assertEqual(gh_req.arguments, {"url": "https://github.com"})

        google_search = match_rule_command("google python 3.12", settings)
        self.assertIsNotNone(google_search)
        self.assertEqual(google_search.name, "web_search")
        self.assertEqual(google_search.arguments, {"query": "python 3.12"})

        folder_req = match_rule_command("create folder Documents/Notes", settings)
        self.assertIsNotNone(folder_req)
        self.assertEqual(folder_req.name, "create_folder")
        self.assertEqual(folder_req.arguments, {"path": "Documents/Notes"})

        self.assertIsNone(match_rule_command("open powershell", settings))
        self.assertIsNone(match_rule_command("open powershell.exe", settings))

        email_req = match_rule_command(
            "Open Gmail and draft a mail to alice@example.com saying Hi Alice",
            settings,
        )
        self.assertIsNotNone(email_req)
        self.assertEqual(email_req.name, "draft_email")
        self.assertEqual(email_req.arguments["to"], "alice@example.com")
        self.assertEqual(email_req.arguments["body"], "Hi Alice")

        write_mail_req = match_rule_command(
            "Open Gmail and write a mail to friend@example.com about that Quadris project succeeded",
            settings,
        )
        self.assertIsNotNone(write_mail_req)
        self.assertEqual(write_mail_req.name, "draft_email")
        self.assertEqual(write_mail_req.arguments["to"], "friend@example.com")
        self.assertEqual(write_mail_req.arguments["body"], "Quadris project succeeded")

        note_req = match_rule_command(
            "Open Notepad and create a note: vegetable list: 1 kg tomatoes, 1 kg brinjal, 1 kg bottle gourd",
            settings,
        )
        self.assertIsNotNone(note_req)
        self.assertEqual(note_req.name, "create_note")
        self.assertEqual(note_req.arguments["title"], "vegetable list")
        self.assertIn("1 kg tomatoes", note_req.arguments["content"])

        scan_req = match_rule_command("scan installed programs", settings)
        self.assertIsNotNone(scan_req)
        self.assertEqual(scan_req.name, "scan_device_programs")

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
