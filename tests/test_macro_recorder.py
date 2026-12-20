"""Unit tests for Teach-by-Demonstration Macro Recorder across Windows and Android."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from api.call import handle_vercel_rpc
from config.settings import Settings
from core.ai_connector import MockConnector
from core.brain import Brain
from core.macro_recorder import (
    MacroRecorder,
    is_cancel_macro_command,
    is_stop_macro_command,
    parse_start_macro_command,
)
from database.database import initialize_database
from interface.dashboard import QuadrisBridge
from interface.web_server import ALLOWED_BRIDGE_METHODS
from safety.action_log import ActionLog


class TestMacroRecorder(unittest.TestCase):
    """Tests for macro command parsing, secret filtering, bridge persistence, and API save."""

    def test_parsers_and_secret_filtering(self) -> None:
        """Verify start/stop/cancel parsing and refusal to record secrets."""
        self.assertEqual(parse_start_macro_command("watch me do Morning Setup"), "Morning Setup")
        self.assertEqual(parse_start_macro_command("record macro Study"), "Study")
        self.assertTrue(is_stop_macro_command("stop recording"))
        self.assertTrue(is_cancel_macro_command("cancel recording"))

        rec = MacroRecorder()
        self.assertTrue(rec.start("Demo")["ok"])
        self.assertTrue(rec.record_step("open youtube"))
        self.assertFalse(rec.record_step("password=secret123"))
        stopped = rec.stop()
        self.assertEqual(stopped["steps"], ["open youtube"])

    def test_bridge_and_vercel_save_recorded_macro_as_routine(self) -> None:
        """Verify recorded steps save straight into Quick Routines on both Windows and API."""
        self.assertIn("get_macro_recording_status", ALLOWED_BRIDGE_METHODS)

        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "quadris.db"
            initialize_database(db_path)
            settings = Settings(allowed_folders=[tmp_dir], device_authorized=True)
            log = ActionLog(db_path=db_path)
            brain = Brain(MockConnector(), settings, confirm_fn=lambda t, a: False, action_logger=log.record, db_path=db_path)
            bridge = QuadrisBridge(settings, brain, log, db_path=db_path)

            self.assertTrue(bridge._handle_macro_recording_command("watch me do Coding"))
            self.assertFalse(bridge._handle_macro_recording_command("open youtube"))
            self.assertFalse(bridge._handle_macro_recording_command("open github"))
            self.assertTrue(bridge._handle_macro_recording_command("stop recording"))

            routines = bridge.list_routines()
            self.assertEqual(len(routines), 1)
            self.assertEqual(routines[0]["name"], "Coding")
            self.assertEqual(routines[0]["steps"], ["open youtube", "open github"])

        _, start_res = handle_vercel_rpc("send_message", ["watch me do Morning", [], {}])
        self.assertIn("Recording macro 'Morning'", start_res["result"]["reply"])
        history = [
            {"role": "user", "content": "watch me do Morning"},
            {"role": "assistant", "content": start_res["result"]["reply"]},
            {"role": "user", "content": "open youtube"},
            {"role": "user", "content": "open gmail"},
        ]
        _, stop_res = handle_vercel_rpc("send_message", ["stop recording", history, {}])
        self.assertEqual(
            stop_res["result"]["routine_saved"],
            {"name": "Morning", "steps": ["open youtube", "open gmail"]},
        )
