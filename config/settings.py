"""All Quadris settings in one place (defaults, loading, and saving)."""

from __future__ import annotations

from pathlib import Path
from typing import Any


def get_default_settings() -> dict[str, Any]:
    """Return the default v1 configuration dictionary."""
    pass


def load_settings(config_path: Path | None = None) -> dict[str, Any]:
    """Load settings from disk or environment, falling back to defaults."""
    pass


def save_settings(settings: dict[str, Any], config_path: Path | None = None) -> None:
    """Persist updated settings without storing secrets or hardcoded personal paths."""
    pass
