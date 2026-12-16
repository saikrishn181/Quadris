"""Opens approved Windows applications without shell execution."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
import shutil
import subprocess
from typing import Any

from config.settings import Settings
from safety.permissions import resolve_allowed_app_name

LauncherFn = Callable[[list[str]], object]


def resolve_app_executable(app_name: str, allowed_apps: dict[str, str]) -> str | None:
    """Resolve an approved application name to its configured executable name or path."""
    matched_name = resolve_allowed_app_name(app_name, allowed_apps)
    if matched_name is None:
        return None
    raw_target = allowed_apps.get(matched_name, "").strip()
    return raw_target or None


def _find_installed_executable(executable: str) -> str | None:
    """Locate an executable either as an existing file path or on PATH."""
    candidate_path = Path(executable).expanduser()
    if candidate_path.is_file():
        return str(candidate_path)
    return shutil.which(executable)


def _default_launcher(command: list[str]) -> subprocess.Popen[bytes]:
    """Launch a process directly without a shell."""
    return subprocess.Popen(command, shell=False)


def open_application(
    app_name: str,
    settings: Settings | None = None,
    launcher: LauncherFn | None = None,
) -> dict[str, Any]:
    """Launch an approved application from settings.allowed_apps."""
    active_settings = settings or Settings()
    matched_name = resolve_allowed_app_name(app_name, active_settings.allowed_apps)
    if matched_name is None:
        return {
            "ok": False,
            "error": f"Application '{app_name}' is not in allowed apps.",
        }

    configured_exe = resolve_app_executable(matched_name, active_settings.allowed_apps)
    if configured_exe is None:
        return {
            "ok": False,
            "error": f"No executable path configured for '{matched_name}'.",
        }

    resolved_exe = _find_installed_executable(configured_exe)
    if resolved_exe is None:
        return {
            "ok": False,
            "error": f"Application '{matched_name}' ({configured_exe}) was not found on this device.",
        }

    launch_fn = launcher or _default_launcher
    try:
        launch_fn([resolved_exe])
    except OSError as exc:
        return {
            "ok": False,
            "error": f"Could not open '{matched_name}': {exc}",
        }

    return {
        "ok": True,
        "app": matched_name,
        "executable": resolved_exe,
        "message": f"Opened {matched_name}.",
    }
