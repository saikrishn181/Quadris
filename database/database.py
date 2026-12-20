"""SQLite storage for Quadris conversation history, settings, and action logs."""

from __future__ import annotations

from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sqlite3
from typing import Any
import uuid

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
    """Create SQLite tables for chat sessions, conversation history, memory facts, settings, and logs."""
    with closing(get_connection(db_path)) as conn:
        with conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS chat_sessions (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS conversation_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    tool_name TEXT,
                    tool_request_json TEXT,
                    session_id TEXT
                )
                """
            )
            cols = {row["name"] for row in conn.execute("PRAGMA table_info(conversation_history)").fetchall()}
            if "session_id" not in cols:
                conn.execute("ALTER TABLE conversation_history ADD COLUMN session_id TEXT")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS memory_facts (
                    fact_key TEXT PRIMARY KEY,
                    label TEXT NOT NULL,
                    value TEXT NOT NULL,
                    updated_at TEXT NOT NULL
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
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS routines (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    steps_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS reminders (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    due_at TEXT NOT NULL,
                    done INTEGER NOT NULL DEFAULT 0,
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
    session_id: str | None = None,
) -> int:
    """Insert one conversation message into SQLite (never storing audio or secrets)."""
    _assert_no_forbidden_data(content, "conversation_history")
    if tool_request is not None:
        _assert_no_forbidden_data(tool_request, "conversation_history")

    initialize_database(db_path)
    serialized_request = json.dumps(tool_request) if tool_request is not None else None
    ts = timestamp or _now_utc()
    with closing(get_connection(db_path)) as conn:
        with conn:
            if session_id:
                existing = conn.execute("SELECT title FROM chat_sessions WHERE id = ?", (session_id,)).fetchone()
                if existing is None:
                    conn.execute(
                        "INSERT INTO chat_sessions (id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
                        (session_id, "New Chat", ts, ts),
                    )
                else:
                    conn.execute("UPDATE chat_sessions SET updated_at = ? WHERE id = ?", (ts, session_id))
            cursor = conn.execute(
                """
                INSERT INTO conversation_history (timestamp, role, content, tool_name, tool_request_json, session_id)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (ts, role, str(content), tool_name, serialized_request, session_id),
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
    if "session_id" in row.keys() and row["session_id"] is not None:
        message["session_id"] = row["session_id"]
    return message


def fetch_recent_conversation(
    db_path: Path,
    limit: int = 20,
    session_id: str | None = None,
) -> list[dict[str, Any]]:
    """Return only the latest `limit` messages ordered oldest-to-newest for model context."""
    if limit <= 0:
        return []
    initialize_database(db_path)
    with closing(get_connection(db_path)) as conn:
        if session_id is not None:
            rows = conn.execute(
                """
                SELECT id, timestamp, role, content, tool_name, tool_request_json, session_id
                FROM conversation_history
                WHERE session_id = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (session_id, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT id, timestamp, role, content, tool_name, tool_request_json, session_id
                FROM conversation_history
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
    return [_row_to_message(row) for row in reversed(rows)]


def fetch_all_conversation(db_path: Path, session_id: str | None = None) -> list[dict[str, Any]]:
    """Return saved conversation messages ordered oldest-to-newest for history viewing."""
    initialize_database(db_path)
    with closing(get_connection(db_path)) as conn:
        if session_id is not None:
            rows = conn.execute(
                """
                SELECT id, timestamp, role, content, tool_name, tool_request_json, session_id
                FROM conversation_history
                WHERE session_id = ?
                ORDER BY id ASC
                """,
                (session_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT id, timestamp, role, content, tool_name, tool_request_json, session_id
                FROM conversation_history
                ORDER BY id ASC
                """
            ).fetchall()
    return [_row_to_message(row) for row in rows]


def delete_conversation_history(db_path: Path, session_id: str | None = None) -> int:
    """Delete stored conversation history rows and return the number removed."""
    initialize_database(db_path)
    with closing(get_connection(db_path)) as conn:
        with conn:
            if session_id is not None:
                cursor = conn.execute("DELETE FROM conversation_history WHERE session_id = ?", (session_id,))
            else:
                cursor = conn.execute("DELETE FROM conversation_history")
            return int(cursor.rowcount)


def truncate_conversation_from_user_index(
    db_path: Path,
    session_id: str | None,
    user_msg_index: int,
) -> int:
    """Delete conversation rows starting at the Nth user message in the given session."""
    if user_msg_index < 0:
        return 0
    initialize_database(db_path)
    with closing(get_connection(db_path)) as conn:
        if session_id is not None:
            user_rows = conn.execute(
                """
                SELECT id FROM conversation_history
                WHERE session_id = ? AND role = 'user'
                ORDER BY id ASC
                """,
                (session_id,),
            ).fetchall()
        else:
            user_rows = conn.execute(
                """
                SELECT id FROM conversation_history
                WHERE role = 'user'
                ORDER BY id ASC
                """
            ).fetchall()
        if user_msg_index >= len(user_rows):
            return 0
        cut_id = int(user_rows[user_msg_index]["id"])
        with conn:
            if session_id is not None:
                cursor = conn.execute(
                    "DELETE FROM conversation_history WHERE session_id = ? AND id >= ?",
                    (session_id, cut_id),
                )
                conn.execute(
                    "UPDATE chat_sessions SET updated_at = ? WHERE id = ?",
                    (_now_utc(), session_id),
                )
            else:
                cursor = conn.execute("DELETE FROM conversation_history WHERE id >= ?", (cut_id,))
            return int(cursor.rowcount)


