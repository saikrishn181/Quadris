"""Simple, clean calm-dark PySide6 desktop window for Quadris v1."""

from __future__ import annotations

from collections.abc import Callable
from enum import Enum
import html
from pathlib import Path
import threading
from typing import Any

from PySide6.QtCore import QThread, Qt, Signal, Slot
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from config.settings import Settings, save_settings
from core.ai_connector import create_connector
from core.brain import Brain, BrainReply
from database.database import save_settings_to_db
from interface.settings import SettingsDialog
from safety.action_log import ActionLog
from voice.recorder import PushToTalkRecorder, RecorderError
from voice.speech_to_text import SpeechToTextEngine, TranscriptionResult
from voice.text_to_speech import SpeechSpeaker

DARK_STYLESHEET = """
QMainWindow, QDialog, QWidget {
    background-color: #14181F;
    color: #E6EDF3;
    font-family: "Segoe UI", "Inter", sans-serif;
    font-size: 13px;
}
QFrame#TopBar {
    background-color: #1A202B;
    border-bottom: 1px solid #2A3242;
}
QTextEdit, QPlainTextEdit, QListWidget, QLineEdit, QComboBox, QSpinBox {
    background-color: #1B212C;
    color: #E6EDF3;
    border: 1px solid #2C3545;
    border-radius: 6px;
    padding: 6px 8px;
}
QPushButton {
    background-color: #263142;
    color: #E6EDF3;
    border: 1px solid #36455D;
    border-radius: 6px;
    padding: 6px 12px;
}
QPushButton:hover {
    background-color: #303E54;
}
QPushButton:disabled {
    background-color: #1C222C;
    color: #6B778D;
    border-color: #252C38;
}
QPushButton#SendButton {
    background-color: #2B5B84;
    border-color: #3B73A3;
}
QPushButton#SendButton:hover {
    background-color: #356D9E;
}
QPushButton#StopButton {
    background-color: #6B2D36;
    border-color: #8A3A46;
}
QPushButton#StopButton:hover {
    background-color: #843742;
}
QPushButton#MicButton:checked {
    background-color: #8C3B2B;
    border-color: #C45B47;
}
"""


class AppStatus(str, Enum):
    """Visible operational states shown in the top bar."""

    READY = "Ready"
    LISTENING = "Listening"
    THINKING = "Thinking"
    SPEAKING = "Speaking"
    ERROR = "Error"


_STATUS_COLORS = {
    AppStatus.READY: "#6EE7B7",
    AppStatus.LISTENING: "#FCD34D",
    AppStatus.THINKING: "#93C5FD",
    AppStatus.SPEAKING: "#A7F3D0",
    AppStatus.ERROR: "#FCA5A5",
}


class _BrainWorkerThread(QThread):
    """Runs Brain.ask(text) in a dedicated background QThread."""

    reply_ready = Signal(int, object)
    failed = Signal(int, str)

    def __init__(self, request_id: int, brain: Brain, user_text: str) -> None:
        super().__init__()
        self._request_id = request_id
        self._brain = brain
        self._user_text = user_text

    def run(self) -> None:
        """Execute Brain turn off the GUI thread."""
        try:
            reply = self._brain.ask(self._user_text)
        except Exception as exc:
            self.failed.emit(self._request_id, str(exc))
            return
        self.reply_ready.emit(self._request_id, reply)


def format_model_label(settings: Settings) -> str:
    """Build a readable model label for the top bar."""
    if settings.ai_provider == "ollama":
        model_name = settings.ollama_model or "not selected"
        return f"Model: ollama ({model_name})"
    return f"Model: {settings.ai_provider}"


def format_confirmation_text(tool_name: str, arguments: dict[str, Any]) -> str:
    """Format an exact, plain-English action summary for confirmation."""
    if tool_name == "create_folder":
        return f"Allow Quadris to create this folder?\n\nPath: {arguments.get('path', '')}"
    args_preview = ", ".join(f"{k}={v!r}" for k, v in arguments.items())
    return f"Allow Quadris to run '{tool_name}'?\n\nArguments: {args_preview or '(none)'}"


