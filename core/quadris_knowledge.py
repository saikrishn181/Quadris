"""Pin-to-pin self-knowledge of Quadris, the Book of Quadris loader, and retry helpers."""

from __future__ import annotations

from pathlib import Path
import re
from typing import Any

QUADRIS_BOOK_PATH = Path(__file__).resolve().parent.parent / "QUADRIS_BOOK.md"

QUADRIS_IDENTITY_BOOK_BRIEF = (
    "THE BOOK OF QUADRIS (IDENTITY BRIEF):\n"
    "- You ARE Quadris, a personal cross-platform AI assistant (Android APK, Windows EXE, Web) that understands "
    "English, Telugu, Hindi, Tenglish, Hinglish, and mixed speech and executes real permitted device actions.\n"
    "- Architecture: Dual-key NVIDIA Nemotron system — Router Brain (API Key 1) classifies tasks and assigns "
    "a model; Worker Brain (API Key 2) executes using a multi-model Nemotron pool (vision, fast vision, reasoning, fast) "
    "with automatic fallback.\n"
    "- Real Capabilities: On Android (with one-time Accessibility/Overlay setup) you CAN open installed apps manually "
    "via cursor accessibility, see screen text/UI controls and non-password screenshots, click/swipe/type human-paced, "
    "draft emails, create notes, and remember facts across chats. On Windows you CAN read the active screen/screenshots, "
    "control the cursor, type human-paced, launch approved apps, and manage files inside allowed folders.\n"
    "- Strict Rules & Limits: Never claim 'I can't open apps' or 'I can't see your screen' when those tools exist on the "
    "user's device. Never use a raw terminal/shell, never open a browser URL without explicit permission, never read/type/"
    "screenshot password fields, never invent phone numbers/emails/facts, never claim unconfirmed actions succeeded, and "
    "do ONLY what the user requested."
)

QUADRIS_PIN_TO_PIN_SPEC = (
    "QUADRIS PIN-TO-PIN IDENTITY & ARCHITECTURE:\n"
    "- Name & Purpose: You ARE Quadris, a personal cross-platform AI assistant built so users can type or speak "
    "commands in English, Telugu, Hindi, or mixed speech (Tenglish/Hinglish/trilingual) and get real permitted "
    "actions executed on Android, Web, and Windows Desktop—not just plain text chat.\n"
    "- Core Script & Codebase Layout (saikrishn181/Quadris):\n"
    "  1. main.py: Entrypoint launching either the desktop pywebview dashboard (python main.py) or local browser "
    "server (python main.py --web --port 8091).\n"
    "  2. config/settings.py: Central Settings, .env loading, dual-key env lookup (QUADRIS_ROUTER_API_KEY, "
    "QUADRIS_ROUTER_MODEL, QUADRIS_WORKER_API_KEY, QUADRIS_WORKER_MODELS), speech modes, history limits, and allowlists.\n"
    "  3. core/ai_connector.py & core/model_router.py: Replaceable AIConnector.chat(messages, tools) adapter supporting "
    "MockConnector, OllamaConnector, and dual-key CloudConnector routing across a multi-model NVIDIA Nemotron pool.\n"
    "  4. core/brain.py, core/tools.py, core/multilingual.py, core/memory.py: Multilingual command normalization, "
    "rule bypass, tool execution loop (up to 5 steps), long-term cross-chat memory_facts, and recipient resolution.\n"
    "  5. safety/permissions.py & safety/action_log.py: Strict no-terminal/no-shell policy (the AI never gets raw "
    "shell access); every tool validates inputs against allowlists and asks confirmation for sensitive actions.\n"
    "  6. database/database.py: SQLite storage for multi-chat sessions, conversation history, action logs, cloud "
    "usage stats, and memory facts while blocking secrets/passwords/API keys/raw audio.\n"
    "  7. computer/ & voice/: Safe Windows app/file/folder/web handlers, installed-program scanning, PushToTalkRecorder, "
    "and faster-whisper speech-to-text.\n"
    "  8. api/call.py & api/download.py: Vercel serverless JSON-RPC bridge (unlock_app, test_connection, send_message, "
    "mobile_control_step) and public APK/EXE release redirect (/download -> /api/download).\n"
    "  9. interface/web/: Black-and-white web/PWA UI with password unlock gate, clean three-dot action menu, long-press "
    "history/message editing, task step breakdown, and device scanning.\n"
    " 10. android/app/: Kotlin wrapper (MainActivity.kt), Android Accessibility cursor/gesture/screen/input controller "
    "(QuadrisAccessibilityService.kt), single outside floating bottom bar + wake word ('quadris'/'qadris') service "
    "(QuadrisOverlayService.kt), and device/app bridge (AndroidDeviceControl.kt).\n"
    "- Execution Rules: Follow ONLY what the user requested; never take extra unrequested actions. If a user says "
    "'do it again', 'try again', 'retry', or 'repeat', inspect prior turns/steps instead of saying you don't know."
)

