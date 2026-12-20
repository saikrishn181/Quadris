"""Lightweight RMS-gated hands-free wake-word listener for 'Quadris' / 'Qadris'."""

from __future__ import annotations

from collections.abc import Callable
import re
import threading
from typing import Any

from voice.recorder import SAMPLE_RATE_HZ, SILENCE_RMS_THRESHOLD, _load_sounddevice, compute_rms
from voice.speech_to_text import SpeechToTextEngine

WAKE_WORD_RE = re.compile(
    r"\b(?:quadris|qadris|quadriss|quadress|kwadris|claudris|quad\s+ris|codris|kadris)\b",
    re.IGNORECASE,
)

WAKE_CHUNK_SECONDS = 2.2


def contains_wake_word(text: str) -> bool:
    """Return True when a transcript contains 'Quadris' or common speech-to-text variants."""
    return bool(WAKE_WORD_RE.search(str(text or "")))


def strip_wake_prefix(text: str) -> str:
    """Return any command spoken immediately after the wake word, or empty string."""
    cleaned = str(text or "").strip()
    match = WAKE_WORD_RE.search(cleaned)
    if not match:
        return ""
    remainder = cleaned[match.end() :].lstrip(" ,.:;!?-")
    return remainder.strip()


class WindowsWakeWordListener:
    """Background daemon listening in short RAM-only audio chunks with silence skipping."""

    def __init__(
        self,
        stt_engine: SpeechToTextEngine,
        on_wake: Callable[[str], None],
        on_error: Callable[[str], None] | None = None,
        *,
        sample_rate: int = SAMPLE_RATE_HZ,
        chunk_seconds: float = WAKE_CHUNK_SECONDS,
        silence_rms_threshold: float = SILENCE_RMS_THRESHOLD,
        sd_module: Any | None = None,
    ) -> None:
        self._stt_engine = stt_engine
        self._on_wake = on_wake
        self._on_error = on_error
        self._sample_rate = int(sample_rate)
        self._chunk_seconds = float(chunk_seconds)
        self._silence_rms_threshold = float(silence_rms_threshold)
        self._sd_module = sd_module
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()

    @property
    def is_running(self) -> bool:
        """Return True while the wake-word loop is active."""
        with self._lock:
            return self._thread is not None and self._thread.is_alive() and not self._stop_event.is_set()

    def process_audio_chunk(self, samples: Any) -> bool:
        """Skip quiet audio, otherwise transcribe and fire on_wake when 'Quadris' is heard."""
        rms = compute_rms(samples)
        if rms < self._silence_rms_threshold:
            return False
        result = self._stt_engine.transcribe(samples, sample_rate=self._sample_rate)
        if not result.ok or not contains_wake_word(result.text):
            return False
        command_after_wake = strip_wake_prefix(result.text)
        self._on_wake(command_after_wake)
        return True

    def start(self) -> tuple[bool, str]:
        """Start the background wake-word loop."""
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return True, "Wake word already listening."
            self._stop_event.clear()
            self._thread = threading.Thread(target=self._loop, daemon=True)
            self._thread.start()
        return True, "Wake word listening for 'Quadris'."

    def stop(self) -> None:
        """Stop the background wake-word loop cleanly."""
        self._stop_event.set()
        with self._lock:
            thread = self._thread
            self._thread = None
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=0.3)

    def _loop(self) -> None:
        try:
            sd = self._sd_module or _load_sounddevice()
        except Exception as exc:
            if self._on_error is not None:
                self._on_error(str(exc))
            return

        frames = max(1, int(self._sample_rate * self._chunk_seconds))
        while not self._stop_event.is_set():
            try:
                audio = sd.rec(frames, samplerate=self._sample_rate, channels=1, dtype="float32")
                sd.wait()
                if self._stop_event.is_set():
                    break
                flat = audio.reshape(-1)
                self.process_audio_chunk(flat)
            except Exception as exc:
                if not self._stop_event.is_set() and self._on_error is not None:
                    self._on_error(f"Wake word paused: {exc}")
                break
