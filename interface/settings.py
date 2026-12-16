"""Settings dialog for model selection, folders, apps, voice, history, and connection test."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from config.settings import Settings, SettingsError, load_settings, save_settings
from core.ai_connector import ConnectorError, create_connector
from database.database import save_settings_to_db

ConnectionTester = Callable[[Settings], tuple[bool, str]]


def format_allowed_apps_text(allowed_apps: dict[str, str]) -> str:
    """Format allowed_apps mapping as 'Name=executable' lines."""
    return "\n".join(f"{name}={exe}" for name, exe in allowed_apps.items())


def parse_allowed_apps_text(raw_text: str) -> dict[str, str]:
    """Parse 'Name=executable' lines into a validated allowed_apps mapping."""
    apps: dict[str, str] = {}
    for line_no, raw_line in enumerate(raw_text.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        if "=" not in line:
            raise SettingsError(
                f"Allowed apps line {line_no} must be formatted as Name=executable."
            )
        name, exe = line.split("=", 1)
        clean_name = name.strip()
        clean_exe = exe.strip()
        if not clean_name or not clean_exe:
            raise SettingsError(f"Allowed apps line {line_no} cannot have an empty name or path.")
        apps[clean_name] = clean_exe
    return apps


def default_test_connection(settings: Settings) -> tuple[bool, str]:
    """Test creating and pinging the configured AI model connector in plain words."""
    try:
        connector = create_connector(settings)
        if settings.ai_provider == "mock":
            reply = connector.chat([{"role": "user", "content": "ping"}], [])
            if reply.text:
                return True, "Mock model connection is working."
        reply = connector.chat([{"role": "user", "content": "ping"}], [])
        return True, f"Connected cleanly ({reply.text or 'ok'})."
    except (ConnectorError, SettingsError, Exception) as exc:
        return False, f"Connection check failed: {exc}"


class SettingsDialog(QDialog):
    """Clean dark-themed dialog for editing Quadris v1 settings."""

    def __init__(
        self,
        settings: Settings,
        config_path: Path | None = None,
        db_path: Path | None = None,
        connection_tester: ConnectionTester | None = None,
        parent: QWidget | None = None,
    ) -> None:
        """Initialize the settings dialog with current settings and optional callbacks."""
        super().__init__(parent)
        self._settings = Settings.from_dict(settings.to_dict())
        self._config_path = config_path
        self._db_path = db_path
        self._connection_tester = connection_tester or default_test_connection

        self.setWindowTitle("Quadris Settings")
        self.setMinimumWidth(520)
        self._build_ui()
        self.load_from_settings(self._settings)

    @property
    def result_settings(self) -> Settings:
        """Return the latest validated Settings object."""
        return self._settings

    def _build_ui(self) -> None:
        """Construct form widgets and action buttons."""
        root_layout = QVBoxLayout(self)
        root_layout.setSpacing(12)
        root_layout.setContentsMargins(18, 18, 18, 18)

        form = QFormLayout()
        form.setSpacing(10)

        self.provider_combo = QComboBox(self)
        self.provider_combo.addItems(["mock", "ollama"])
        form.addRow("Model Provider:", self.provider_combo)

        self.ollama_model_edit = QLineEdit(self)
        self.ollama_model_edit.setPlaceholderText("e.g., qwen2.5:7b (set after laptop specs)")
        form.addRow("Ollama Model:", self.ollama_model_edit)

        self.allowed_folders_edit = QPlainTextEdit(self)
        self.allowed_folders_edit.setPlaceholderText("One allowed folder path per line")
        self.allowed_folders_edit.setFixedHeight(84)
        form.addRow("Allowed Folders:", self.allowed_folders_edit)

        self.allowed_apps_edit = QPlainTextEdit(self)
        self.allowed_apps_edit.setPlaceholderText("Notepad=notepad.exe")
        self.allowed_apps_edit.setFixedHeight(84)
        form.addRow("Allowed Apps:", self.allowed_apps_edit)

        self.voice_speed_spin = QSpinBox(self)
        self.voice_speed_spin.setRange(80, 400)
        self.voice_speed_spin.setSingleStep(10)
        self.voice_speed_spin.setSuffix(" wpm")
        form.addRow("Voice Speed:", self.voice_speed_spin)

        self.voice_muted_check = QCheckBox("Mute spoken replies", self)
        form.addRow("Voice Mute:", self.voice_muted_check)

        self.save_history_check = QCheckBox("Save conversation history to SQLite", self)
        form.addRow("History Saving:", self.save_history_check)

        root_layout.addLayout(form)

        test_row = QHBoxLayout()
        self.test_button = QPushButton("Test Connection", self)
        self.test_status_label = QLabel("", self)
        self.test_status_label.setWordWrap(True)
        self.test_status_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        test_row.addWidget(self.test_button)
        test_row.addWidget(self.test_status_label, stretch=1)
        root_layout.addLayout(test_row)

        buttons_row = QHBoxLayout()
        buttons_row.addStretch(1)
        self.cancel_button = QPushButton("Cancel", self)
        self.save_button = QPushButton("Save", self)
        self.save_button.setDefault(True)
        buttons_row.addWidget(self.cancel_button)
        buttons_row.addWidget(self.save_button)
        root_layout.addLayout(buttons_row)

        self.test_button.clicked.connect(self.on_test_connection)
        self.cancel_button.clicked.connect(self.reject)
        self.save_button.clicked.connect(self.on_save)

    def load_from_settings(self, settings: Settings) -> None:
        """Populate form fields from a Settings instance."""
        idx = self.provider_combo.findText(settings.ai_provider)
        if idx >= 0:
            self.provider_combo.setCurrentIndex(idx)
        self.ollama_model_edit.setText(settings.ollama_model)
        self.allowed_folders_edit.setPlainText("\n".join(settings.allowed_folders))
        self.allowed_apps_edit.setPlainText(format_allowed_apps_text(settings.allowed_apps))
        self.voice_speed_spin.setValue(settings.voice_speed)
        self.voice_muted_check.setChecked(settings.voice_muted)
        self.save_history_check.setChecked(settings.save_history_enabled)

    def build_settings_from_form(self) -> Settings:
        """Validate form controls and construct a new Settings instance."""
        folders = [
            line.strip()
            for line in self.allowed_folders_edit.toPlainText().splitlines()
            if line.strip()
        ]
        apps = parse_allowed_apps_text(self.allowed_apps_edit.toPlainText())
        updated_dict: dict[str, Any] = self._settings.to_dict()
        updated_dict.update(
            {
                "ai_provider": self.provider_combo.currentText().strip().lower(),
                "ollama_model": self.ollama_model_edit.text().strip(),
                "allowed_folders": folders,
                "allowed_apps": apps,
                "voice_speed": int(self.voice_speed_spin.value()),
                "voice_muted": bool(self.voice_muted_check.isChecked()),
                "save_history_enabled": bool(self.save_history_check.isChecked()),
            }
        )
        return Settings.from_dict(updated_dict)

    def on_test_connection(self) -> None:
        """Run connection check against the form's selected model provider."""
        try:
            draft = self.build_settings_from_form()
        except SettingsError as exc:
            self.test_status_label.setText(str(exc))
            return

        ok, message = self._connection_tester(draft)
        self.test_status_label.setText(message)
        self.test_status_label.setStyleSheet(
            "color: #6EE7B7;" if ok else "color: #FCA5A5;"
        )

    def on_save(self) -> None:
        """Validate form values, persist settings if paths exist, and close with Accept."""
        try:
            validated = self.build_settings_from_form()
        except SettingsError as exc:
            self.test_status_label.setText(str(exc))
            self.test_status_label.setStyleSheet("color: #FCA5A5;")
            return

        if self._config_path is not None:
            save_settings(validated, self._config_path)
        if self._db_path is not None:
            save_settings_to_db(self._db_path, validated.to_dict())

        self._settings = validated
        self.accept()


def build_settings_view(
    parent: QWidget | None = None,
    settings: Settings | None = None,
    config_path: Path | None = None,
    db_path: Path | None = None,
) -> SettingsDialog:
    """Create the settings dialog for Quadris."""
    active = settings or load_settings(config_path)
    return SettingsDialog(
        settings=active,
        config_path=config_path,
        db_path=db_path,
        parent=parent,
    )


def load_settings_into_form(dialog: SettingsDialog, settings: Settings) -> None:
    """Populate settings controls from saved configuration."""
    dialog.load_from_settings(settings)


def save_settings_from_form(dialog: SettingsDialog) -> Settings:
    """Validate and return edited settings from the UI controls."""
    return dialog.build_settings_from_form()
