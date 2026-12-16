"""Offline spoken English replies using pyttsx3 (Windows SAPI5) on a background thread."""

from __future__ import annotations

from collections.abc import Callable
import sys
import threading
from typing import Any

DEFAULT_VOICE_SPEED = 185


class TextToSpeechError(RuntimeError):
    """Raised when offline text-to-speech cannot initialize or speak."""


def _default_engine_factory() -> Any:
    """Create a pyttsx3 engine using SAPI5 on Windows or system default elsewhere."""
    try:
        import pyttsx3
    except ImportError as exc:
        raise TextToSpeechError(
            "pyttsx3 is not installed. Run 'pip install pyttsx3' inside .venv."
        ) from exc

    driver = "sapi5" if sys.platform == "win32" else None
    try:
        return pyttsx3.init(driver) if driver else pyttsx3.init()
    except Exception as exc:
        raise TextToSpeechError(f"Could not initialize offline speech engine: {exc}") from exc


class SpeechSpeaker:
    """Thread-safe offline TTS speaker supporting speed, mute, and immediate Stop."""

    def __init__(
        self,
        speed: int = DEFAULT_VOICE_SPEED,
        muted: bool = False,
        engine_factory: Callable[[], Any] | None = None,
    ) -> None:
        """Configure voice speed, mute state, and optional engine factory."""
        self.speed = speed
        self.muted = muted
        self._engine_factory = engine_factory or _default_engine_factory
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._speaking = False
        self._active_engine: Any | None = None
        self._active_thread: threading.Thread | None = None

    @property
    def is_speaking(self) -> bool:
        """Return True while speech playback is in progress."""
        with self._lock:
            return self._speaking

    def set_speed(self, speed: int) -> None:
        """Update speaking rate in words per minute."""
        self.speed = max(80, min(400, int(speed)))

    def set_muted(self, muted: bool) -> None:
        """Mute or unmute spoken output; muting also stops active speech."""
        self.muted = bool(muted)
        if self.muted:
            self.stop()

    def _speak_blocking(
        self,
        text: str,
        speed: int,
        on_done: Callable[[], None] | None = None,
        on_error: Callable[[str], None] | None = None,
    ) -> None:
        """Run pyttsx3 inside the worker thread so SAPI5 COM stays thread-local."""
        engine: Any | None = None
        try:
            engine = self._engine_factory()
            with self._lock:
                if self._stop_event.is_set():
                    return
                self._active_engine = engine

            def _on_word(name: str, location: int, length: int) -> None:
                if self._stop_event.is_set() and engine is not None:
                    engine.stop()

            engine.setProperty("rate", max(80, min(400, int(speed))))
            if hasattr(engine, "connect"):
                engine.connect("started-word", _on_word)

            if not self._stop_event.is_set():
                engine.say(text)
                engine.runAndWait()
        except Exception as exc:
            if on_error is not None and not self._stop_event.is_set():
                on_error(f"Could not speak reply: {exc}")
        finally:
            with self._lock:
                self._active_engine = None
                self._speaking = False
            if on_done is not None:
                on_done()

    def speak_async(
        self,
        text: str,
        speed: int | None = None,
        muted: bool | None = None,
        on_done: Callable[[], None] | None = None,
        on_error: Callable[[str], None] | None = None,
    ) -> threading.Thread | None:
        """Speak text on a background daemon thread; returns None if muted or empty."""
        cleaned = text.strip() if isinstance(text, str) else ""
        is_muted = self.muted if muted is None else bool(muted)
        if not cleaned or is_muted:
            if on_done is not None:
                on_done()
            return None

        self.stop()
        active_speed = self.speed if speed is None else speed

        with self._lock:
            self._stop_event.clear()
            self._speaking = True
            thread = threading.Thread(
                target=self._speak_blocking,
                args=(cleaned, active_speed, on_done, on_error),
                daemon=True,
            )
            self._active_thread = thread

        thread.start()
        return thread

    def stop(self) -> None:
        """Interrupt active speech playback immediately."""
        with self._lock:
            self._stop_event.set()
            engine = self._active_engine
            thread = self._active_thread

        if engine is not None:
            try:
                engine.stop()
            except Exception:
                pass

        if thread is not None and thread.is_alive() and thread is not threading.current_thread():
            thread.join(timeout=1.0)


_DEFAULT_SPEAKER = SpeechSpeaker()


def speak_text(text: str) -> None:
    """Speak the assistant's reply text aloud in the background."""
    _DEFAULT_SPEAKER.speak_async(text)


def stop_speaking() -> None:
    """Interrupt any ongoing spoken reply."""
    _DEFAULT_SPEAKER.stop()


def is_speaking() -> bool:
    """Return True if audio speech output is currently playing."""
    return _DEFAULT_SPEAKER.is_speaking