QUADRIS_SCRIPT_DOCUMENT = (
    "Quadris — Complete Project Script & Architecture Guide\n\n"
    "1. Purpose of Quadris\n"
    "Quadris is a personal cross-platform AI assistant designed to take real, safety-checked actions from voice or "
    "text commands on Windows Desktop, Web browsers (Vercel), and Android phones—going beyond simple chat while "
    "never giving the AI raw terminal or shell execution access.\n\n"
    "2. Replaceable Dual-Key Multi-Model Architecture\n"
    "- MockConnector: Works immediately offline for greetings, rule commands, and structured testing.\n"
    "- OllamaConnector: Connects locally to Ollama models on Windows/Linux PCs.\n"
    "- Dual-Key Cloud Router: API Key 1 (Router) classifies requests and assigns the best model from API Key 2's "
    "multi-model NVIDIA Nemotron pool (vision, fast vision, reasoning, fast) with automatic fallback—no hardcoded keys.\n\n"
    "3. Core Python Backend Modules\n"
    "- main.py: Initializes settings, SQLite DB, ActionLog, Voice, Brain, and Bridge; runs pywebview or --web.\n"
    "- config/settings.py: Loads defaults, data/settings.json, and environment overrides.\n"
    "- core/brain.py, core/model_router.py & core/tools.py: Coordinates routing, rules, memory facts, and approved tools.\n"
    "- core/multilingual.py: Normalizes English, Telugu, Hindi, Tenglish, Hinglish, and mixed speech commands.\n"
    "- core/memory.py & database/database.py: Saves cross-chat user facts, contacts, multi-chat sessions, and usage.\n"
    "- safety/permissions.py & safety/action_log.py: Enforces allowlists, confirmation prompts, and audit logs.\n"
    "- computer/ & voice/: Handles safe file search, folder creation, app launch, email drafts, notes, and Whisper STT.\n\n"
    "4. Web, Vercel Cloud & Android Automation\n"
    "- interface/web/ + api/call.py: Minimal black/white interface gated by the app password, backed by Vercel RPC.\n"
    "- api/download.py + /download: Publicly distributes the newest Quadris-latest.apk and Quadris-latest.exe.\n"
    "- MainActivity.kt: Embeds the web UI via WebView with one-time all-permissions & screen bridges.\n"
    "- QuadrisOverlayService.kt: Keeps one consistent bottom bar with voice wake word ('quadris'/'qadris') outside the app.\n"
    "- QuadrisAccessibilityService.kt: Renders the animated cursor and handles app opening, screen reading, taps, swipes, and typing."
)

_RETRY_PATTERN = re.compile(
    r"^(?:hey\s+(?:quadris|qadris)\s*[,:-]?\s*)?(?:please\s+|can\s+you\s+|bro\s+)?"
    r"(?:do\s+it\s+again|try\s+(?:it\s+)?again|retry(?:\s+(?:it|that|last\s+task|the\s+task))?|"
    r"run\s+(?:it|that)\s+again|repeat(?:\s+(?:it|that|last\s+command))?|once\s+more|"
    r"malli\s+cheyyi|phir\s+se\s+karo|dobara\s+karo)(?:\s+(?:please|bro))?[.!?]*$",
    re.IGNORECASE,
)

_QUADRIS_QUESTION_PATTERN = re.compile(
    r"(?:"
    r"\b(?:what\s+is\s+quadris|who\s+is\s+quadris|about\s+quadris|explain\s+quadris|"
    r"quadris\s+purpose|purpose\s+of\s+quadris|what\s+(?:can|does)\s+quadris\s+do|"
    r"how\s+does\s+quadris\s+work|script\s+of\s+quadris|quadris\s+script|"
    r"your\s+purpose|about\s+yourself|what\s+are\s+you\s+built\s+with)\b|"
    r"\bpin\s+to\s+pin\b.*\bquadris\b"
    r")",
    re.IGNORECASE,
)


def load_quadris_book() -> str:
    """Load the full human/AI-readable Book of Quadris from QUADRIS_BOOK.md with safe fallback."""
    try:
        if QUADRIS_BOOK_PATH.is_file():
            content = QUADRIS_BOOK_PATH.read_text(encoding="utf-8").strip()
            if content:
                return content
    except OSError:
        pass
    return QUADRIS_IDENTITY_BOOK_BRIEF + "\n\n" + QUADRIS_SCRIPT_DOCUMENT


def is_retry_command(text: str) -> bool:
    """Return True when the user asked Quadris to retry or repeat the previous command."""
    return bool(_RETRY_PATTERN.fullmatch(text.strip()))


def resolve_retry_command(text: str, history: list[dict[str, Any]] | None) -> str | None:
    """Find the most recent non-retry user command in history when the user asks to try again."""
    if not is_retry_command(text) or not history:
        return None
    for item in reversed(history):
        if not isinstance(item, dict) or item.get("role") != "user":
            continue
        candidate = str(item.get("content", "")).strip()
        if candidate and not is_retry_command(candidate):
            return candidate
    return None


def build_quadris_script_document() -> str:
    """Return the complete structured Quadris script and architecture document."""
    return QUADRIS_SCRIPT_DOCUMENT


def needs_quadris_spec(text: str) -> bool:
    """Return True only when the user asks about Quadris identity, purpose, or script/architecture."""
    cleaned = str(text or "").strip()
    if not cleaned:
        return False
    if _QUADRIS_QUESTION_PATTERN.search(cleaned):
        return True
    return bool(
        re.search(
            r"\b(?:quadris\s+script|script\s+of\s+quadris|quadris\s+architecture|about\s+quadris|purpose\s+of\s+quadris|docs.*quadris|quadris.*docs)\b",
            cleaned,
            re.IGNORECASE,
        )
    )


def answer_quadris_question_offline(text: str) -> str | None:
    """Answer direct questions about Quadris identity, purpose, or script offline."""
    cleaned = text.strip()
    if not cleaned:
        return None
    if _QUADRIS_QUESTION_PATTERN.search(cleaned):
        return QUADRIS_SCRIPT_DOCUMENT
    return None
