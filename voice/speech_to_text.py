"""Multilingual speech-to-text recognition using faster-whisper (English, Telugu, Hindi, and mixes)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
import threading
from typing import Any

import numpy as np

from voice.recorder import SAMPLE_RATE_HZ, analyze_audio_quality

DEFAULT_MODEL_SIZE = "base"
DEFAULT_DEVICE = "cpu"
DEFAULT_COMPUTE_TYPE = "int8"
DEFAULT_LANGUAGE_MODE = "auto"
MULTILINGUAL_INITIAL_PROMPT = (
    "Quadris, Qadris, Chrome, YouTube, Spotify, Gmail, WhatsApp, Notes, "
    "open cheyyi, kholo, search karo, play cheyyi, rayi, likho, తెలుగు, हिन्दी."
)


class SpeechToTextError(RuntimeError):
    """Raised when the STT model cannot load or transcribe audio."""


@dataclass(frozen=True)
class TranscriptionResult:
    """Outcome of transcribing in-memory push-to-talk audio."""

    ok: bool
    text: str
    reason: str = ""
    detected_language: str = ""


def _load_whisper_model_class() -> Any:
    """Import WhisperModel lazily from faster_whisper with a clear install message."""
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise SpeechToTextError(
            "faster-whisper is not installed. Run 'pip install faster-whisper' inside .venv."
        ) from exc
    return WhisperModel


def _coerce_float32_audio(audio: np.ndarray | bytes) -> np.ndarray:
    """Convert raw float32 bytes or numpy array into a 1D float32 numpy array."""
    if isinstance(audio, (bytes, bytearray)):
        if len(audio) % 4 != 0:
            raise SpeechToTextError("Audio byte length must be a multiple of 4 (float32).")
        return np.frombuffer(audio, dtype=np.float32).copy()
    if isinstance(audio, np.ndarray):
        flat = audio.reshape(-1) if audio.ndim > 1 else audio
        return flat.astype(np.float32, copy=False)
    raise SpeechToTextError("Audio input must be a numpy float32 array or float32 bytes.")


def _filter_noise_segments(segments: Any) -> str:
    """Join transcribed speech segments while filtering likely noise hallucinations."""
    kept_parts: list[str] = []
    for segment in segments:
        text = str(getattr(segment, "text", "")).strip()
        if not text:
            continue
        no_speech_prob = float(getattr(segment, "no_speech_prob", 0.0))
        avg_logprob = float(getattr(segment, "avg_logprob", 0.0))
        if no_speech_prob > 0.75 and avg_logprob < -1.0:
            continue
        kept_parts.append(text)
    return " ".join(kept_parts).strip()


def _resolve_whisper_language(language_mode: str) -> str | None:
    """Map UI language selection ('auto', 'en-IN', 'te-IN', 'hi-IN') to faster-whisper language."""
    clean = (language_mode or DEFAULT_LANGUAGE_MODE).strip().lower()
    if clean in {"", "auto", "mix", "all"}:
        return None
    if "-" in clean:
        return clean.split("-", 1)[0]
    return clean


class SpeechToTextEngine:
    """Local multilingual speech-to-text engine backed by faster-whisper."""

    def __init__(
        self,
        model_size: str = DEFAULT_MODEL_SIZE,
        device: str = DEFAULT_DEVICE,
        compute_type: str = DEFAULT_COMPUTE_TYPE,
        language_mode: str = DEFAULT_LANGUAGE_MODE,
        model_factory: Callable[..., Any] | None = None,
    ) -> None:
        """Configure model options; model weights load lazily on first use."""
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self.language_mode = language_mode
        self._model_factory = model_factory
        self._lock = threading.Lock()
        self._model: Any | None = None

    def set_language_mode(self, language_mode: str) -> None:
        """Update active speech recognition language mode ('auto', 'en-IN', 'te-IN', 'hi-IN')."""
        self.language_mode = (language_mode or DEFAULT_LANGUAGE_MODE).strip() or DEFAULT_LANGUAGE_MODE

    def set_model_size(self, model_size: str) -> None:
        """Switch Whisper model size lazily, clearing the cached model only when it changes."""
        cleaned = (model_size or DEFAULT_MODEL_SIZE).strip().lower() or DEFAULT_MODEL_SIZE
        with self._lock:
            if cleaned != self.model_size:
                self.model_size = cleaned
                self._model = None

    def load_model(self) -> Any:
        """Load and cache the faster-whisper WhisperModel instance."""
        with self._lock:
            if self._model is not None:
                return self._model
            factory = self._model_factory or _load_whisper_model_class()
            try:
                self._model = factory(
                    self.model_size,
                    device=self.device,
                    compute_type=self.compute_type,
                )
            except Exception as exc:
                raise SpeechToTextError(f"Could not load faster-whisper model: {exc}") from exc
            return self._model

    def transcribe(
        self,
        audio: np.ndarray | bytes,
        sample_rate: int = SAMPLE_RATE_HZ,
        language_mode: str | None = None,
    ) -> TranscriptionResult:
        """Transcribe in-memory multilingual speech audio without saving any file."""
        samples = _coerce_float32_audio(audio)
        quality = analyze_audio_quality(samples, sample_rate=sample_rate)
        if not quality.usable:
            return TranscriptionResult(ok=False, text="", reason=quality.reason)

        whisper_lang = _resolve_whisper_language(language_mode or self.language_mode)
        model = self.load_model()
        try:
            segments, info = model.transcribe(
                samples,
                language=whisper_lang,
                initial_prompt=MULTILINGUAL_INITIAL_PROMPT,
                vad_filter=True,
                vad_parameters={"min_silence_duration_ms": 400},
                beam_size=5,
            )
            transcript = _filter_noise_segments(segments)
        except Exception as exc:
            raise SpeechToTextError(f"Speech transcription failed: {exc}") from exc

        detected = ""
        if isinstance(info, dict):
            detected = str(info.get("language", ""))
        else:
            detected = str(getattr(info, "language", ""))

        if not transcript:
            return TranscriptionResult(
                ok=False,
                text="",
                reason="No clear speech was recognized (background noise or silence).",
                detected_language=detected,
            )
        return TranscriptionResult(
            ok=True,
            text=transcript,
            reason="Transcribed successfully.",
            detected_language=detected,
        )

    def transcribe_async(
        self,
        audio: np.ndarray | bytes,
        on_result: Callable[[TranscriptionResult], None],
        on_error: Callable[[str], None] | None = None,
        cancel_event: threading.Event | None = None,
    ) -> threading.Thread:
        """Run transcription on a background daemon thread so the UI never freezes."""

        def _worker() -> None:
            try:
                result = self.transcribe(audio)
            except Exception as exc:
                if cancel_event is None or not cancel_event.is_set():
                    if on_error is not None:
                        on_error(str(exc))
                return
            if cancel_event is None or not cancel_event.is_set():
                on_result(result)

        thread = threading.Thread(target=_worker, daemon=True)
        thread.start()
        return thread


_DEFAULT_STT_ENGINE = SpeechToTextEngine()


def load_stt_model() -> None:
    """Initialize the default local English speech-to-text model."""
    _DEFAULT_STT_ENGINE.load_model()


def transcribe_audio(audio_bytes: bytes) -> str:
    """Convert recorded English float32 audio bytes into text (empty string on silence/noise)."""
    result = _DEFAULT_STT_ENGINE.transcribe(audio_bytes)
    return result.text
