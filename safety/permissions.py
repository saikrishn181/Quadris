"""Permission checks, path/app allowlists, and user confirmation rules."""

from __future__ import annotations

from pathlib import Path
from typing import Any


def is_tool_allowed(tool_name: str) -> bool:
    """Return True if the requested tool name is in the approved v1 registry."""
    pass


def is_path_allowed(target_path: Path, allowed_roots: list[Path]) -> bool:
    """Normalize target_path and verify it stays inside approved user folders."""
    pass


def is_app_allowed(app_name: str, allowed_apps: dict[str, str]) -> bool:
    """Return True if the application is in the user's approved app list."""
    pass


def requires_confirmation(tool_name: str, arguments: dict[str, Any]) -> bool:
    """Determine whether an action requires explicit user confirmation."""
    pass


def validate_tool_request(
    tool_name: str,
    arguments: dict[str, Any],
    settings: dict[str, Any],
) -> tuple[bool, str]:
    """Validate a proposed tool call and return (is_valid, readable_reason)."""
    pass
