"""Parsing and normalization helpers for Quadris custom routines and scheduled reminders."""

from __future__ import annotations

from datetime import datetime, timedelta
import re
from typing import Any
import uuid


def _slug_id(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", name.strip().lower()).strip("_")
    return slug[:48] or f"routine_{uuid.uuid4().hex[:8]}"


def _strip_lead(raw_text: str) -> str:
    cleaned = raw_text.strip()
    lead = re.compile(
        r"^(?:hey\s+(?:quadris|qadris)|ok(?:ay)?\s+(?:quadris|qadris)|quadris|qadris|please|can\s+you|could\s+you|bro)\b[\s,:-]*",
        re.IGNORECASE,
    )
    while cleaned:
        nxt = lead.sub("", cleaned, count=1).strip()
        if nxt == cleaned:
            break
        cleaned = nxt
    return cleaned


def parse_save_routine_command(raw_text: str) -> dict[str, Any] | None:
    """Parse commands like 'save routine morning: open youtube; open gmail'."""
    cleaned = _strip_lead(raw_text)
    match = re.fullmatch(
        r"(?:save|create|add|make)\s+(?:a\s+)?(?:quick\s+)?routine\s+(?:called\s+|named\s+)?([a-zA-Z0-9 _-]{2,40}?)\s*[:=-]\s*(.+)",
        cleaned,
        re.IGNORECASE,
    )
    if not match:
        return None
    name = match.group(1).strip()
    raw_steps = match.group(2).strip()
    if ";" in raw_steps:
        parts = [p.strip() for p in raw_steps.split(";")]
    elif "|" in raw_steps:
        parts = [p.strip() for p in raw_steps.split("|")]
    elif "," in raw_steps:
        parts = [p.strip() for p in raw_steps.split(",")]
    else:
        parts = [p.strip() for p in re.split(r"\s+then\s+", raw_steps, flags=re.IGNORECASE)]
    steps = [p for p in parts if p][:12]
    if not name or not steps:
        return None
    return {
        "id": _slug_id(name),
        "name": name,
        "steps": steps,
        "updated_at": datetime.now().astimezone().isoformat(),
    }


def parse_run_routine_command(raw_text: str) -> str | None:
    """Parse commands like 'run morning routine' or 'run routine morning'."""
    cleaned = _strip_lead(raw_text)
    patterns = (
        r"(?:run|start|execute|trigger)\s+(?:my\s+)?routine\s+([a-zA-Z0-9 _-]{2,40}?)[.!?]*$",
        r"(?:run|start|execute|trigger)\s+(?:my\s+)?([a-zA-Z0-9 _-]{2,40}?)\s+routine[.!?]*$",
    )
    for pat in patterns:
        match = re.fullmatch(pat, cleaned, re.IGNORECASE)
        if match:
            name = match.group(1).strip()
            if name:
                return name
    return None


def parse_list_command(raw_text: str) -> str | None:
    """Return 'routines' or 'reminders' when the user asks to list saved items."""
    cleaned = _strip_lead(raw_text).lower().rstrip(".!?")
    if re.fullmatch(r"(?:(?:list|show|view)\s+(?:all\s+)?(?:my\s+)?|my\s+)(?:saved\s+)?(?:quick\s+)?routines?", cleaned):
        return "routines"
    if re.fullmatch(r"(?:(?:list|show|view)\s+(?:all\s+)?(?:my\s+)?|my\s+)(?:scheduled\s+|active\s+)?reminders?", cleaned):
        return "reminders"
    return None


def parse_reminder_command(raw_text: str, now_dt: datetime | None = None) -> dict[str, Any] | None:
    """Parse relative ('in 10 minutes') or clock ('at 7 PM' / 'at 19:30') reminders."""
    cleaned = _strip_lead(raw_text)
    base_now = now_dt or datetime.now().astimezone()

    rel_match = re.fullmatch(
        r"(?:remind\s+me|set\s+(?:a\s+)?reminder)\s+in\s+(\d{1,4})\s+(second|seconds|sec|secs|minute|minutes|min|mins|hour|hours|hr|hrs)\s+(?:to\s+|about\s+|for\s+)?(.+?)[.!?]*$",
        cleaned,
        re.IGNORECASE,
    )
    if rel_match:
        amount = max(1, int(rel_match.group(1)))
        unit = rel_match.group(2).lower()
        title = rel_match.group(3).strip()
        if not title:
            return None
        if unit.startswith("sec"):
            due = base_now + timedelta(seconds=amount)
        elif unit.startswith("h"):
            due = base_now + timedelta(hours=amount)
        else:
            due = base_now + timedelta(minutes=amount)
        return {
            "id": f"rem_{uuid.uuid4().hex[:10]}",
            "title": title[:160],
            "due_at": due.isoformat(),
            "done": False,
            "updated_at": base_now.isoformat(),
        }

    abs_match = re.fullmatch(
        r"(?:remind\s+me|set\s+(?:a\s+)?reminder)\s+(?:at\s+)?(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\s+(?:to\s+|about\s+|for\s+)?(.+?)[.!?]*$",
        cleaned,
        re.IGNORECASE,
    )
    if abs_match:
        hour = int(abs_match.group(1))
        minute = int(abs_match.group(2) or "0")
        ampm = (abs_match.group(3) or "").lower()
        title = abs_match.group(4).strip()
        if not title or minute < 0 or minute > 59:
            return None
        if ampm:
            if hour < 1 or hour > 12:
                return None
            if ampm == "pm" and hour != 12:
                hour += 12
            elif ampm == "am" and hour == 12:
                hour = 0
        elif hour < 0 or hour > 23:
            return None
        due = base_now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if due <= base_now:
            due = due + timedelta(days=1)
        return {
            "id": f"rem_{uuid.uuid4().hex[:10]}",
            "title": title[:160],
            "due_at": due.isoformat(),
            "done": False,
            "updated_at": base_now.isoformat(),
        }

    return None


def find_routine_by_name(routines: list[dict[str, Any]], query: str) -> dict[str, Any] | None:
    """Locate a saved routine by case-insensitive exact name, ID, or partial match."""
    clean = query.strip().lower()
    if not clean:
        return None
    slug = _slug_id(clean)
    exact = next(
        (
            r for r in routines
            if str(r.get("name", "")).strip().lower() == clean or str(r.get("id", "")).strip().lower() == slug
        ),
        None,
    )
    if exact is not None:
        return exact
    return next((r for r in routines if clean in str(r.get("name", "")).strip().lower()), None)
