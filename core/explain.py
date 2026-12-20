"""Shared Clipboard & Screen 'Explain This' copilot helpers with secret redaction."""

from __future__ import annotations

import re
from typing import Any

MAX_EXPLAIN_CHARS = 4000

_EXPLAIN_RE = re.compile(
    r"^(?:(?:hey|ok(?:ay)?)\s+quadris[,:\s]*)?"
    r"(?:please\s+)?(?:explain|summarize|summarise|simplify|translate|fix|clear|solve)\s+"
    r"(?:this|the\s+problem|this\s+problem|this\s+error|the\s+error|what\s+i\s+copied|my\s+clipboard|the\s+clipboard|clipboard|this\s+screen|my\s+screen|the\s+screen)"
    r"(?:\s+in\s+(?P<lang>telugu|hindi|english|tenglish|hinglish))?[.!?]*$"
    r"|^(?:what(?:'s|\s+is)\s+(?:this|the)\s+(?:problem|error)|what\s+does\s+this\s+mean|what\s+is\s+on\s+my\s+screen|what'?s\s+on\s+my\s+screen)[.!?]*$",
    re.IGNORECASE,
)

_SECRET_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bnvapi-[A-Za-z0-9_-]{12,}"),
    re.compile(r"\bAIza[A-Za-z0-9_-]{20,}"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{16,}"),
    re.compile(r"(?i)(password|passwd|api[_-]?key|secret|token)\s*[:=]\s*\S+"),
)


def parse_explain_request(user_text: str) -> dict[str, str] | None:
    """Detect clipboard or screen explain requests and target language."""
    cleaned = str(user_text or "").strip()
    match = _EXPLAIN_RE.fullmatch(cleaned)
    if not match:
        return None
    lower = cleaned.lower()
    source = "screen" if "screen" in lower else "clipboard"
    raw_lang = (match.group("lang") or "").strip().lower()
    lang_map = {
        "telugu": "te",
        "hindi": "hi",
        "english": "en",
        "tenglish": "te-en",
        "hinglish": "hi-en",
    }
    return {"source": source, "language": lang_map.get(raw_lang, "auto")}


def redact_sensitive_text(raw_text: str) -> str:
    """Redact API keys, passwords, and tokens before explaining clipboard or screen text."""
    text = str(raw_text or "")[:MAX_EXPLAIN_CHARS]
    for pattern in _SECRET_PATTERNS:
        text = pattern.sub("[REDACTED]", text)
    return text.strip()


def build_explain_prompt(content: str, source: str = "clipboard", language: str = "auto") -> str:
    """Build a crisp, beginner-friendly prompt to explain copied text or screen context."""
    safe_content = redact_sensitive_text(content)
    lang_hint = {
        "te": "Explain simply in Telugu.",
        "hi": "Explain simply in Hindi.",
        "en": "Explain simply in clear English.",
        "te-en": "Explain simply in natural Tenglish (Telugu + English).",
        "hi-en": "Explain simply in natural Hinglish (Hindi + English).",
    }.get(language, "Explain simply in plain English (or match the user's language).")
    origin = "active screen" if source == "screen" else "clipboard"
    return (
        f"Look at this {origin} content and tell the user directly in 2-5 simple sentences or short bullet points: "
        f"(1) what the problem/text means, and (2) exact safe steps to fix or clear it. {lang_hint}\n\n"
        f"{safe_content}"
    )


def build_offline_explain_summary(content: str, source: str = "clipboard") -> str:
    """Return a helpful offline summary when no Cloud/Ollama model is active."""
    safe = redact_sensitive_text(content)
    if not safe:
        return f"Nothing readable was found in your {source}."
    lines = [ln.strip() for ln in safe.splitlines() if ln.strip()]
    preview = " ".join(lines)[:280]
    word_count = len(safe.split())
    lower = safe.lower()
    hint = "This looks like an error message or traceback." if any(
        w in lower for w in ("error", "exception", "failed", "traceback", "not found")
    ) else "Switch Provider to Cloud AI in Settings for a deeper explanation."
    return f"Copied {source} preview ({word_count} words): {preview}\n\n{hint}"
