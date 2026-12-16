"""Headless PySide6 unit tests for interface/dashboard.py."""

from __future__ import annotations

import os
from pathlib import Path
import tempfile
import time
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from config.settings import Settings
from core.ai_connector import MockConnector
from core.brain import Brain
from interface.dashboard import AppStatus, QuadrisDashboard
from safety.action_log import ActionLog
from voice.text_to_speech import SpeechSpeaker


class _FakeSpeaker(SpeechSpeaker):
    """Silent test speaker tracking speak/stop calls."""

    def __init__(self) -> None:
        super().__init__(muted=False)
        self.stopped = False

    def stop(self) -> None:
        self.stopped = True


class TestDashboard(unittest.TestCase):
    """Tests for main window layout, Enter-to-send, busy lock, Stop, confirmation, and history."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def _wait_until_ready(self, dashboard: QuadrisDashboard, timeout_sec: float = 2.0) -> None:
        deadline = time.monotonic() + timeout_sec
        while time.monotonic() < deadline:
            self.app.processEvents()
            if not dashboard._busy:
                return
            time.sleep(0.01)

    def test_enter_sends_ignores_empty_and_updates_chat(self) -> None:
        """Verify Enter sends non-empty messages, ignores blanks, and displays user + reply."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "quadris.db"
            settings = Settings(allowed_folders=[tmp_dir], voice_muted=True)
            connector = MockConnector()
            connector.queue_text("Hi there!")
            action_log = ActionLog(db_path=db_path)
            brain = Brain(
                connector=connector,
                settings=settings,
                action_logger=action_log.record,
                db_path=db_path,
            )

            dashboard = QuadrisDashboard(
                settings=settings,
                brain=brain,
                action_log=action_log,
                speaker=_FakeSpeaker(),
                db_path=db_path,
            )

            # Empty input must be ignored when Enter is pressed.
            dashboard.input_box.setText("   ")
            dashboard.input_box.returnPressed.emit()
            self.app.processEvents()
            self.assertEqual(dashboard.chat_transcript.toPlainText().strip(), "")

            dashboard.input_box.setText("Hello Quadris")
            dashboard.input_box.returnPressed.emit()
            self._wait_until_ready(dashboard)

            transcript = dashboard.chat_transcript.toPlainText()
            self.assertIn("You:", transcript)
            self.assertIn("Hello Quadris", transcript)
            self.assertIn("Quadris:", transcript)
            self.assertIn("Hi there!", transcript)
            self.assertEqual(dashboard.status_label.text(), AppStatus.READY.value)

    def test_stop_cancels_speech_and_pending_request_and_confirmation_respects_no(self) -> None:
        """Verify Stop cancels speaker & busy state, and confirmation dialog denies safely."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "quadris.db"
            settings = Settings(allowed_folders=[tmp_dir], voice_muted=True)
            connector = MockConnector()
            action_log = ActionLog(db_path=db_path)
            speaker = _FakeSpeaker()

            holder: dict[str, QuadrisDashboard] = {}
            brain = Brain(
                connector=connector,
                settings=settings,
                confirm_fn=lambda tool, args: holder["dash"].request_user_confirmation(tool, args),
                action_logger=action_log.record,
                db_path=db_path,
            )
            dashboard = QuadrisDashboard(
                settings=settings,
                brain=brain,
                action_log=action_log,
                speaker=speaker,
                db_path=db_path,
                confirm_dialog_fn=lambda summary: False,
            )
            holder["dash"] = dashboard

            target = Path(tmp_dir) / "BlockedFolder"
            connector.queue_tool_request("create_folder", {"path": str(target)})
            connector.queue_text("Cancelled folder creation.")
            dashboard.input_box.setText("create folder")
            dashboard.on_send_clicked()
            self._wait_until_ready(dashboard)

            self.assertFalse(target.exists())
            self.assertGreaterEqual(dashboard.action_log_list.count(), 1)

            dashboard._set_busy(True)
            dashboard.on_stop_clicked()
            self.assertTrue(speaker.stopped)
            self.assertFalse(dashboard._busy)
            self.assertTrue(dashboard.send_button.isEnabled())
            self.assertEqual(dashboard.status_label.text(), AppStatus.READY.value)

    def test_save_history_switch_toggles_brain_setting(self) -> None:
        """Verify Save History checkbox updates settings and Brain persistence flag."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "quadris.db"
            settings = Settings(allowed_folders=[tmp_dir], voice_muted=True)
            action_log = ActionLog(db_path=db_path)
            brain = Brain(connector=MockConnector(), settings=settings, db_path=db_path)
            dashboard = QuadrisDashboard(
                settings=settings,
                brain=brain,
                action_log=action_log,
                speaker=_FakeSpeaker(),
                db_path=db_path,
            )

            dashboard.save_history_switch.setChecked(False)
            self.app.processEvents()
            self.assertFalse(settings.save_history_enabled)
