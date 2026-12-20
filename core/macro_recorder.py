"""Teach-by-demonstration macro recorder saving step sequences into Quick Routines."""

from __future__ import annotations

import re
import threading
from typing import Any

MAX_MACRO_STEPS = 25

_START_MACRO_RE = re.compile(
    r"^(?:(?:hey|ok(?:ay)?)\s+quadris[,:\s]*)?"
    r"(?:watch\s+me(?:\s+do)?|record\s+(?:a\s+)?(?:macro|routine|steps?)(?:\s+(?:called|named|for))?|start\s+recording(?:\s+(?:macro|routine))?)"
    r"\s+(?P<name>[A-Za-z0-9][A-Za-z0-9 _-]{1,40})[.!?]*$",
    re.IGNORECASE,
)

_STOP_MACRO_RE = re.compile(
    r"^(?:(?:hey|ok(?:ay)?)\s+quadris[,:\s]*)?"
    r"(?:stop\s+recording|done\s+recording|finish\s+(?:recording|macro)|save\s+recording|end\s+recording)[.!?]*$",
    re.IGNORECASE,
)

_CANCEL_MACRO_RE = re.compile(
    r"^(?:(?:hey|ok(?:ay)?)\s+quadris[,:\s]*)?"
    r"(?:cancel\s+recording|discard\s+recording|abort\s+recording)[.!?]*$",
    re.IGNORECASE,
)

_SENSITIVE_STEP_RE = re.compile(r"(?:password|passwd|api[_-]?key|secret|nvapi-|AIza|sk-)", re.IGNORECASE)


def parse_start_macro_command(user_text: str) -> str | None:
    """Extract macro name from 'watch me do <name>' or 'record macro <name>'."""
    match = _START_MACRO_RE.fullmatch(str(user_text or "").strip())
    if not match:
        return None
    name = " ".join(match.group("name").strip().split())
    return name or None


def is_stop_macro_command(user_text: str) -> bool:
    """Return True when the user finishes recording a macro."""
    return bool(_STOP_MACRO_RE.fullmatch(str(user_text or "").strip()))


def is_cancel_macro_command(user_text: str) -> bool:
    """Return True when the user cancels an active macro recording."""
    return bool(_CANCEL_MACRO_RE.fullmatch(str(user_text or "").strip()))


def sanitize_macro_step(step_text: str) -> str | None:
    """Keep clean non-sensitive command steps for safe replay."""
    clean = " ".join(str(step_text or "").strip().split())
    if not clean or len(clean) > 200:
        return None
    if _SENSITIVE_STEP_RE.search(clean):
        return None
    return clean


class MacroRecorder:
    """Thread-safe recorder capturing user command steps until stopped and saved."""

    def __init__(self, max_steps: int = MAX_MACRO_STEPS) -> None:
        self._max_steps = max(1, int(max_steps))
        self._lock = threading.Lock()
        self._active_name: str | None = None
        self._steps: list[str] = []

    @property
    def is_recording(self) -> bool:
        """Return True while actively recording steps."""
        with self._lock:
            return self._active_name is not None

    def status(self) -> dict[str, Any]:
        """Return active macro recording state without mutating it."""
        with self._lock:
            return {
                "recording": self._active_name is not None,
                "name": self._active_name or "",
                "step_count": len(self._steps),
                "steps": list(self._steps),
            }

    def start(self, name: str) -> dict[str, Any]:
        """Begin recording a named macro sequence."""
        clean_name = " ".join(str(name or "").strip().split())[:48]
        if not clean_name:
            return {"ok": False, "error": "Macro name cannot be empty."}
        with self._lock:
            self._active_name = clean_name
            self._steps = []
        return {"ok": True, "name": clean_name, "recording": True}

    def record_step(self, step_text: str) -> bool:
        """Append one sanitized command step while recording is active."""
        safe = sanitize_macro_step(step_text)
        if safe is None:
            return False
        with self._lock:
            if self._active_name is None or len(self._steps) >= self._max_steps:
                return False
            self._steps.append(safe)
            return True

    def stop(self) -> dict[str, Any]:
        """Finish recording and return the captured macro name and step list."""
        with self._lock:
            if self._active_name is None:
                return {"ok": False, "error": "Not currently recording a macro."}
            name = self._active_name
            steps = list(self._steps)
            self._active_name = None
            self._steps = []
        return {"ok": True, "name": name, "steps": steps}

    def cancel(self) -> bool:
        """Discard any in-progress recording."""
        with self._lock:
            was_active = self._active_name is not None
            self._active_name = None
            self._steps = []
        return was_active
