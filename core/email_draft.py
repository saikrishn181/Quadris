"""Interactive email draft detail-gathering and human-style professional composition."""

from __future__ import annotations

import re
from typing import Any

_EMAIL_ADDRESS_RE = re.compile(r"[^\s,;<>]+@[^\s,;<>]+\.[^\s,;<>]+")
_BRIEF_EMAIL_RE = re.compile(
    r"^(?:(?:hey\s+quadris|ok(?:ay)?\s+quadris|quadris|please|can\s+you|could\s+you)\s+)*"
    r"(?:(?:open|launch)\s+(?:gmail|mail|email)\s+(?:and\s+)?)?"
    r"(?:draft|write|compose)\s+(?:an?\s+)?(?:gmail|e?mail|mail)"
    r"(?:\s+to\s+(?P<recipient>[^:]+?))?"
    r"(?:\s+(?:about|regarding|on|for)\s+(?P<topic>.+?))?[.!?]*$",
    re.IGNORECASE,
)

_CANCEL_RE = re.compile(r"^(?:cancel|stop|never\s*mind|skip\s+email|abort)[.!?]*$", re.IGNORECASE)
_SKIP_DETAILS_RE = re.compile(r"^(?:skip|skip\s+details|go\s+ahead|just\s+draft\s+it|draft\s+it\s+now)[.!?]*$", re.IGNORECASE)
_EXPLICIT_BODY_RE = re.compile(r"\b(?:saying|with\s+(?:body|text)|body\s*:)\b", re.IGNORECASE)


def detect_brief_email_draft_request(user_text: str) -> dict[str, str] | None:
    """Detect brief Gmail/email draft prompts that should ask for details before drafting."""
    cleaned = str(user_text or "").strip()
    if not cleaned or _EXPLICIT_BODY_RE.search(cleaned):
        return None
    if ":" in cleaned and len(cleaned) > 48:
        return None
    match = _BRIEF_EMAIL_RE.fullmatch(cleaned)
    if not match:
        return None
    raw_recipient = (match.group("recipient") or "").strip().strip(",.")
    raw_topic = (match.group("topic") or "").strip().strip(",.")
    raw_topic = re.sub(r"^that\s+", "", raw_topic, flags=re.IGNORECASE).strip()
    if raw_topic and len(raw_topic.split()) >= 35:
        return None
    return {
        "topic": raw_topic,
        "recipient": raw_recipient,
    }


def build_email_detail_questions(topic: str, recipient: str = "") -> str:
    """Build concise clarifying questions before drafting a polished professional email."""
    lower_topic = topic.lower()
    header = (
        f"Before I open Gmail and draft the email about \"{topic}\", please share a few quick details:"
        if topic
        else "Before I open Gmail and draft this email, please share a few quick details:"
    )
    lines = [header]
    if "holiday" in lower_topic or "leave" in lower_topic or "closed" in lower_topic:
        lines.append("1. What is the occasion or reason for the holiday/leave?")
        lines.append("2. Exact date (and when work/classes resume)?")
    else:
        lines.append("1. What key details or points should be included?")
        lines.append("2. Any date, time, or deadline to mention?")
    if recipient:
        lines.append(f"3. Confirm recipient ('{recipient}') and what name should I sign off with?")
    else:
        lines.append("3. Who is receiving it (email address or group) and what name should I sign off with?")
    lines.append("Reply with those details (or say 'go ahead' to draft with defaults, or 'cancel' to stop).")
    return "\n".join(lines)


def is_email_draft_cancel(text: str) -> bool:
    """Return True when the user cancels a pending interactive email draft."""
    return bool(_CANCEL_RE.fullmatch(str(text or "").strip()))


def is_email_draft_skip_details(text: str) -> bool:
    """Return True when the user wants Quadris to draft right away without extra details."""
    return bool(_SKIP_DETAILS_RE.fullmatch(str(text or "").strip()))


def extract_email_address(text: str) -> str:
    """Extract the first valid email address from freeform text, if present."""
    match = _EMAIL_ADDRESS_RE.search(str(text or ""))
    return match.group(0).strip() if match else ""


