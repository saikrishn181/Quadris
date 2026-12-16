"""Action log recording tool requests, user decisions, and outcomes."""

from __future__ import annotations

from typing import Any


def record_action(
    tool_name: str,
    arguments: dict[str, Any],
    approved: bool,
    status: str,
    detail: str = "",
) -> None:
    """Save an audit record for a requested tool action."""
    pass


def get_recent_actions(limit: int = 50) -> list[dict[str, Any]]:
    """Retrieve the most recent logged actions."""
    pass
