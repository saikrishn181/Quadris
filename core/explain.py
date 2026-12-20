"""Shared Clipboard & Screen 'Explain This' copilot helpers with secret redaction."""

from __future__ import annotations

import re
from typing import Any

MAX_EXPLAIN_CHARS = 4000

_SCREEN_QUESTION_RE = re.compile(
    r"^(?:(?:hey|ok(?:ay)?|hi)\s+(?:quadris|qadris)[,:\s]*)?"
    r"(?:(?:can|could|do|will)\s+(?:you|u)\s+|please\s+|bro\s+)?"
    r"(?:"
    r"(?:see|look\s+at|read|describe|check|analyze|analyse|inspect|view|watch|scan)\s+(?:my|the|this)\s+screen"
    r"|tell\s+me\s+what(?:'s|\s+is)\s+on\s+(?:my|the|this)\s+screen"
    r"|what(?:'s|\s+is)\s+(?:on|visible\s+on|open\s+on|shown\s+on)\s+(?:my|the|this)\s+screen"
    r"|what\s+am\s+i\s+looking\s+at"
    r"|what\s+app\s+is\s+(?:open|on\s+my\s+screen|running)"
    r"|(?:naa|na)\s+screen\s+(?:chudu|chuudu|lo\s+em\s+undi)"
    r"|screen\s+(?:lo|me|mein|par)\s+(?:em\s+undi|kya\s+hai)"
    r"|(?:mera|meri)\s+screen\s+(?:dekho|dekh|batao|padho)"
    r")"
    r"(?:\s+in\s+(?P<lang>telugu|hindi|english|tenglish|hinglish))?(?:\s+(?:please|bro))?[.!?]*$",
    re.IGNORECASE,
)

_EXPLAIN_RE = re.compile(
    r"^(?:(?:hey|ok(?:ay)?)\s+(?:quadris|qadris)[,:\s]*)?"
    r"(?:please\s+)?(?:explain|summarize|summarise|simplify|translate|fix|clear|solve)\s+"
    r"(?:this|the\s+problem|this\s+problem|this\s+error|the\s+error|what\s+i\s+copied|my\s+clipboard|the\s+clipboard|clipboard|this\s+screen|my\s+screen|the\s+screen)"
    r"(?:\s+in\s+(?P<lang>telugu|hindi|english|tenglish|hinglish))?[.!?]*$"
    r"|^(?:what(?:'s|\s+is)\s+(?:this|the)\s+(?:problem|error)|what\s+does\s+this\s+mean|what\s+is\s+on\s+my\s+screen|what'?s\s+on\s+my\s+screen)[.!?]*$",
    re.IGNORECASE,
)

_LANG_MAP = {
    "telugu": "te",
    "hindi": "hi",
    "english": "en",
    "tenglish": "te-en",
    "hinglish": "hi-en",
}

_SECRET_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bnvapi-[A-Za-z0-9_-]{12,}"),
    re.compile(r"\bAIza[A-Za-z0-9_-]{20,}"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{16,}"),
    re.compile(r"(?i)(password|passwd|api[_-]?key|secret|token)\s*[:=]\s*\S+"),
)


def parse_explain_request(user_text: str) -> dict[str, str] | None:
    """Detect clipboard or screen inspection/explain requests and target language."""
    cleaned = str(user_text or "").strip()
    screen_match = _SCREEN_QUESTION_RE.fullmatch(cleaned)
    if screen_match:
        raw_lang = (screen_match.group("lang") or "").strip().lower()
        return {"source": "screen", "language": _LANG_MAP.get(raw_lang, "auto")}
    match = _EXPLAIN_RE.fullmatch(cleaned)
    if not match:
        return None
    lower = cleaned.lower()
    source = "screen" if "screen" in lower else "clipboard"
    raw_lang = (match.group("lang") or "").strip().lower()
    return {"source": source, "language": _LANG_MAP.get(raw_lang, "auto")}


def is_screen_question(user_text: str) -> bool:
    """Return True when the user asks Quadris to look at, read, or explain the screen."""
    parsed = parse_explain_request(user_text)
    return bool(parsed and parsed.get("source") == "screen")


def redact_sensitive_text(raw_text: str) -> str:
    """Redact API keys, passwords, and tokens before explaining clipboard or screen text."""
    text = str(raw_text or "")[:MAX_EXPLAIN_CHARS]
    for pattern in _SECRET_PATTERNS:
        text = pattern.sub("[REDACTED]", text)
    return text.strip()


def format_screen_elements_text(screen_context: dict[str, Any], max_items: int = 45) -> str:
    """Format active app/window title and visible UI element labels safely with redaction."""
    pkg = str(screen_context.get("packageName") or "").strip()
    title = str(screen_context.get("title") or "").strip()
    lines: list[str] = []
    if title:
        lines.append(f"Window: {title}")
    if pkg:
        lines.append(f"App: {pkg}")
    labels: list[str] = []
    seen: set[str] = set()
    for raw_elem in (screen_context.get("elements") or []):
        if not isinstance(raw_elem, dict):
            continue
        candidate = (
            str(raw_elem.get("text") or "").strip()
            or str(raw_elem.get("label") or "").strip()
            or str(raw_elem.get("desc") or "").strip()
        )
        if not candidate:
            continue
        low = candidate.lower()
        if low in seen:
            continue
        seen.add(low)
        labels.append(candidate[:100])
        if len(labels) >= max_items:
            break
    if labels:
        lines.append("Visible text & controls: " + " | ".join(labels))
    return redact_sensitive_text("\n".join(lines))


def build_explain_prompt(
    content: str,
    source: str = "clipboard",
    language: str = "auto",
    has_image: bool = False,
) -> str:
    """Build a crisp, beginner-friendly prompt to describe or explain screen/clipboard content."""
    safe_content = redact_sensitive_text(content)
    lang_hint = {
        "te": "Explain simply in Telugu.",
        "hi": "Explain simply in Hindi.",
        "en": "Explain simply in clear English.",
        "te-en": "Explain simply in natural Tenglish (Telugu + English).",
        "hi-en": "Explain simply in natural Hinglish (Hindi + English).",
    }.get(language, "Explain simply in plain English (or match the user's language).")
    origin = "active screen" if source == "screen" else "clipboard"
    vision_note = (
        "A live screenshot of the user's screen is attached. Look directly at what is visually shown "
        "together with any detected UI text below, and never pretend to see details that are not there. "
        if has_image
        else ""
    )
    body = safe_content if safe_content else "(No accessibility text elements were detected; rely on the screenshot.)"
    return (
        f"{vision_note}Look at this {origin} content and tell the user directly in 2-5 simple sentences or short bullet points: "
        f"(1) what is currently shown / what any error means, and (2) helpful next steps if there is a problem. {lang_hint}\n\n"
        f"{body}"
    )


def build_offline_explain_summary(content: str, source: str = "clipboard") -> str:
    """Return a helpful offline summary when no Cloud/Ollama model is active."""
    safe = redact_sensitive_text(content)
    if not safe:
        return f"Nothing readable was found in your {source}."
    lines = [ln.strip() for ln in safe.splitlines() if ln.strip()]
    preview = " ".join(lines)[:320]
    word_count = len(safe.split())
    lower = safe.lower()
    hint = (
        "This looks like an error message or traceback."
        if any(w in lower for w in ("error", "exception", "failed", "traceback", "not found"))
        else "Switch Provider to Cloud AI in Settings for a deeper explanation."
    )
    prefix = "Active screen preview" if source == "screen" else "Copied clipboard preview"
    return f"{prefix} ({word_count} words): {preview}\n\n{hint}"
