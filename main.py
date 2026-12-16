"""Starts the Quadris desktop assistant application."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import sys

from PySide6.QtWidgets import QApplication

from config.settings import Settings, load_settings
from core.ai_connector import create_connector
from core.brain import Brain
from database.database import initialize_database
from interface.dashboard import QuadrisDashboard, run_dashboard
from safety.action_log import ActionLog
from voice.recorder import PushToTalkRecorder
from voice.speech_to_text import SpeechToTextEngine
from voice.text_to_speech import SpeechSpeaker

DEFAULT_CONFIG_PATH = Path("data/settings.json")


@dataclass
class QuadrisAppContext:
    """Holds initialized Quadris core, database, voice, and UI components."""

    app: QApplication
    settings: Settings
    action_log: ActionLog
    brain: Brain
    dashboard: QuadrisDashboard


def initialize_app(
    config_path: Path | None = DEFAULT_CONFIG_PATH,
    db_path_override: Path | None = None,
    argv: list[str] | None = None,
) -> QuadrisAppContext:
    """Load settings, initialize SQLite storage, wire Brain/Voice, and build the PySide6 UI."""
    qt_app = QApplication.instance()
    if qt_app is None:
        qt_app = QApplication(argv if argv is not None else sys.argv)
    assert isinstance(qt_app, QApplication)

    settings = load_settings(config_path)
    db_path = db_path_override if db_path_override is not None else Path(settings.db_path)
    initialize_database(db_path)

    action_log = ActionLog(db_path=db_path)
    connector = create_connector(settings)
    recorder = PushToTalkRecorder()
    stt_engine = SpeechToTextEngine(model_size=settings.stt_model_size)
    speaker = SpeechSpeaker(speed=settings.voice_speed, muted=settings.voice_muted)

    dashboard_holder: dict[str, QuadrisDashboard] = {}

    def _confirm(tool_name: str, arguments: dict[str, object]) -> bool:
        dash = dashboard_holder.get("window")
        if dash is None:
            return False
        return dash.request_user_confirmation(tool_name, arguments)

    brain = Brain(
        connector=connector,
        settings=settings,
        confirm_fn=_confirm,
        action_logger=action_log.record,
        db_path=db_path,
    )

    dashboard = QuadrisDashboard(
        settings=settings,
        brain=brain,
        action_log=action_log,
        recorder=recorder,
        stt_engine=stt_engine,
        speaker=speaker,
        config_path=config_path,
        db_path=db_path,
    )
    dashboard_holder["window"] = dashboard

    return QuadrisAppContext(
        app=qt_app,
        settings=settings,
        action_log=action_log,
        brain=brain,
        dashboard=dashboard,
    )


def main() -> int:
    """Launch the Quadris application and return an exit code."""
    context = initialize_app()
    return run_dashboard(context.dashboard, context.app)


if __name__ == "__main__":
    raise SystemExit(main())
