"""Push-to-talk microphone capture for English voice commands."""

from __future__ import annotations


def start_recording() -> None:
    """Begin capturing audio from the default input microphone."""
    pass


def stop_recording() -> bytes:
    """Stop capturing audio and return the recorded audio bytes."""
    pass


def list_input_devices() -> list[str]:
    """Return available audio input device names."""
    pass
