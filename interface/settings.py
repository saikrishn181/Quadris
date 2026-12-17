"""Settings formatting, validation, and connection-check helpers for the UI."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from config.settings import Settings, SettingsError, save_settings
from core.ai_connector import ConnectorError, create_connector
from database.database import save_settings_to_db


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


def build_settings_from_payload(base: Settings, payload: dict[str, Any]) -> Settings:
    """Merge UI form dictionary into a validated Settings instance."""
    if not isinstance(payload, dict):
        raise SettingsError("Settings payload must be a dictionary.")

    folders = payload.get("allowed_folders", base.allowed_folders)
    if isinstance(folders, str):
        folders = [line.strip() for line in folders.splitlines() if line.strip()]

    if "allowed_apps_text" in payload:
        allowed_apps = parse_allowed_apps_text(str(payload["allowed_apps_text"]))
    else:
        allowed_apps = payload.get("allowed_apps", base.allowed_apps)

    merged = base.to_dict()
    merged.update(
        {
            "ai_provider": str(payload.get("ai_provider", base.ai_provider)).strip().lower(),
            "ollama_model": str(payload.get("ollama_model", base.ollama_model)).strip(),
            "cloud_model": str(payload.get("cloud_model", base.cloud_model)).strip() or base.cloud_model,
            "allowed_folders": folders,
            "allowed_apps": allowed_apps,
            "voice_speed": int(payload.get("voice_speed", base.voice_speed)),
            "voice_muted": bool(payload.get("voice_muted", base.voice_muted)),
            "save_history_enabled": bool(
                payload.get("save_history_enabled", base.save_history_enabled)
            ),
        }
    )
    return Settings.from_dict(merged)


def test_model_connection(settings: Settings) -> tuple[bool, str]:
    """Test creating and pinging the selected AI connector in plain words."""
    try:
        connector = create_connector(settings)
        reply = connector.chat([{"role": "user", "content": "ping"}], [])
        if settings.ai_provider == "mock":
            return True, "Mock model connection is working."
        if settings.ai_provider == "cloud":
            return (
                True,
                f"Cloud AI connected ({settings.cloud_model}). Note: prompts leave your laptop.",
            )
        return True, f"Connected cleanly ({reply.text or 'ok'})."
    except (ConnectorError, SettingsError, Exception) as exc:
        return False, f"Connection check failed: {exc}"


def persist_updated_settings(
    settings: Settings,
    config_path: Path | None = None,
    db_path: Path | None = None,
) -> None:
    """Persist validated settings to JSON and/or SQLite."""
    if config_path is not None:
        save_settings(settings, config_path)
    if db_path is not None:
        save_settings_to_db(db_path, settings.to_dict())
