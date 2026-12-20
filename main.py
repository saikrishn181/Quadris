"""Starts the Quadris desktop assistant application."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from dataclasses import dataclass
import os
from pathlib import Path
import sys

from config.settings import Settings, load_settings
from core.ai_connector import create_connector
from core.brain import Brain
from database.database import initialize_database
from interface.dashboard import QuadrisBridge, launch_dashboard
from interface.web_server import launch_web_server
from safety.action_log import ActionLog
from voice.recorder import PushToTalkRecorder
from voice.speech_to_text import SpeechToTextEngine

DEFAULT_CONFIG_PATH = Path("data/settings.json")


@dataclass
class QuadrisAppContext:
    """Holds initialized Quadris core, database, voice, and UI bridge components."""

    settings: Settings
    action_log: ActionLog
    brain: Brain
    bridge: QuadrisBridge


def _ensure_stdio_streams() -> None:
    """Redirect missing stdout/stderr streams in windowed frozen builds."""
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")


def resolve_runtime_paths(
    config_path: Path | None = DEFAULT_CONFIG_PATH,
    db_path_override: Path | None = None,
) -> tuple[Path | None, Path | None]:
    """Use per-user LocalAppData storage when running from a frozen Windows executable."""
    if not getattr(sys, "frozen", False):
        return config_path, db_path_override

    local_app_data = os.environ.get("LOCALAPPDATA", "").strip()
    base_dir = (
        Path(local_app_data) / "Quadris"
        if local_app_data
        else Path.home() / "AppData" / "Local" / "Quadris"
    )
    resolved_config = base_dir / "settings.json" if config_path == DEFAULT_CONFIG_PATH else config_path
    resolved_db = db_path_override if db_path_override is not None else base_dir / "quadris.db"
    return resolved_config, resolved_db


def initialize_app(
    config_path: Path | None = DEFAULT_CONFIG_PATH,
    db_path_override: Path | None = None,
) -> QuadrisAppContext:
    """Load settings, initialize SQLite storage, and wire Brain, Voice, and QuadrisBridge."""
    resolved_config, resolved_db = resolve_runtime_paths(config_path, db_path_override)
    settings = load_settings(resolved_config)
    db_path = resolved_db if resolved_db is not None else Path(settings.db_path)
    initialize_database(db_path)

    action_log = ActionLog(db_path=db_path)
    connector = create_connector(settings)
    recorder = PushToTalkRecorder()
    stt_engine = SpeechToTextEngine(model_size=settings.stt_model_size)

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
        config_path=resolved_config,
        db_path=db_path,
        require_desktop_permissions=(sys.platform == "win32" or bool(getattr(sys, "frozen", False))),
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
    if getattr(sys, "frozen", False):
        _ensure_stdio_streams()
    args = parse_args(argv)
    context = initialize_app()
    if args.web:
        return launch_web_server(context.bridge, host=args.host, port=args.port)
    return launch_dashboard(context.bridge)


if __name__ == "__main__":
    raise SystemExit(main())
