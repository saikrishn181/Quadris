"""SQLite storage for Quadris settings and action logs."""

from __future__ import annotations

from pathlib import Path
from typing import Any


def get_connection(db_path: Path) -> object:
    """Open and return a SQLite connection for the given database path."""
    pass


def initialize_database(db_path: Path) -> None:
    """Create required SQLite tables if they do not exist."""
    pass


def save_action_record(db_path: Path, record: dict[str, Any]) -> None:
    """Insert a single action log record into SQLite."""
    pass


def fetch_action_records(db_path: Path, limit: int = 50) -> list[dict[str, Any]]:
    """Fetch recent action log records from SQLite."""
    pass
