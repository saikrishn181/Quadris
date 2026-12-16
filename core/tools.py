"""Registry and schemas of approved v1 tools (no terminal or shell tool)."""

from __future__ import annotations

from typing import Any


def get_approved_tools() -> list[dict[str, Any]]:
    """Return metadata for all tools the AI model is allowed to request."""
    pass


def get_tool_spec(tool_name: str) -> dict[str, Any] | None:
    """Look up the specification for a single approved tool."""
    pass


def execute_tool(tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """Dispatch an approved, already-validated tool call and return its result."""
    pass
