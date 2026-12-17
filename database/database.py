"""SQLite storage for Quadris conversation history, settings, and action logs."""

from __future__ import annotations

from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sqlite3
from typing import Any

_FORBIDDEN_KEY_PATTERN = re.compile(
    r"(password|passwd|api[_-]?key|secret|token|auth[_-]?key|credential|audio|pcm|wav)",
    re.IGNORECASE,
)


class DatabaseSecurityError(ValueError):
    """Raised when attempting to persist passwords, API keys, or audio data."""


def _now_utc() -> str:
    """Return an ISO-8601 UTC timestamp string."""
    return datetime.now(timezone.utc).isoformat()


def _assert_no_forbidden_data(value: Any, context: str) -> None:
    """Reject binary audio payloads or forbidden secret/audio keys."""
    if isinstance(value, (bytes, bytearray, memoryview)):
        raise DatabaseSecurityError(f"Refusing to store binary/audio data in {context}.")

    if isinstance(value, dict):
        for key, item in value.items():
            if isinstance(key, str) and _FORBIDDEN_KEY_PATTERN.search(key):
                raise DatabaseSecurityError(
                    f"Refusing to store sensitive or audio key '{key}' in {context}."
                )
            _assert_no_forbidden_data(item, context)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _assert_no_forbidden_data(item, context)


def get_connection(db_path: Path) -> sqlite3.Connection:
    """Open and return a SQLite connection, ensuring parent directories exist."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def initialize_database(db_path: Path) -> None:
    """Create SQLite tables for conversation history, settings, and action logs."""
    with closing(get_connection(db_path)) as conn:
        with conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS conversation_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    tool_name TEXT,
                    tool_request_json TEXT
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS action_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    tool TEXT NOT NULL,
                    arguments_json TEXT NOT NULL,
                    approved INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    result TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS api_usage_stats (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    requests_used INTEGER NOT NULL,
                    total_units INTEGER NOT NULL,
                    rate_limit INTEGER,
                    rate_remaining INTEGER,
                    updated_at TEXT NOT NULL
                )
                """
            )


def save_conversation_message(
    db_path: Path,
    role: str,
    content: str,
    tool_name: str | None = None,
    tool_request: dict[str, Any] | None = None,
    timestamp: str | None = None,
) -> int:
    """Insert one conversation message into SQLite (never storing audio or secrets)."""
    _assert_no_forbidden_data(content, "conversation_history")
    if tool_request is not None:
        _assert_no_forbidden_data(tool_request, "conversation_history")

    initialize_database(db_path)
    serialized_request = json.dumps(tool_request) if tool_request is not None else None
    with closing(get_connection(db_path)) as conn:
        with conn:
            cursor = conn.execute(
                """
                INSERT INTO conversation_history (timestamp, role, content, tool_name, tool_request_json)
                VALUES (?, ?, ?, ?, ?)
                """,
                (timestamp or _now_utc(), role, str(content), tool_name, serialized_request),
            )
            return int(cursor.lastrowid)


def _row_to_message(row: sqlite3.Row) -> dict[str, Any]:
    """Convert a SQLite conversation_history row into a Brain-compatible message dict."""
    message: dict[str, Any] = {
        "id": row["id"],
        "timestamp": row["timestamp"],
        "role": row["role"],
        "content": row["content"],
    }
    if row["tool_name"] is not None:
        message["tool_name"] = row["tool_name"]
    if row["tool_request_json"] is not None:
        message["tool_request"] = json.loads(row["tool_request_json"])
    return message


