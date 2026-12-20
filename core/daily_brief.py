"""Shared Personal Daily Brief detector and formatter for Windows, Web, and Android."""

from __future__ import annotations

from datetime import datetime
import re
from typing import Any

_DAILY_BRIEF_RE = re.compile(
    r"^(?:(?:hey|ok(?:ay)?|hi|hello)\s+quadris[,:\s]*)?"
    r"(?:"
    r"(?:give\s+me\s+|show\s+(?:me\s+)?|tell\s+(?:me\s+)?|read\s+(?:me\s+)?)?(?:my\s+|the\s+)?(?:today'?s?|daily|morning)\s+(?:brief(?:ing)?|summary|plan|agenda|schedule|update)"
    r"|what(?:'s|\s+is|\s+are)\s+(?:the\s+|my\s+)?(?:on\s+|for\s+)?today(?:'s\s+(?:plan|brief|schedule|tasks|agenda))?"
    r"|what\s+do\s+i\s+have\s+(?:for\s+|on\s+)?today"
    r"|good\s+(?:morning|afternoon|evening)(?:\s+quadris)?"
    r"|brief\s+me"
    r")[\s.!?]*$",
    re.IGNORECASE,
)


def is_daily_brief_request(user_text: str) -> bool:
    """Return True when the user asks for today's brief, schedule, or morning greeting."""
    return bool(_DAILY_BRIEF_RE.fullmatch(str(user_text or "").strip()))


def _greeting_for_hour(hour: int) -> str:
    if hour < 12:
        return "Good morning!"
    if hour < 17:
        return "Good afternoon!"
    return "Good evening!"


def build_daily_brief(
    reminders: list[dict[str, Any]] | None = None,
    routines: list[dict[str, Any]] | None = None,
    chats: list[dict[str, Any]] | None = None,
    memory_facts: list[dict[str, Any]] | None = None,
    *,
    now: datetime | None = None,
) -> str:
    """Build a concise, spoken-friendly daily brief from reminders, routines, chats, and memory."""
    current = now or datetime.now()
    today_prefix = current.strftime("%Y-%m-%d")
    pretty_date = current.strftime("%A, %d %B %Y")
    lines = [f"{_greeting_for_hour(current.hour)} Here is your brief for {pretty_date}:"]

    active_reminders = [
        item for item in (reminders or []) if isinstance(item, dict) and not item.get("done")
    ]
    today_items: list[dict[str, Any]] = []
    upcoming_items: list[dict[str, Any]] = []
    for rem in active_reminders:
        due_str = str(rem.get("due_at", "")).strip()
        if due_str.startswith(today_prefix):
            today_items.append(rem)
        else:
            upcoming_items.append(rem)

    if today_items:
        lines.append(f"\nToday's Reminders ({len(today_items)}):")
        for rem in today_items[:6]:
            due_part = str(rem.get("due_at", ""))[11:16] or "today"
            lines.append(f"- {rem.get('title', 'Reminder')} ({due_part})")
    elif active_reminders:
        lines.append(f"\nReminders: Nothing due today ({len(active_reminders)} upcoming).")
    else:
        lines.append("\nReminders: None scheduled yet.")

    if upcoming_items and today_items:
        lines.append(f"Upcoming later: {len(upcoming_items)} more reminder(s).")

    routine_list = [item for item in (routines or []) if isinstance(item, dict) and item.get("name")]
    if routine_list:
        names = ", ".join(str(r["name"]) for r in routine_list[:5])
        lines.append(f"\nQuick Routines ({len(routine_list)}): {names}")
    else:
        lines.append("\nQuick Routines: None saved yet.")

    chat_list = [item for item in (chats or []) if isinstance(item, dict) and item.get("title")]
    if chat_list:
        recent_titles = ", ".join(str(c["title"]) for c in chat_list[:3])
        lines.append(f"\nRecent Chats: {recent_titles}")

    mem_count = len([m for m in (memory_facts or []) if isinstance(m, dict)])
    if mem_count > 0:
        lines.append(f"\nSaved Memory Items: {mem_count}")

    lines.append("\nSay any routine name, ask to add a reminder, or give me a task to start.")
    return "\n".join(lines)
