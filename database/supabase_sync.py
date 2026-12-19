"""Zero-dependency Supabase PostgREST cross-device sync for Quadris sessions, memory, routines, and reminders."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import os
import re
from typing import Any
import urllib.error
import urllib.parse
import urllib.request

DEFAULT_SUPABASE_SYNC_ID = "quadris_primary"
SUPABASE_TABLE_NAME = "quadris_sync_state"
_FORBIDDEN_SYNC_KEY_PATTERN = re.compile(
    r"(password|passwd|api[_-]?key|secret|token|auth[_-]?key|credential|audio|pcm|wav)",
    re.IGNORECASE,
)


class SupabaseSyncError(RuntimeError):
    """Raised when Supabase sync configuration, validation, or network request fails."""


class SupabaseSyncSecurityError(ValueError):
    """Raised when sync payloads contain forbidden secret or binary audio fields."""


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _clean_sync_id(raw_id: str | None) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]", "", str(raw_id or "").strip())
    return cleaned[:64] or DEFAULT_SUPABASE_SYNC_ID


def _assert_safe_sync_data(value: Any, context: str = "sync_payload") -> None:
    if isinstance(value, (bytes, bytearray, memoryview)):
        raise SupabaseSyncSecurityError(f"Refusing to sync binary audio data in {context}.")
    if isinstance(value, dict):
        for key, item in value.items():
            if isinstance(key, str) and _FORBIDDEN_SYNC_KEY_PATTERN.search(key):
                raise SupabaseSyncSecurityError(f"Refusing to sync secret/audio field '{key}' in {context}.")
            _assert_safe_sync_data(item, context)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _assert_safe_sync_data(item, context)


def get_supabase_config(
    url_override: str | None = None,
    key_override: str | None = None,
    sync_id_override: str | None = None,
) -> dict[str, str]:
    """Read Supabase URL, API key, and sync profile ID from overrides or environment."""
    raw_url = (
        str(url_override or "").strip()
        or os.environ.get("QUADRIS_SUPABASE_URL", "").strip()
        or os.environ.get("SUPABASE_URL", "").strip()
    ).rstrip("/")
    raw_key = (
        str(key_override or "").strip()
        or os.environ.get("QUADRIS_SUPABASE_KEY", "").strip()
        or os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
        or os.environ.get("SUPABASE_ANON_KEY", "").strip()
    )
    sync_id = _clean_sync_id(
        sync_id_override or os.environ.get("QUADRIS_SUPABASE_SYNC_ID") or DEFAULT_SUPABASE_SYNC_ID
    )
    return {"url": raw_url, "key": raw_key, "sync_id": sync_id}


def is_supabase_configured(
    url_override: str | None = None,
    key_override: str | None = None,
) -> bool:
    """Return True when both Supabase project URL and API key are configured."""
    cfg = get_supabase_config(url_override=url_override, key_override=key_override)
    return bool(cfg["url"] and cfg["key"])


def _validate_supabase_config(cfg: dict[str, str]) -> None:
    url = cfg.get("url", "")
    key = cfg.get("key", "")
    if not url or not key:
        raise SupabaseSyncError(
            "Supabase is not configured. Set SUPABASE_URL and SUPABASE_ANON_KEY (or QUADRIS_SUPABASE_URL / QUADRIS_SUPABASE_KEY)."
        )
    if not (url.startswith("https://") or url.startswith("http://localhost") or url.startswith("http://127.0.0.1")):
        raise SupabaseSyncError("Supabase URL must start with https://.")


def sanitize_sync_payload(payload: dict[str, Any] | None) -> dict[str, Any]:
    """Validate and normalize sessions, memory facts, routines, and reminders for sync."""
    raw = payload if isinstance(payload, dict) else {}
    _assert_safe_sync_data(raw)

    sessions: list[dict[str, Any]] = []
    for item in raw.get("sessions") or []:
        if not isinstance(item, dict):
            continue
        sid = str(item.get("id") or "").strip()
        if not sid:
            continue
        msgs: list[dict[str, str]] = []
        for m in item.get("messages") or []:
            if not isinstance(m, dict):
                continue
            role = str(m.get("role") or "").strip()
            content = str(m.get("content") or "")
            if role in {"user", "assistant", "system", "tool"} and content:
                msgs.append(
                    {
                        "role": role,
                        "content": content,
                        "timestamp": str(m.get("timestamp") or ""),
                    }
                )
        sessions.append(
            {
                "id": sid,
                "title": str(item.get("title") or "New Chat").strip()[:80] or "New Chat",
                "created_at": str(item.get("created_at") or ""),
                "updated_at": str(item.get("updated_at") or ""),
                "messages": msgs[-120:],
            }
        )

    memory_facts: list[dict[str, str]] = []
    for item in raw.get("memory_facts") or []:
        if not isinstance(item, dict):
            continue
        k = str(item.get("key") or item.get("fact_key") or "").strip()
        v = str(item.get("value") or "").strip()
        if not k or not v:
            continue
        memory_facts.append(
            {
                "key": k,
                "label": str(item.get("label") or k).strip(),
                "value": v,
                "updated_at": str(item.get("updated_at") or ""),
            }
        )

    routines: list[dict[str, Any]] = []
    for item in raw.get("routines") or []:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()
        steps = [str(s).strip() for s in (item.get("steps") or []) if str(s).strip()]
        if name and steps:
            routines.append(
                {
                    "id": str(item.get("id") or name.lower().replace(" ", "_")),
                    "name": name,
                    "steps": steps[:12],
                    "updated_at": str(item.get("updated_at") or ""),
                }
            )

    reminders: list[dict[str, Any]] = []
    for item in raw.get("reminders") or []:
        if not isinstance(item, dict):
            continue
        rid = str(item.get("id") or "").strip()
        title = str(item.get("title") or "").strip()
        due_at = str(item.get("due_at") or "").strip()
        if rid and title and due_at:
            reminders.append(
                {
                    "id": rid,
                    "title": title,
                    "due_at": due_at,
                    "done": bool(item.get("done", False)),
                    "updated_at": str(item.get("updated_at") or ""),
                }
            )

    return {
        "sessions": sessions[:40],
        "memory_facts": memory_facts[:120],
        "routines": routines[:50],
        "reminders": reminders[:100],
    }


def merge_sync_states(local_raw: dict[str, Any] | None, remote_raw: dict[str, Any] | None) -> dict[str, Any]:
    """Deterministically merge local and remote Quadris sync states without losing updates."""
    local = sanitize_sync_payload(local_raw)
    remote = sanitize_sync_payload(remote_raw)

    merged_sessions: dict[str, dict[str, Any]] = {}
    for s in remote["sessions"] + local["sessions"]:
        sid = s["id"]
        prev = merged_sessions.get(sid)
        if prev is None:
            merged_sessions[sid] = s
            continue
        s_ts = s.get("updated_at", "")
        p_ts = prev.get("updated_at", "")
        if (s_ts > p_ts) or (s_ts == p_ts and len(s["messages"]) >= len(prev["messages"])):
            merged_sessions[sid] = s
    sessions_sorted = sorted(
        merged_sessions.values(),
        key=lambda x: (str(x.get("updated_at", "")), len(x.get("messages", []))),
        reverse=True,
    )[:40]

    merged_facts: dict[str, dict[str, str]] = {}
    for f in remote["memory_facts"] + local["memory_facts"]:
        k = f["key"]
        prev = merged_facts.get(k)
        if prev is None or f.get("updated_at", "") >= prev.get("updated_at", ""):
            merged_facts[k] = f

    merged_routines: dict[str, dict[str, Any]] = {}
    for r in remote["routines"] + local["routines"]:
        rid = str(r["id"]).lower()
        prev = merged_routines.get(rid)
        if prev is None or r.get("updated_at", "") >= prev.get("updated_at", ""):
            merged_routines[rid] = r

    merged_reminders: dict[str, dict[str, Any]] = {}
    for rem in remote["reminders"] + local["reminders"]:
        rid = rem["id"]
        prev = merged_reminders.get(rid)
        if prev is None or rem.get("updated_at", "") >= prev.get("updated_at", ""):
            merged_reminders[rid] = rem

    return {
        "sessions": sessions_sorted,
        "memory_facts": list(merged_facts.values())[:120],
        "routines": list(merged_routines.values())[:50],
        "reminders": list(merged_reminders.values())[:100],
    }


def pull_sync_state(
    url_override: str | None = None,
    key_override: str | None = None,
    sync_id_override: str | None = None,
    timeout: float = 10.0,
) -> dict[str, Any]:
    """Fetch remote state from Supabase PostgREST table quadris_sync_state."""
    cfg = get_supabase_config(url_override, key_override, sync_id_override)
    _validate_supabase_config(cfg)

    encoded_id = urllib.parse.quote(cfg["sync_id"], safe="")
    endpoint = (
        f"{cfg['url']}/rest/v1/{SUPABASE_TABLE_NAME}"
        f"?sync_id=eq.{encoded_id}"
        "&select=sync_id,sessions_json,memory_facts_json,routines_json,reminders_json,updated_at"
    )
    req = urllib.request.Request(
        endpoint,
        headers={
            "apikey": cfg["key"],
            "Authorization": f"Bearer {cfg['key']}",
            "Accept": "application/json",
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            rows = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="ignore")
        raise SupabaseSyncError(f"Supabase pull failed ({exc.code}): {body or exc.reason}") from exc
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError) as exc:
        raise SupabaseSyncError(f"Supabase pull failed: {exc}") from exc

    if not isinstance(rows, list) or not rows:
        return {"sessions": [], "memory_facts": [], "routines": [], "reminders": [], "updated_at": ""}

    row = rows[0] if isinstance(rows[0], dict) else {}
    normalized = sanitize_sync_payload(
        {
            "sessions": row.get("sessions_json") or [],
            "memory_facts": row.get("memory_facts_json") or [],
            "routines": row.get("routines_json") or [],
            "reminders": row.get("reminders_json") or [],
        }
    )
    normalized["updated_at"] = str(row.get("updated_at") or "")
    return normalized


def push_sync_state(
    state_payload: dict[str, Any],
    url_override: str | None = None,
    key_override: str | None = None,
    sync_id_override: str | None = None,
    timeout: float = 10.0,
) -> dict[str, Any]:
    """Upsert normalized Quadris sync state to Supabase PostgREST."""
    cfg = get_supabase_config(url_override, key_override, sync_id_override)
    _validate_supabase_config(cfg)
    safe_state = sanitize_sync_payload(state_payload)
    now_iso = _now_utc()

    row_body = {
        "sync_id": cfg["sync_id"],
        "sessions_json": safe_state["sessions"],
        "memory_facts_json": safe_state["memory_facts"],
        "routines_json": safe_state["routines"],
        "reminders_json": safe_state["reminders"],
        "updated_at": now_iso,
    }
    endpoint = f"{cfg['url']}/rest/v1/{SUPABASE_TABLE_NAME}?on_conflict=sync_id"
    req = urllib.request.Request(
        endpoint,
        data=json.dumps(row_body).encode("utf-8"),
        headers={
            "apikey": cfg["key"],
            "Authorization": f"Bearer {cfg['key']}",
            "Content-Type": "application/json",
            "Prefer": "resolution=merge-duplicates,return=minimal",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout):
            pass
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="ignore")
        raise SupabaseSyncError(f"Supabase push failed ({exc.code}): {body or exc.reason}") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise SupabaseSyncError(f"Supabase push failed: {exc}") from exc

    return {**safe_state, "updated_at": now_iso}


def sync_state_with_supabase(
    local_state: dict[str, Any] | None,
    url_override: str | None = None,
    key_override: str | None = None,
    sync_id_override: str | None = None,
    timeout: float = 10.0,
) -> dict[str, Any]:
    """Pull remote state from Supabase, merge with local state, and push the merged result."""
    remote = pull_sync_state(
        url_override=url_override,
        key_override=key_override,
        sync_id_override=sync_id_override,
        timeout=timeout,
    )
    merged = merge_sync_states(local_state, remote)
    return push_sync_state(
        merged,
        url_override=url_override,
        key_override=key_override,
        sync_id_override=sync_id_override,
        timeout=timeout,
    )
