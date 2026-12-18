"""Cross-chat memory extraction, contact email resolution, and prompt context builder."""

from __future__ import annotations

import re
from typing import Any

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_SECRET_WORDS_RE = re.compile(r"\b(password|passwd|api[_-]?key|secret|token|pin|otp|cvv)\b", re.IGNORECASE)
_STOP_NAMES = frozenset(
    {
        "this",
        "that",
        "my",
        "the",
        "and",
        "here",
        "is",
        "are",
        "mail",
        "email",
        "send",
        "draft",
        "write",
        "open",
        "gmail",
        "to",
        "about",
        "for",
        "with",
        "his",
        "her",
        "their",
    }
)
_RELATION_RE = re.compile(
    r"\bmy\s+(friend|best\s+friend|boss|manager|mom|mother|dad|father|brother|sister|wife|husband|partner|teacher|sir|madam|colleague|client)\b(?:\s+([A-Za-z]{2,24}))?",
    re.IGNORECASE,
)


def _clean_slug(raw: str) -> str:
    return re.sub(r"\s+", " ", raw.strip().lower())


def extract_memory_facts(text: str) -> list[dict[str, str]]:
    """Extract safe persistent contacts, emails, and user facts from one message."""
    if not isinstance(text, str) or not text.strip():
        return []
    cleaned = text.strip()
    if _SECRET_WORDS_RE.search(cleaned):
        return []

    facts: dict[str, dict[str, str]] = {}

    for match in _EMAIL_RE.finditer(cleaned):
        email = match.group(0).strip()
        prefix = cleaned[max(0, match.start() - 70) : match.start()]
        tail_prefix = prefix.strip()

        rel_matches = list(_RELATION_RE.finditer(tail_prefix))
        if rel_matches:
            rel_match = rel_matches[-1]
            relation = _clean_slug(rel_match.group(1))
            person_name = (rel_match.group(2) or "").strip()
            if person_name.lower() in _STOP_NAMES or person_name.lower() in {"mail", "email", "id"}:
                person_name = ""
            rel_key = f"contact:my {relation}"
            rel_label = f"My {relation.title()}" + (f" ({person_name})" if person_name else "")
            facts[rel_key] = {"key": rel_key, "label": rel_label, "value": email}
            if person_name:
                name_key = f"contact:{person_name.lower()}"
                facts[name_key] = {"key": name_key, "label": person_name, "value": email}
            continue

        if re.search(
            r"(?:this\s+is\s+my|my\s+own|my)\s+(?:e?mail|mail)(?:\s+id)?(?:\s+is|:)?\s*$",
            tail_prefix,
            re.IGNORECASE,
        ):
            facts["my_email"] = {"key": "my_email", "label": "My Email", "value": email}
            continue

        named = re.search(
            r"\b([A-Za-z]{2,24})(?:'s)?\s+(?:e?mail|mail)(?:\s+id)?(?:\s+is|:)?\s*$",
            tail_prefix,
            re.IGNORECASE,
        )
        if named:
            candidate = named.group(1).strip()
            if candidate.lower() not in _STOP_NAMES:
                key = f"contact:{candidate.lower()}"
                facts[key] = {"key": key, "label": candidate, "value": email}

    name_match = re.search(
        r"\bmy\s+name\s+is\s+([A-Za-z][A-Za-z\s]{1,30}?)(?:[.!,\n]|$)",
        cleaned,
        re.IGNORECASE,
    )
    if name_match:
        user_name = re.sub(r"\s+", " ", name_match.group(1)).strip()
        if user_name and user_name.lower() not in _STOP_NAMES:
            facts["user_name"] = {"key": "user_name", "label": "User Name", "value": user_name}

    rem_match = re.match(
        r"^(?:hey\s+(?:qadris|quadris)|qadris|quadris|please)?[\s,]*(?:remember|note\s+down|keep\s+in\s+mind|from\s+now\s+on|next\s+time)(?:\s+that)?[\s,:]*(.+)$",
        cleaned,
        re.IGNORECASE,
    )
    if rem_match:
        fact_val = rem_match.group(1).strip()[:220]
        if fact_val:
            slug = re.sub(r"[^a-z0-9]+", "_", fact_val[:40].lower()).strip("_") or "note"
            key = f"fact:{slug}"
            facts[key] = {"key": key, "label": "Remembered", "value": fact_val}

    lesson_match = re.search(
        r"\b(?:you\s+made\s+a\s+mistake|that\s+was\s+(?:wrong|a\s+mistake)|learn\s+from\s+(?:this|your\s+mistake)|don't\s+do|do\s+not\s+do|never\s+do|instead\s+of)\b(.+)$",
        cleaned,
        re.IGNORECASE,
    )
    if lesson_match and len(cleaned) <= 260:
        lesson_val = cleaned[:220]
        slug = re.sub(r"[^a-z0-9]+", "_", lesson_val[:40].lower()).strip("_") or "lesson"
        key = f"lesson:{slug}"
        facts[key] = {"key": key, "label": "Lesson Learned", "value": lesson_val}

    return list(facts.values())


def resolve_recipient_from_memory(
    recipient_hint: str,
    facts: list[dict[str, Any]],
) -> str | None:
    """Resolve a spoken recipient like 'my friend' or 'Rahul' from saved memory facts."""
    hint = _clean_slug(recipient_hint).strip(".,!?\"'")
    if not hint:
        return None
    if _EMAIL_RE.fullmatch(hint):
        return hint

    email_facts = [
        item
        for item in facts
        if isinstance(item, dict) and _EMAIL_RE.fullmatch(str(item.get("value", "")).strip())
    ]
    if not email_facts:
        return None

    if hint in {"me", "myself", "my mail", "my email"}:
        for item in email_facts:
            if item.get("key") == "my_email":
                return str(item["value"]).strip()

    stripped_my = hint[3:].strip() if hint.startswith("my ") else hint
    direct_keys = {f"contact:{hint}", f"contact:my {stripped_my}", f"contact:{stripped_my}"}
    for item in email_facts:
        k = str(item.get("key", "")).lower()
        if k in direct_keys:
            return str(item["value"]).strip()

    for item in email_facts:
        label = str(item.get("label", "")).lower()
        k = str(item.get("key", "")).lower()
        if stripped_my and (stripped_my in label or stripped_my in k):
            return str(item["value"]).strip()

    return None


def format_memory_context(
    facts: list[dict[str, Any]],
    past_chats: list[dict[str, Any]] | None = None,
) -> str:
    """Build a compact cross-chat memory block for system prompt injection."""
    lines: list[str] = []
    if facts:
        lines.append("Saved User Memory (persisted across all chats):")
        for item in facts[:30]:
            label = str(item.get("label") or item.get("key") or "Fact").strip()
            value = str(item.get("value") or "").strip()
            if value:
                lines.append(f"- {label}: {value}")
    if past_chats:
        snippets: list[str] = []
        for chat in past_chats[:6]:
            title = str(chat.get("title") or "Previous Chat").strip()
            summary = str(chat.get("summary") or "").strip()
            if summary:
                snippets.append(f"- [{title}] {summary}")
        if snippets:
            lines.append("Recent Past Chats Context:")
            lines.extend(snippets)
    return "\n".join(lines)
