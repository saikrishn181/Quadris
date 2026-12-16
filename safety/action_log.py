"""Action log recording timestamp, tool, arguments, approval decision, and result."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

from database.database import fetch_action_records, initialize_database, save_action_record


@dataclass(frozen=True)
class ActionLogEntry:
    """Structured audit record for a single tool request."""

    timestamp: str
    tool: str
    arguments: dict[str, Any]
    approved: bool
    status: str
    result: str

    def to_dict(self) -> dict[str, Any]:
        """Convert the entry to a JSON-serializable dictionary."""
        return asdict(self)


class ActionLog:
    """Stores action records in memory, optional JSONL file, or optional SQLite database."""

    def __init__(
        self,
        log_path: Path | None = None,
        db_path: Path | None = None,
    ) -> None:
        """Initialize an action log with optional JSONL or SQLite persistence."""
        self._log_path = log_path
        self._db_path = db_path
        self._entries: list[ActionLogEntry] = []
        if self._db_path is not None:
            initialize_database(self._db_path)

    def record(
        self,
        tool: str,
        arguments: dict[str, Any],
        approved: bool,
        status: str,
        result: str = "",
        timestamp: str | None = None,
    ) -> ActionLogEntry:
        """Record a tool action with UTC timestamp, arguments, status, and result."""
        entry = ActionLogEntry(
            timestamp=timestamp or datetime.now(timezone.utc).isoformat(),
            tool=tool,
            arguments=dict(arguments),
            approved=approved,
            status=status,
            result=result,
        )
        self._entries.append(entry)

        if self._log_path is not None:
            self._log_path.parent.mkdir(parents=True, exist_ok=True)
            with self._log_path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(entry.to_dict()) + "\n")

        if self._db_path is not None:
            save_action_record(self._db_path, entry.to_dict())

        return entry

    def recent(self, limit: int = 50) -> list[dict[str, Any]]:
        """Return up to the latest `limit` entries (newest last)."""
        if limit <= 0:
            return []
        if self._db_path is not None:
            return fetch_action_records(self._db_path, limit=limit)
        if self._log_path is not None and not self._entries and self._log_path.exists():
            lines = self._log_path.read_text(encoding="utf-8").splitlines()
            return [json.loads(line) for line in lines[-limit:] if line.strip()]
        return [entry.to_dict() for entry in self._entries[-limit:]]

    def clear(self) -> None:
        """Clear in-memory entries (primarily for tests)."""
        self._entries.clear()


_DEFAULT_ACTION_LOG = ActionLog()


def record_action(
    tool_name: str,
    arguments: dict[str, Any],
    approved: bool,
    status: str,
    detail: str = "",
) -> ActionLogEntry:
    """Save an audit record in the default action log."""
    return _DEFAULT_ACTION_LOG.record(
        tool=tool_name,
        arguments=arguments,
        approved=approved,
        status=status,
        result=detail,
    )


def get_recent_actions(limit: int = 50) -> list[dict[str, Any]]:
    """Retrieve the most recent entries from the default action log."""
    return _DEFAULT_ACTION_LOG.recent(limit=limit)
