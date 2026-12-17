"""Starts the Quadris desktop assistant application."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from config.settings import Settings, load_settings
from core.ai_connector import create_connector
from core.brain import Brain
from database.database import initialize_database
from interface.dashboard import QuadrisBridge, launch_dashboard
from interface.web_server import launch_web_server
from safety.action_log import ActionLog
from voice.recorder import PushToTalkRecorder
from voice.speech_to_text import SpeechToTextEngine
from voice.text_to_speech import SpeechSpeaker
from vision.webcam import WebcamController

DEFAULT_CONFIG_PATH = Path("data/settings.json")


@dataclass
class QuadrisAppContext:
    """Holds initialized Quadris core, database, voice, and UI bridge components."""

    settings: Settings
    action_log: ActionLog
    brain: Brain
    bridge: QuadrisBridge


def initialize_app(
    config_path: Path | None = DEFAULT_CONFIG_PATH,
    db_path_override: Path | None = None,
) -> QuadrisAppContext:
    """Load settings, initialize SQLite storage, and wire Brain, Voice, and QuadrisBridge."""
    settings = load_settings(config_path)
    db_path = db_path_override if db_path_override is not None else Path(settings.db_path)
    initialize_database(db_path)

    action_log = ActionLog(db_path=db_path)
    connector = create_connector(settings)
    recorder = PushToTalkRecorder()
    stt_engine = SpeechToTextEngine(model_size=settings.stt_model_size)
    speaker = SpeechSpeaker(speed=settings.voice_speed, muted=settings.voice_muted)
    webcam = WebcamController(model_path=Path(settings.face_landmarker_model_path))

    bridge_holder: dict[str, QuadrisBridge] = {}

    def _confirm(tool_name: str, arguments: dict[str, object]) -> bool:
        bridge = bridge_holder.get("bridge")
        if bridge is None:
            return False
        return bridge.request_user_confirmation(tool_name, arguments)

    brain = Brain(
        connector=connector,
        settings=settings,
        confirm_fn=_confirm,
        action_logger=action_log.record,
        db_path=db_path,
    )

    bridge = QuadrisBridge(
        settings=settings,
        brain=brain,
        action_log=action_log,
        recorder=recorder,
        stt_engine=stt_engine,
        speaker=speaker,
        webcam=webcam,
        config_path=config_path,
        db_path=db_path,
    )
    bridge_holder["bridge"] = bridge

    return QuadrisAppContext(
        settings=settings,
        action_log=action_log,
        brain=brain,
        bridge=bridge,
    )


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse startup CLI arguments for desktop or web browser mode."""
    parser = argparse.ArgumentParser(description="Start the Quadris assistant.")
    parser.add_argument(
        "--web",
        action="store_true",
        help="Run a local web server so you can test the full Python backend in a browser.",
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Bind host for --web mode (default: 127.0.0.1).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8090,
        help="TCP port for --web mode (default: 8090).",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    """Launch the Quadris application in desktop pywebview mode or --web browser mode."""
    args = parse_args(argv)
    context = initialize_app()
    if args.web:
        return launch_web_server(context.bridge, host=args.host, port=args.port)
    return launch_dashboard(context.bridge)


if __name__ == "__main__":
    raise SystemExit(main())
