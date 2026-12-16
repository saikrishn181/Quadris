"""Simple, clean main desktop window for chat, push-to-talk voice, and confirmations."""

from __future__ import annotations


def build_dashboard() -> object:
    """Create and configure the main Quadris desktop window."""
    pass


def append_chat_message(sender: str, text: str) -> None:
    """Display a user or assistant message in the chat transcript."""
    pass


def request_user_confirmation(action_summary: str) -> bool:
    """Show a confirmation prompt and return True if the user approves."""
    pass


def run_dashboard() -> None:
    """Start the desktop UI event loop."""
    pass