def create_chat_session(db_path: Path, title: str = "New Chat", session_id: str | None = None) -> dict[str, Any]:
    """Create and persist a named chat session."""
    initialize_database(db_path)
    sid = session_id or f"chat-{uuid.uuid4().hex[:12]}"
    clean_title = (title or "New Chat").strip()[:80] or "New Chat"
    now = _now_utc()
    with closing(get_connection(db_path)) as conn:
        with conn:
            conn.execute(
                """
                INSERT INTO chat_sessions (id, title, created_at, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET updated_at = excluded.updated_at
                """,
                (sid, clean_title, now, now),
            )
    return {"id": sid, "title": clean_title, "created_at": now, "updated_at": now, "message_count": 0}


def list_chat_sessions(db_path: Path) -> list[dict[str, Any]]:
    """List saved chat sessions ordered most-recently-updated first."""
    initialize_database(db_path)
    with closing(get_connection(db_path)) as conn:
        rows = conn.execute(
            """
            SELECT s.id, s.title, s.created_at, s.updated_at, COUNT(h.id) AS message_count
            FROM chat_sessions s
            LEFT JOIN conversation_history h ON h.session_id = s.id
            GROUP BY s.id
            ORDER BY s.updated_at DESC
            """
        ).fetchall()
    return [
        {
            "id": row["id"],
            "title": row["title"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "message_count": int(row["message_count"]),
        }
        for row in rows
    ]


def rename_chat_session(db_path: Path, session_id: str, new_title: str) -> bool:
    """Rename a saved chat session."""
    clean_title = new_title.strip()[:80]
    if not clean_title:
        return False
    initialize_database(db_path)
    now = _now_utc()
    with closing(get_connection(db_path)) as conn:
        with conn:
            cursor = conn.execute(
                "UPDATE chat_sessions SET title = ?, updated_at = ? WHERE id = ?",
                (clean_title, now, session_id),
            )
            return cursor.rowcount > 0


def delete_chat_session(db_path: Path, session_id: str) -> bool:
    """Delete one saved chat session and all of its messages."""
    initialize_database(db_path)
    with closing(get_connection(db_path)) as conn:
        with conn:
            conn.execute("DELETE FROM conversation_history WHERE session_id = ?", (session_id,))
            cursor = conn.execute("DELETE FROM chat_sessions WHERE id = ?", (session_id,))
            return cursor.rowcount > 0


def fetch_past_chat_summaries(
    db_path: Path,
    exclude_session_id: str | None = None,
    limit: int = 6,
) -> list[dict[str, str]]:
    """Build compact text summaries from other chat sessions for cross-chat AI recall."""
    sessions = [s for s in list_chat_sessions(db_path) if s["id"] != exclude_session_id and s["message_count"] > 0]
    summaries: list[dict[str, str]] = []
    for session in sessions[:limit]:
        msgs = fetch_recent_conversation(db_path, limit=4, session_id=session["id"])
        snippet = " | ".join(
            f"{m['role']}: {str(m['content']).strip()[:90]}"
            for m in msgs
            if m.get("role") in {"user", "assistant"} and str(m.get("content", "")).strip()
        )
        if snippet:
            summaries.append({"id": session["id"], "title": session["title"], "summary": snippet})
    return summaries


def upsert_memory_facts(db_path: Path, facts: list[dict[str, str]]) -> int:
    """Save or update safe long-term memory facts into SQLite."""
    if not facts:
        return 0
    _assert_no_forbidden_data(facts, "memory_facts")
    initialize_database(db_path)
    now = _now_utc()
    saved = 0
    with closing(get_connection(db_path)) as conn:
        with conn:
            for item in facts:
                key = str(item.get("key") or "").strip()
                label = str(item.get("label") or key).strip()
                value = str(item.get("value") or "").strip()
                if not key or not value:
                    continue
                conn.execute(
                    """
                    INSERT INTO memory_facts (fact_key, label, value, updated_at)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(fact_key) DO UPDATE SET
                        label = excluded.label,
                        value = excluded.value,
                        updated_at = excluded.updated_at
                    """,
                    (key, label, value, now),
                )
                saved += 1
    return saved


def fetch_all_memory_facts(db_path: Path) -> list[dict[str, str]]:
    """Return all persisted cross-chat memory facts."""
    initialize_database(db_path)
    with closing(get_connection(db_path)) as conn:
        rows = conn.execute(
            "SELECT fact_key, label, value, updated_at FROM memory_facts ORDER BY updated_at DESC"
        ).fetchall()
    return [
        {
            "key": row["fact_key"],
            "label": row["label"],
            "value": row["value"],
            "updated_at": row["updated_at"],
        }
        for row in rows
    ]


def delete_memory_fact(db_path: Path, fact_key: str) -> bool:
    """Delete one saved memory fact by key."""
    initialize_database(db_path)
    with closing(get_connection(db_path)) as conn:
        with conn:
            cursor = conn.execute("DELETE FROM memory_facts WHERE fact_key = ?", (fact_key,))
            return cursor.rowcount > 0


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


def upsert_routine(db_path: Path, routine: dict[str, Any]) -> dict[str, Any]:
    """Insert or update a named quick routine in SQLite."""
    initialize_database(db_path)
    rid = str(routine.get("id") or "").strip()
    name = str(routine.get("name") or "").strip()
    steps = [str(s).strip() for s in (routine.get("steps") or []) if str(s).strip()][:12]
    if not rid or not name or not steps:
        raise ValueError("Routine requires id, name, and at least one step.")
    updated_at = str(routine.get("updated_at") or _now_utc())
    _assert_no_forbidden_data(steps, "routines")
    with closing(get_connection(db_path)) as conn:
        with conn:
            conn.execute(
                """
                INSERT INTO routines (id, name, steps_json, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name = excluded.name,
                    steps_json = excluded.steps_json,
                    updated_at = excluded.updated_at
                """,
                (rid, name, json.dumps(steps), updated_at),
            )
    return {"id": rid, "name": name, "steps": steps, "updated_at": updated_at}


def list_routines(db_path: Path) -> list[dict[str, Any]]:
    """Return all saved quick routines ordered by name."""
    initialize_database(db_path)
    with closing(get_connection(db_path)) as conn:
        rows = conn.execute(
            "SELECT id, name, steps_json, updated_at FROM routines ORDER BY name COLLATE NOCASE ASC"
        ).fetchall()
    return [
        {
            "id": row["id"],
            "name": row["name"],
            "steps": json.loads(row["steps_json"]),
            "updated_at": row["updated_at"],
        }
        for row in rows
    ]


def delete_routine(db_path: Path, routine_id: str) -> bool:
    """Delete a saved routine by ID."""
    initialize_database(db_path)
    with closing(get_connection(db_path)) as conn:
        with conn:
            cursor = conn.execute("DELETE FROM routines WHERE id = ?", (routine_id,))
            return cursor.rowcount > 0


def upsert_reminder(db_path: Path, reminder: dict[str, Any]) -> dict[str, Any]:
    """Insert or update a scheduled reminder in SQLite."""
    initialize_database(db_path)
    rid = str(reminder.get("id") or "").strip()
    title = str(reminder.get("title") or "").strip()
    due_at = str(reminder.get("due_at") or "").strip()
    if not rid or not title or not due_at:
        raise ValueError("Reminder requires id, title, and due_at.")
    done = 1 if bool(reminder.get("done", False)) else 0
    updated_at = str(reminder.get("updated_at") or _now_utc())
    _assert_no_forbidden_data(title, "reminders")
    with closing(get_connection(db_path)) as conn:
        with conn:
            conn.execute(
                """
                INSERT INTO reminders (id, title, due_at, done, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    title = excluded.title,
                    due_at = excluded.due_at,
                    done = excluded.done,
                    updated_at = excluded.updated_at
                """,
                (rid, title, due_at, done, updated_at),
            )
    return {"id": rid, "title": title, "due_at": due_at, "done": bool(done), "updated_at": updated_at}


def list_reminders(db_path: Path) -> list[dict[str, Any]]:
    """Return all saved reminders ordered by due time ascending."""
    initialize_database(db_path)
    with closing(get_connection(db_path)) as conn:
        rows = conn.execute(
            "SELECT id, title, due_at, done, updated_at FROM reminders ORDER BY done ASC, due_at ASC"
        ).fetchall()
    return [
        {
            "id": row["id"],
            "title": row["title"],
            "due_at": row["due_at"],
            "done": bool(row["done"]),
            "updated_at": row["updated_at"],
        }
        for row in rows
    ]


def mark_reminder_done(db_path: Path, reminder_id: str, done: bool = True) -> bool:
    """Update done status for a reminder."""
    initialize_database(db_path)
    now = _now_utc()
    with closing(get_connection(db_path)) as conn:
        with conn:
            cursor = conn.execute(
                "UPDATE reminders SET done = ?, updated_at = ? WHERE id = ?",
                (1 if done else 0, now, reminder_id),
            )
            return cursor.rowcount > 0


def delete_reminder(db_path: Path, reminder_id: str) -> bool:
    """Delete a saved reminder by ID."""
    initialize_database(db_path)
    with closing(get_connection(db_path)) as conn:
        with conn:
            cursor = conn.execute("DELETE FROM reminders WHERE id = ?", (reminder_id,))
            return cursor.rowcount > 0
