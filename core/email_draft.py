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
    r"(?:\s+(?:about|regarding|on|for|that)\s+(?P<topic>.+?))?[.!?]*$",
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


_DATE_RE = re.compile(
    r"\b(?:today|tomorrow|yesterday|next\s+(?:week|monday|tuesday|wednesday|thursday|friday|saturday|sunday)|"
    r"monday|tuesday|wednesday|thursday|friday|saturday|sunday|"
    r"jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|"
    r"aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?|"
    r"\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?|\d{1,2}(?:st|nd|rd|th)?\s+(?:of\s+)?(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec))\b",
    re.IGNORECASE,
)
_RESUME_RE = re.compile(r"\b(?:resume|reopen|re-open|back\s+on|next\s+working\s+day|classes?\s+will\s+start)\b", re.IGNORECASE)
_OCCASION_RE = re.compile(
    r"\b(?:due\s+to|because\s+of|on\s+account\s+of|occasion|festival|election|rain|weather|bandh|"
    r"diwali|deepavali|sankranti|pongal|ugadi|dasara|dussehra|christmas|eid|ramzan|holi|"
    r"republic\s+day|independence\s+day|gandhi\s+jayanti|teachers?\s+day|new\s+year|ambe?dkar\s+jayanti)\b",
    re.IGNORECASE,
)
_SENDER_RE = re.compile(
    r"\b(?:principal|headmaster|headmistress|director|manager|hr\b|admin\b|coordinator|class\s+teacher|"
    r"sign(?:\s*off)?\s+(?:as|with)|regards|from\s+[A-Z][a-z]+|my\s+name\s+is)\b",
    re.IGNORECASE,
)
_RECIPIENT_GROUP_RE = re.compile(
    r"\b(?:parents|students|staff|teachers|faculty|team|employees|customers|clients|manager|principal|everyone|all)\b",
    re.IGNORECASE,
)
_TONE_RE = re.compile(
    r"\b(?:formal|informal|casual|friendly|polite|professional|official|school|college|office|notice|announcement)\b",
    re.IGNORECASE,
)


def find_missing_email_details(topic: str, recipient: str = "", raw_text: str = "") -> list[str]:
    """Check which essential email fields are missing from the user's request."""
    combined = " ".join(part for part in (raw_text, topic, recipient) if part).strip()
    lower_topic = topic.lower()
    is_holiday = any(k in lower_topic for k in ("holiday", "leave", "closed"))
    missing: list[str] = []

    has_recipient = bool(
        (recipient and ("@" in recipient or _RECIPIENT_GROUP_RE.search(recipient)))
        or _EMAIL_ADDRESS_RE.search(raw_text)
    )
    if not has_recipient:
        missing.append("recipient")

    if is_holiday:
        if not _OCCASION_RE.search(combined):
            missing.append("reason")
        if not _DATE_RE.search(combined) or not _RESUME_RE.search(combined):
            missing.append("date_resume")
    else:
        if len(topic.split()) < 4:
            missing.append("details")
        if not _DATE_RE.search(combined) and any(k in lower_topic for k in ("meeting", "event", "schedule", "deadline", "invitation", "announcement")):
            missing.append("date")

    if not _SENDER_RE.search(combined):
        missing.append("sender")

    if not _TONE_RE.search(combined):
        missing.append("tone")

    return missing


def build_email_detail_questions(topic: str, recipient: str = "", raw_text: str = "") -> str:
    """Build concise clarifying questions covering ONLY the missing email details."""
    missing = find_missing_email_details(topic, recipient, raw_text)
    if not missing:
        return ""
    header = (
        f"Before I open Gmail and draft the email about \"{topic}\", please share a few quick details:"
        if topic
        else "Before I open Gmail and draft this email, please share a few quick details:"
    )
    prompt_map = {
        "recipient": "Who is receiving this email (email address or group like parents, students, or staff)?",
        "reason": "What is the occasion or reason for the holiday/leave?",
        "date_resume": "What is the exact date, and when will work/classes resume?",
        "details": "What key details or points should be included?",
        "date": "Is there a specific date, time, or deadline to mention?",
        "sender": "What name or role should I sign off with (e.g., Principal, your name)?",
        "tone": "What tone would you like (formal, polite, or casual)?",
    }
    lines = [header]
    for idx, key in enumerate(missing, 1):
        lines.append(f"{idx}. {prompt_map[key]}")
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
