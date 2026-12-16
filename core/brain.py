"""Conversation and approved tool-execution loop for Quadris."""

from __future__ import annotations

from typing import Any


def handle_user_message(user_text: str) -> str:
    """Process a user command through the model, safety checks, and approved tools."""
    pass


def run_tool_steps(tool_requests: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Validate, confirm, and execute a sequence of approved tool requests."""
    pass