def parse_ai_email_draft(raw_text: str, fallback_subject: str) -> tuple[str, str]:
    """Extract Subject and Body from a model-generated email draft."""
    cleaned = str(raw_text or "").strip()
    if not cleaned:
        return fallback_subject, ""
    lines = cleaned.splitlines()
    subject = fallback_subject
    body_start = 0
    for idx, line in enumerate(lines[:5]):
        stripped = line.strip()
        if stripped.lower().startswith("subject:"):
            candidate = stripped.split(":", 1)[1].strip()
            if candidate:
                subject = candidate
            body_start = idx + 1
            break
    body = "\n".join(lines[body_start:]).strip()
    return subject, body or cleaned


def build_professional_email_draft(
    topic: str,
    details: str = "",
    recipient: str = "",
    sender_name: str = "",
) -> tuple[str, str]:
    """Compose a polished, human-sounding email draft from topic and user-provided details."""
    clean_topic = topic.strip().rstrip(".") or "Update"
    clean_details = details.strip()
    if is_email_draft_skip_details(clean_details):
        clean_details = ""

    clean_sender = sender_name.strip()
    if not clean_sender:
        sign_match = re.search(
            r"(?:thanks|regards|from|sign\s*off|name\s+is|i\s+am)[,:\s]+([A-Za-z][A-Za-z .]{1,30})[.!?]*$",
            clean_details,
            re.IGNORECASE,
        )
        if sign_match:
            clean_sender = sign_match.group(1).strip()

    lower_topic = clean_topic.lower()
    if "holiday" in lower_topic or "closed" in lower_topic:
        is_school = "school" in lower_topic or "college" in lower_topic or "school" in clean_details.lower()
        subject = f"Holiday Notice: {clean_topic[0].upper()}{clean_topic[1:]}"
        if "tomorrow" in lower_topic and len(clean_topic) < 40:
            subject = "Notice: Public Holiday Tomorrow" if "public" in lower_topic else "Notice: Holiday Tomorrow"
        if is_school:
            greeting = "Dear Parents, Students, and Staff," if not recipient or "@" not in recipient else "Hello,"
        else:
            greeting = "Dear Team," if not recipient or "@" not in recipient else "Hello,"
        paragraphs = [
            greeting,
            (
                "This is to inform you that tomorrow will be observed as a public holiday."
                if "public" in lower_topic
                else "I am writing to inform you that tomorrow will be observed as a holiday."
            ),
        ]
        if clean_details:
            paragraphs.append(f"Details: {clean_details}")
        else:
            paragraphs.append("Regular classes/schedules will resume on the next working day." if is_school else "Regular schedules will resume on the next working day.")
        paragraphs.append("Please plan accordingly and reach out if you have any questions.")
    else:
        cap_topic = f"{clean_topic[0].upper()}{clean_topic[1:]}"
        subject = cap_topic[:72]
        greeting = "Hello,"
        paragraphs = [
            greeting,
            f"I am reaching out regarding {clean_topic}.",
        ]
        if clean_details:
            paragraphs.append(clean_details)
        paragraphs.append("Please let me know if you need any further information.")

    closing = f"Best regards,\n{clean_sender}" if clean_sender else "Best regards,"
    paragraphs.append(closing)
    return subject, "\n\n".join(paragraphs)


def build_email_composer_prompt(topic: str, details: str, recipient: str = "") -> str:
    """Build a focused prompt instructing the active AI model to write a crisp human email."""
    detail_line = details.strip() or "No extra details provided; keep placeholders minimal and professional."
    recipient_line = recipient.strip() or "unspecified recipient"
    return (
        "Write a concise, natural, professional email draft.\n"
        f"Topic: {topic or 'General update'}\n"
        f"Recipient: {recipient_line}\n"
        f"Details provided by user: {detail_line}\n"
        "Output format strictly:\n"
        "Subject: <short clear subject>\n\n"
        "<greeting>\n\n"
        "<clear polished body incorporating the user's details, never copying the prompt verbatim>\n\n"
        "<polite closing>"
    )