def fetch_recent_conversation(db_path: Path, limit: int = 20) -> list[dict[str, Any]]:
    """Return only the latest `limit` messages ordered oldest-to-newest for model context."""
    if limit <= 0:
        return []
    initialize_database(db_path)
    with closing(get_connection(db_path)) as conn:
        rows = conn.execute(
            """
            SELECT id, timestamp, role, content, tool_name, tool_request_json
            FROM conversation_history
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [_row_to_message(row) for row in reversed(rows)]


def fetch_all_conversation(db_path: Path) -> list[dict[str, Any]]:
    """Return all saved conversation messages ordered oldest-to-newest for history viewing."""
    initialize_database(db_path)
    with closing(get_connection(db_path)) as conn:
        rows = conn.execute(
            """
            SELECT id, timestamp, role, content, tool_name, tool_request_json
            FROM conversation_history
            ORDER BY id ASC
            """
        ).fetchall()
    return [_row_to_message(row) for row in rows]


def delete_conversation_history(db_path: Path) -> int:
    """Delete all stored conversation history rows and return the number removed."""
    initialize_database(db_path)
    with closing(get_connection(db_path)) as conn:
        with conn:
            cursor = conn.execute("DELETE FROM conversation_history")
            return int(cursor.rowcount)


def save_settings_to_db(db_path: Path, settings_dict: dict[str, Any]) -> None:
    """Persist settings keys to SQLite while rejecting any passwords, API keys, or audio."""
    _assert_no_forbidden_data(settings_dict, "settings")
    initialize_database(db_path)
    now = _now_utc()
    with closing(get_connection(db_path)) as conn:
        with conn:
            for key, value in settings_dict.items():
                conn.execute(
                    """
                    INSERT INTO settings (key, value_json, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(key) DO UPDATE SET
                        value_json = excluded.value_json,
                        updated_at = excluded.updated_at
                    """,
                    (str(key), json.dumps(value), now),
                )


def load_settings_from_db(db_path: Path) -> dict[str, Any]:
    """Load persisted settings dictionary from SQLite."""
    initialize_database(db_path)
    with closing(get_connection(db_path)) as conn:
        rows = conn.execute("SELECT key, value_json FROM settings").fetchall()
    return {row["key"]: json.loads(row["value_json"]) for row in rows}


def save_action_record(db_path: Path, record: dict[str, Any]) -> int:
    """Insert a single action log record into SQLite (rejecting secrets/audio)."""
    arguments = record.get("arguments", {})
    _assert_no_forbidden_data(arguments, "action_log")
    _assert_no_forbidden_data(record.get("result", ""), "action_log")

    initialize_database(db_path)
    timestamp = str(record.get("timestamp") or _now_utc())
    tool = str(record.get("tool") or record.get("tool_name") or "")
    approved = 1 if bool(record.get("approved", False)) else 0
    status = str(record.get("status") or "")
    result = str(record.get("result") or record.get("detail") or "")

    with closing(get_connection(db_path)) as conn:
        with conn:
            cursor = conn.execute(
                """
                INSERT INTO action_log (timestamp, tool, arguments_json, approved, status, result)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (timestamp, tool, json.dumps(arguments), approved, status, result),
            )
            return int(cursor.lastrowid)


def fetch_action_records(db_path: Path, limit: int = 50) -> list[dict[str, Any]]:
    """Fetch recent action log records from SQLite (ordered oldest-to-newest)."""
    if limit <= 0:
        return []
    initialize_database(db_path)
    with closing(get_connection(db_path)) as conn:
        rows = conn.execute(
            """
            SELECT timestamp, tool, arguments_json, approved, status, result
            FROM action_log
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

    records: list[dict[str, Any]] = []
    for row in reversed(rows):
        records.append(
            {
                "timestamp": row["timestamp"],
                "tool": row["tool"],
                "arguments": json.loads(row["arguments_json"]),
                "approved": bool(row["approved"]),
                "status": row["status"],
                "result": row["result"],
            }
        )
    return records


def fetch_cloud_usage(db_path: Path) -> dict[str, int | None]:
    """Return persisted Cloud API request count, unit count, and optional provider rate headers."""
    initialize_database(db_path)
    with closing(get_connection(db_path)) as conn:
        row = conn.execute(
            """
            SELECT requests_used, total_units, rate_limit, rate_remaining
            FROM api_usage_stats
            WHERE id = 1
            """
        ).fetchone()
    if row is None:
        return {
            "requests_used": 0,
            "total_units": 0,
            "rate_limit": None,
            "rate_remaining": None,
        }
    return {
        "requests_used": int(row["requests_used"]),
        "total_units": int(row["total_units"]),
        "rate_limit": int(row["rate_limit"]) if row["rate_limit"] is not None else None,
        "rate_remaining": int(row["rate_remaining"]) if row["rate_remaining"] is not None else None,
    }


def record_cloud_usage(
    db_path: Path,
    request_delta: int = 1,
    units_delta: int = 0,
    rate_limit: int | None = None,
    rate_remaining: int | None = None,
) -> dict[str, int | None]:
    """Increment persisted Cloud API request and unit totals cleanly."""
    initialize_database(db_path)
    now = _now_utc()
    req_inc = max(0, int(request_delta))
    units_inc = max(0, int(units_delta))
    with closing(get_connection(db_path)) as conn:
        with conn:
            current = conn.execute(
                """
                SELECT requests_used, total_units, rate_limit, rate_remaining
                FROM api_usage_stats
                WHERE id = 1
                """
            ).fetchone()
            prev_req = int(current["requests_used"]) if current else 0
            prev_units = int(current["total_units"]) if current else 0
            next_limit = (
                int(rate_limit)
                if rate_limit is not None
                else (int(current["rate_limit"]) if current and current["rate_limit"] is not None else None)
            )
            next_remaining = (
                int(rate_remaining)
                if rate_remaining is not None
                else (
                    int(current["rate_remaining"])
                    if current and current["rate_remaining"] is not None
                    else None
                )
            )
            conn.execute(
                """
                INSERT INTO api_usage_stats (id, requests_used, total_units, rate_limit, rate_remaining, updated_at)
                VALUES (1, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    requests_used = excluded.requests_used,
                    total_units = excluded.total_units,
                    rate_limit = excluded.rate_limit,
                    rate_remaining = excluded.rate_remaining,
                    updated_at = excluded.updated_at
                """,
                (prev_req + req_inc, prev_units + units_inc, next_limit, next_remaining, now),
            )
    return fetch_cloud_usage(db_path)


def reset_cloud_usage(db_path: Path) -> dict[str, int | None]:
    """Reset persisted Cloud API usage counters back to zero."""
    initialize_database(db_path)
    now = _now_utc()
    with closing(get_connection(db_path)) as conn:
        with conn:
            conn.execute(
                """
                INSERT INTO api_usage_stats (id, requests_used, total_units, rate_limit, rate_remaining, updated_at)
                VALUES (1, 0, 0, NULL, NULL, ?)
                ON CONFLICT(id) DO UPDATE SET
                    requests_used = 0,
                    total_units = 0,
                    rate_limit = NULL,
                    rate_remaining = NULL,
                    updated_at = excluded.updated_at
                """,
                (now,),
            )
    return fetch_cloud_usage(db_path)