class HistoryViewerDialog(QDialog):
    """Modal dialog displaying saved SQLite conversation history."""

    def __init__(self, entries: list[dict[str, Any]], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Saved Conversation History")
        self.resize(620, 440)
        layout = QVBoxLayout(self)

        self.viewer = QPlainTextEdit(self)
        self.viewer.setReadOnly(True)
        if not entries:
            self.viewer.setPlainText("No saved conversation history.")
        else:
            lines = [
                f"[{item.get('timestamp', '')}] {str(item.get('role', '')).upper()}: {item.get('content', '')}"
                for item in entries
            ]
            self.viewer.setPlainText("\n\n".join(lines))
        layout.addWidget(self.viewer)

        close_btn = QPushButton("Close", self)
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignRight)


class QuadrisDashboard(QMainWindow):
    """Main Quadris desktop window with chat, push-to-talk voice, action log, and settings."""

    _confirm_signal = Signal(str, object)
    _stt_done_signal = Signal(int, object)
    _stt_error_signal = Signal(int, str)
    _tts_done_signal = Signal(int)
    _tts_error_signal = Signal(int, str)

    def __init__(
        self,
        settings: Settings,
        brain: Brain,
        action_log: ActionLog,
        recorder: PushToTalkRecorder | None = None,
        stt_engine: SpeechToTextEngine | None = None,
        speaker: SpeechSpeaker | None = None,
        config_path: Path | None = None,
        db_path: Path | None = None,
        confirm_dialog_fn: Callable[[str], bool] | None = None,
        connector_factory: Callable[[Settings], Any] | None = None,
    ) -> None:
        """Initialize the main window with wired core, database, and voice components."""
        super().__init__()
        self._settings = settings
        self._brain = brain
        self._action_log = action_log
        self._recorder = recorder or PushToTalkRecorder()
        self._stt_engine = stt_engine or SpeechToTextEngine(model_size=settings.stt_model_size)
        self._speaker = speaker or SpeechSpeaker(
            speed=settings.voice_speed,
            muted=settings.voice_muted,
        )
        self._config_path = config_path
        self._db_path = db_path
        self._confirm_dialog_fn = confirm_dialog_fn
        self._connector_factory = connector_factory or create_connector

        self._busy = False
        self._request_counter = 0
        self._cancelled_requests: set[int] = set()
        self._active_confirm_events: list[tuple[threading.Event, dict[str, bool]]] = []
        self._stt_cancel_event = threading.Event()
        self._worker_threads: list[_BrainWorkerThread] = []

        self.setWindowTitle("Quadris")
        self.resize(1040, 680)
        self.setMinimumSize(780, 520)
        self.setStyleSheet(DARK_STYLESHEET)

        self._confirm_signal.connect(self._handle_confirmation_on_ui_thread)
        self._stt_done_signal.connect(self._on_stt_completed)
        self._stt_error_signal.connect(self._on_stt_failed)
        self._tts_done_signal.connect(self._on_tts_finished)
        self._tts_error_signal.connect(self._on_tts_failed)

        self._build_ui()
        self.refresh_action_log()
        self.set_status(AppStatus.READY)

    def _build_ui(self) -> None:
        """Build top bar, chat + action log splitter, and bottom controls."""
        central = QWidget(self)
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(12, 10, 12, 12)
        root.setSpacing(10)

        top_bar = QWidget(self)
        top_bar.setObjectName("TopBar")
        top_layout = QHBoxLayout(top_bar)
        top_layout.setContentsMargins(6, 4, 6, 8)
        top_layout.setSpacing(12)

        self.title_label = QLabel("Quadris", self)
        self.title_label.setStyleSheet("font-size: 18px; font-weight: 700; color: #F0F6FC;")
        self.model_label = QLabel(format_model_label(self._settings), self)
        self.model_label.setStyleSheet("color: #9FB0C7;")
        self.status_label = QLabel(AppStatus.READY.value, self)

        self.save_history_switch = QCheckBox("Save History", self)
        self.save_history_switch.setChecked(self._settings.save_history_enabled)
        self.view_history_button = QPushButton("View History", self)
        self.delete_history_button = QPushButton("Delete History", self)
        self.settings_button = QPushButton("Settings", self)

        top_layout.addWidget(self.title_label)
        top_layout.addWidget(self.model_label)
        top_layout.addWidget(self.status_label)
        top_layout.addStretch(1)
        top_layout.addWidget(self.save_history_switch)
        top_layout.addWidget(self.view_history_button)
        top_layout.addWidget(self.delete_history_button)
        top_layout.addWidget(self.settings_button)
        root.addWidget(top_bar)

        splitter = QSplitter(Qt.Orientation.Horizontal, self)

        chat_container = QWidget(self)
        chat_layout = QVBoxLayout(chat_container)
        chat_layout.setContentsMargins(0, 0, 0, 0)
        chat_layout.setSpacing(6)

        self.recording_banner = QLabel(
            "● RECORDING (Push-to-Talk ON) — Click Microphone again to transcribe",
            self,
        )
        self.recording_banner.setStyleSheet(
            "background-color: #5C2318; color: #FDE68A; padding: 6px 10px; border-radius: 6px; font-weight: 600;"
        )
        self.recording_banner.setVisible(False)
        chat_layout.addWidget(self.recording_banner)

        self.chat_transcript = QTextEdit(self)
        self.chat_transcript.setReadOnly(True)
        chat_layout.addWidget(self.chat_transcript)
        splitter.addWidget(chat_container)

        log_panel = QWidget(self)
        log_layout = QVBoxLayout(log_panel)
        log_layout.setContentsMargins(0, 0, 0, 0)
        log_layout.setSpacing(6)
        log_header = QLabel("Action Log", self)
        log_header.setStyleSheet("font-weight: 600; color: #C2D0E0;")
        self.action_log_list = QListWidget(self)
        log_layout.addWidget(log_header)
        log_layout.addWidget(self.action_log_list)
        splitter.addWidget(log_panel)

        splitter.setSizes([720, 300])
        root.addWidget(splitter, stretch=1)

        bottom_bar = QHBoxLayout()
        bottom_bar.setSpacing(8)

        self.input_box = QLineEdit(self)
        self.input_box.setPlaceholderText("Type a command or message and press Enter...")

        self.send_button = QPushButton("Send", self)
        self.send_button.setObjectName("SendButton")

        self.mic_button = QPushButton("Microphone", self)
        self.mic_button.setObjectName("MicButton")
        self.mic_button.setCheckable(True)

        self.stop_button = QPushButton("Stop", self)
        self.stop_button.setObjectName("StopButton")

        bottom_bar.addWidget(self.input_box, stretch=1)
        bottom_bar.addWidget(self.send_button)
        bottom_bar.addWidget(self.mic_button)
        bottom_bar.addWidget(self.stop_button)
        root.addLayout(bottom_bar)

        self.input_box.returnPressed.connect(self.on_send_clicked)
        self.send_button.clicked.connect(self.on_send_clicked)
        self.mic_button.clicked.connect(self.on_mic_toggled)
        self.stop_button.clicked.connect(self.on_stop_clicked)
        self.settings_button.clicked.connect(self.on_open_settings)
        self.view_history_button.clicked.connect(self.on_view_history)
        self.delete_history_button.clicked.connect(self.on_delete_history)
        self.save_history_switch.toggled.connect(self.on_toggle_save_history)

    def closeEvent(self, event: QCloseEvent) -> None:
        """Stop active voice/workers cleanly before closing the window."""
        self.on_stop_clicked()
        for thread in list(self._worker_threads):
            thread.wait(1000)
        super().closeEvent(event)

    def set_status(self, status: AppStatus) -> None:
        """Update the visible top-bar status indicator."""
        color = _STATUS_COLORS.get(status, "#E6EDF3")
        self.status_label.setText(status.value)
        self.status_label.setStyleSheet(f"font-weight: 600; color: {color};")

    def _set_busy(self, busy: bool) -> None:
        """Disable Send while busy so duplicate requests cannot overlap."""
        self._busy = busy
        self.send_button.setEnabled(not busy)

    def append_chat_message(self, sender: str, text: str, is_error: bool = False) -> None:
        """Display a clearly styled user or Quadris message in the chat transcript."""
        escaped_sender = html.escape(sender)
        escaped_text = html.escape(text).replace("\n", "<br>")
        if sender == "You":
            bg = "#20344D"
            label_color = "#93C5FD"
            align = "right"
        elif is_error:
            bg = "#3D1F24"
            label_color = "#FCA5A5"
            align = "left"
        else:
            bg = "#1D2B2F"
            label_color = "#6EE7B7"
            align = "left"

        block = (
            f'<div align="{align}" style="margin: 6px 0;">'
            f'<div style="background-color:{bg}; padding: 8px 12px; border-radius: 8px; display: inline-block;">'
            f'<b style="color:{label_color};">{escaped_sender}:</b><br>'
            f'<span style="color:#E6EDF3;">{escaped_text}</span>'
            f"</div></div>"
        )
        self.chat_transcript.append(block)

    def refresh_action_log(self) -> None:
        """Reload recent entries from ActionLog into the side panel."""
        self.action_log_list.clear()
        for entry in self._action_log.recent(limit=50):
            ts = str(entry.get("timestamp", ""))[:19].replace("T", " ")
            tool = entry.get("tool", "")
            status = entry.get("status", "")
            result = entry.get("result", "")
            self.action_log_list.addItem(f"[{ts}] {tool} ({status}) — {result}")
        if self.action_log_list.count() > 0:
            self.action_log_list.scrollToBottom()

    def request_user_confirmation(self, tool_name: str, arguments: dict[str, Any]) -> bool:
        """Thread-safe confirmation hook called by Brain before sensitive tools."""
        summary = format_confirmation_text(tool_name, arguments)
        if QThread.currentThread() == self.thread():
            return self._show_confirmation_dialog(summary)

        wait_event = threading.Event()
        box: dict[str, bool] = {"approved": False}
        self._active_confirm_events.append((wait_event, box))
        self._confirm_signal.emit(summary, (wait_event, box))
        wait_event.wait()
        return box["approved"]

    def _show_confirmation_dialog(self, summary: str) -> bool:
        """Show confirmation dialog defaulting to No."""
        if self._confirm_dialog_fn is not None:
            return bool(self._confirm_dialog_fn(summary))

        msg = QMessageBox(self)
        msg.setIcon(QMessageBox.Icon.Question)
        msg.setWindowTitle("Confirm Action")
        msg.setText(summary)
        msg.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        msg.setDefaultButton(QMessageBox.StandardButton.No)
        return msg.exec() == QMessageBox.StandardButton.Yes

    @Slot(str, object)
    def _handle_confirmation_on_ui_thread(self, summary: str, payload: object) -> None:
        """Prompt user on the GUI thread and unblock the waiting Brain worker."""
        wait_event, box = payload  # type: ignore[misc]
        try:
            if not wait_event.is_set():
                box["approved"] = self._show_confirmation_dialog(summary)
        finally:
            wait_event.set()

    @Slot()
    def on_send_clicked(self) -> None:
        """Send non-empty user message to Brain on a background QThread."""
        if self._busy:
            return
        user_text = self.input_box.text().strip()
        if not user_text:
            return

        self.input_box.clear()
        self.append_chat_message("You", user_text)
        self._set_busy(True)
        self.set_status(AppStatus.THINKING)

        self._request_counter += 1
        req_id = self._request_counter

        worker_thread = _BrainWorkerThread(req_id, self._brain, user_text)
        worker_thread.reply_ready.connect(self._on_brain_finished)
        worker_thread.failed.connect(self._on_brain_failed)
        worker_thread.finished.connect(lambda: self._cleanup_worker(worker_thread))

        self._worker_threads.append(worker_thread)
        worker_thread.start()

    def _cleanup_worker(self, thread: _BrainWorkerThread) -> None:
        """Remove finished worker thread from tracking list."""
        self._worker_threads = [item for item in self._worker_threads if item is not thread]

    @Slot(int, object)
    def _on_brain_finished(self, request_id: int, reply_obj: object) -> None:
        """Handle BrainReply on the GUI thread, update Action Log, and speak reply."""
        self.refresh_action_log()
        if request_id in self._cancelled_requests:
            self._set_busy(False)
            self.set_status(AppStatus.READY)
            return

        reply: BrainReply = reply_obj  # type: ignore[assignment]
        self._set_busy(False)

        if not reply.ok:
            self.append_chat_message("Quadris", reply.text, is_error=True)
            self.set_status(AppStatus.ERROR)
            return

        self.append_chat_message("Quadris", reply.text, is_error=False)
        self._speak_reply_in_background(request_id, reply.text)

    @Slot(int, str)
    def _on_brain_failed(self, request_id: int, error_message: str) -> None:
        """Display plain-word error if background Brain worker raised unexpectedly."""
        self.refresh_action_log()
        self._set_busy(False)
        if request_id in self._cancelled_requests:
            self.set_status(AppStatus.READY)
            return
        self.append_chat_message("Quadris", f"Something went wrong: {error_message}", is_error=True)
        self.set_status(AppStatus.ERROR)

    def _speak_reply_in_background(self, request_id: int, text: str) -> None:
        """Speak assistant reply asynchronously unless muted or disabled."""
        if not self._settings.voice_enabled or self._settings.voice_muted:
            self.set_status(AppStatus.READY)
            return

        self.set_status(AppStatus.SPEAKING)
        self._speaker.speak_async(
            text,
            speed=self._settings.voice_speed,
            muted=self._settings.voice_muted,
            on_done=lambda: self._tts_done_signal.emit(request_id),
            on_error=lambda err: self._tts_error_signal.emit(request_id, err),
        )

    @Slot(int)
    def _on_tts_finished(self, request_id: int) -> None:
        """Return to Ready once spoken reply ends."""
        if not self._busy and not self._recorder.is_recording:
            self.set_status(AppStatus.READY)

    @Slot(int, str)
    def _on_tts_failed(self, request_id: int, error_text: str) -> None:
        """Surface plain-word TTS errors without crashing."""
        self.append_chat_message("Quadris", error_text, is_error=True)
        self.set_status(AppStatus.ERROR)

    @Slot()
    def on_mic_toggled(self) -> None:
        """Handle push-to-talk Microphone toggle ON/OFF."""
        if self.mic_button.isChecked():
            try:
                self._recorder.start()
            except RecorderError as exc:
                self.mic_button.setChecked(False)
                self.recording_banner.setVisible(False)
                self.append_chat_message("Quadris", str(exc), is_error=True)
                self.set_status(AppStatus.ERROR)
                return

            self.recording_banner.setVisible(True)
            self.set_status(AppStatus.LISTENING)
            return

        self.recording_banner.setVisible(False)
        audio_array = self._recorder.stop_array()
        self._stt_cancel_event.clear()
        self._request_counter += 1
        req_id = self._request_counter
        self.set_status(AppStatus.THINKING)

        self._stt_engine.transcribe_async(
            audio_array,
            on_result=lambda res: self._stt_done_signal.emit(req_id, res),
            on_error=lambda err: self._stt_error_signal.emit(req_id, err),
            cancel_event=self._stt_cancel_event,
        )

    @Slot(int, object)
    def _on_stt_completed(self, request_id: int, result_obj: object) -> None:
        """Put transcribed text into the input box so the user can edit before sending."""
        if request_id in self._cancelled_requests:
            self.set_status(AppStatus.READY)
            return

        result: TranscriptionResult = result_obj  # type: ignore[assignment]
        if not result.ok:
            self.append_chat_message("Quadris", result.reason, is_error=True)
            self.set_status(AppStatus.ERROR)
            return

        existing = self.input_box.text().strip()
        self.input_box.setText(f"{existing} {result.text}".strip() if existing else result.text)
        self.input_box.setFocus()
        self.set_status(AppStatus.READY)

    @Slot(int, str)
    def _on_stt_failed(self, request_id: int, error_text: str) -> None:
        """Show plain-word speech recognition error."""
        if request_id in self._cancelled_requests:
            self.set_status(AppStatus.READY)
            return
        self.append_chat_message("Quadris", error_text, is_error=True)
        self.set_status(AppStatus.ERROR)

    @Slot()
    def on_stop_clicked(self) -> None:
        """Cancel speech output, active recording, pending confirmations, and pending workers."""
        self._cancelled_requests.add(self._request_counter)
        self._stt_cancel_event.set()
        self._speaker.stop()

        if self._recorder.is_recording:
            self._recorder.cancel()
        self.mic_button.setChecked(False)
        self.recording_banner.setVisible(False)

        for wait_event, box in self._active_confirm_events:
            box["approved"] = False
            wait_event.set()
        self._active_confirm_events.clear()

        self._set_busy(False)
        self.set_status(AppStatus.READY)

    @Slot(bool)
    def on_toggle_save_history(self, checked: bool) -> None:
        """Toggle whether conversation history is saved to SQLite."""
        self._settings.save_history_enabled = bool(checked)
        self._brain.set_save_history_enabled(bool(checked))
        if self._config_path is not None:
            save_settings(self._settings, self._config_path)
        if self._db_path is not None:
            save_settings_to_db(self._db_path, self._settings.to_dict())

    @Slot()
    def on_view_history(self) -> None:
        """Open a dialog showing all saved conversation history."""
        entries = self._brain.get_saved_history()
        dialog = HistoryViewerDialog(entries, parent=self)
        dialog.exec()

    @Slot()
    def on_delete_history(self) -> None:
        """Ask for confirmation (default No) and delete saved conversation history."""
        approved = self._show_confirmation_dialog("Delete all saved conversation history?")
        if not approved:
            return
        deleted = self._brain.clear_saved_history()
        self.append_chat_message("Quadris", f"Deleted {deleted} saved history message(s).")

    @Slot()
    def on_open_settings(self) -> None:
        """Open SettingsDialog and apply updated settings live."""
        dialog = SettingsDialog(
            settings=self._settings,
            config_path=self._config_path,
            db_path=self._db_path,
            parent=self,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        updated = dialog.result_settings
        self._settings = updated
        self._brain._settings = updated
        self._brain._connector = self._connector_factory(updated)
        self._speaker.set_speed(updated.voice_speed)
        self._speaker.set_muted(updated.voice_muted)
        self.save_history_switch.setChecked(updated.save_history_enabled)
        self.model_label.setText(format_model_label(updated))
        self.set_status(AppStatus.READY)


def build_dashboard(
    settings: Settings,
    brain: Brain,
    action_log: ActionLog,
    **kwargs: Any,
) -> QuadrisDashboard:
    """Create and configure the main Quadris desktop window."""
    return QuadrisDashboard(settings=settings, brain=brain, action_log=action_log, **kwargs)


def append_chat_message(dashboard: QuadrisDashboard, sender: str, text: str) -> None:
    """Display a user or assistant message in the dashboard chat transcript."""
    dashboard.append_chat_message(sender, text)


def request_user_confirmation(
    dashboard: QuadrisDashboard,
    tool_name: str,
    arguments: dict[str, Any],
) -> bool:
    """Show a confirmation prompt on the dashboard and return True if approved."""
    return dashboard.request_user_confirmation(tool_name, arguments)


def run_dashboard(dashboard: QuadrisDashboard, app: QApplication) -> int:
    """Show the main desktop window and start the Qt event loop."""
    dashboard.show()
    return int(app.exec())
