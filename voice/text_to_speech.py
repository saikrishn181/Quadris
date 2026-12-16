"""Spoken English text-to-speech replies and playback controls."""

from __future__ import annotations


def speak_text(text: str) -> None:
    """Speak the assistant's reply text aloud."""
    pass


def stop_speaking() -> None:
    """Interrupt any ongoing spoken reply."""
    pass


def is_speaking() -> bool:
    """Return True if audio speech output is currently playing."""
    pass
