"""Push-to-talk in-memory microphone capture for English voice commands."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
import threading
from typing import Any

import numpy as np

SAMPLE_RATE_HZ = 16000
CHANNELS = 1
MIN_DURATION_SECONDS = 0.25
MAX_DURATION_SECONDS = 60.0
SILENCE_RMS_THRESHOLD = 0.008
SILENCE_AUTO_STOP_SECONDS = 2.0


class RecorderError(RuntimeError):
    """Raised when microphone recording cannot start or read audio."""


@dataclass(frozen=True)
class AudioQualityResult:
    """Diagnostic summary of captured in-memory audio before transcription."""

    usable: bool
    reason: str
    duration_seconds: float
    rms: float


def _load_sounddevice() -> Any:
    """Import sounddevice lazily and surface a clear install error if missing."""
    try:
        import sounddevice as sd
    except ImportError as exc:
        raise RecorderError(
            "sounddevice is not installed. Run 'pip install sounddevice' inside .venv."
        ) from exc
    return sd


def compute_rms(samples: np.ndarray) -> float:
    """Compute root-mean-square energy of a 1D float32 audio array."""
    if samples.size == 0:
        return 0.0
    float_samples = samples.astype(np.float32, copy=False)
    return float(np.sqrt(np.mean(np.square(float_samples))))


def analyze_audio_quality(
    samples: np.ndarray,
    sample_rate: int = SAMPLE_RATE_HZ,
    min_duration_seconds: float = MIN_DURATION_SECONDS,
    silence_rms_threshold: float = SILENCE_RMS_THRESHOLD,
) -> AudioQualityResult:
    """Check whether recorded audio is long enough and above the silence floor."""
    if samples.size == 0:
        return AudioQualityResult(
            usable=False,
            reason="No audio was captured.",
            duration_seconds=0.0,
            rms=0.0,
        )

    duration = float(samples.shape[0]) / float(sample_rate)
    rms = compute_rms(samples)

    if duration < min_duration_seconds:
        return AudioQualityResult(
            usable=False,
            reason="Recording was too short. Hold the Microphone button a little longer.",
            duration_seconds=duration,
            rms=rms,
        )

    if rms < silence_rms_threshold:
        return AudioQualityResult(
            usable=False,
            reason="Only silence was detected. Please speak closer to the microphone.",
            duration_seconds=duration,
            rms=rms,
        )

    return AudioQualityResult(
        usable=True,
        reason="Audio is ready for transcription.",
        duration_seconds=duration,
        rms=rms,
    )


def list_input_devices(sd_module: Any | None = None) -> list[str]:
    """Return available audio input device names."""
    sd = sd_module or _load_sounddevice()
    try:
        devices = sd.query_devices()
    except Exception as exc:
        raise RecorderError(f"Could not inspect audio devices: {exc}") from exc

    names: list[str] = []
    for device in devices:
        if int(device.get("max_input_channels", 0)) > 0:
            names.append(str(device.get("name", "Unknown Microphone")))
    return names


class PushToTalkRecorder:
    """Thread-safe push-to-talk audio recorder storing samples strictly in RAM."""

    def __init__(
        self,
        sample_rate: int = SAMPLE_RATE_HZ,
        channels: int = CHANNELS,
        max_duration_seconds: float = MAX_DURATION_SECONDS,
        silence_auto_stop_seconds: float | None = SILENCE_AUTO_STOP_SECONDS,
        sd_module: Any | None = None,
    ) -> None:
        """Initialize the in-memory push-to-talk recorder."""
        self.sample_rate = sample_rate
        self.channels = channels
        self.max_duration_seconds = max_duration_seconds
        self.silence_auto_stop_seconds = silence_auto_stop_seconds
        self._sd_module = sd_module
        self._lock = threading.Lock()
        self._chunks: list[np.ndarray] = []
        self._stream: Any | None = None
        self._recording = False
        self._captured_frames = 0
        self._heard_speech = False
        self._trailing_silence_frames = 0
        self._auto_stop_triggered = False
        self._on_auto_stop: Callable[[], None] | None = None

    def set_on_auto_stop(self, callback: Callable[[], None] | None) -> None:
        """Set or clear the callback invoked when speech is followed by silence timeout."""
        with self._lock:
            self._on_auto_stop = callback

    @property
    def is_recording(self) -> bool:
        """Return True while microphone recording is active."""
        with self._lock:
            return self._recording

    def _get_sd(self) -> Any:
        """Return injected or imported sounddevice module."""
        return self._sd_module or _load_sounddevice()

    def _audio_callback(
        self,
        indata: np.ndarray,
        frames: int,
        time_info: Any,
        status: Any,
    ) -> None:
        """Append incoming microphone frames into memory until stopped or 2s silence elapses."""
        trigger_callback: Callable[[], None] | None = None
        with self._lock:
            if not self._recording:
                return
            max_frames = int(self.sample_rate * self.max_duration_seconds)
            if self._captured_frames >= max_frames:
                return
            mono = indata[:, 0] if indata.ndim > 1 else indata
            chunk = np.array(mono, dtype=np.float32, copy=True)
            self._chunks.append(chunk)
            self._captured_frames += int(chunk.shape[0])

            if (
                self.silence_auto_stop_seconds is not None
                and self._on_auto_stop is not None
                and not self._auto_stop_triggered
            ):
                if compute_rms(chunk) >= SILENCE_RMS_THRESHOLD:
                    self._heard_speech = True
                    self._trailing_silence_frames = 0
                elif self._heard_speech:
                    self._trailing_silence_frames += int(chunk.shape[0])
                    needed_frames = int(self.sample_rate * self.silence_auto_stop_seconds)
                    if self._trailing_silence_frames >= needed_frames:
                        self._auto_stop_triggered = True
                        trigger_callback = self._on_auto_stop

        if trigger_callback is not None:
            threading.Thread(target=trigger_callback, daemon=True).start()

    def start(self) -> None:
        """Start capturing microphone audio in memory (never saves files to disk)."""
        sd = self._get_sd()
        available = list_input_devices(sd_module=sd)
        if not available:
            raise RecorderError(
                "No microphone was found. Check your Windows microphone connection and privacy settings."
            )

        with self._lock:
            if self._recording:
                return
            self._chunks = []
            self._captured_frames = 0
            self._heard_speech = False
            self._trailing_silence_frames = 0
            self._auto_stop_triggered = False
            try:
                stream = sd.InputStream(
                    samplerate=self.sample_rate,
                    channels=self.channels,
                    dtype="float32",
                    callback=self._audio_callback,
                )
            except Exception as exc:
                self._stream = None
                self._recording = False
                raise RecorderError(f"Could not open microphone stream: {exc}") from exc

            self._stream = stream
            self._recording = True

        # Start stream outside _lock so synchronous or immediate audio callbacks never deadlock.
        try:
            stream.start()
        except Exception as exc:
            with self._lock:
                self._stream = None
                self._recording = False
                self._chunks = []
                self._captured_frames = 0
            try:
                stream.close()
            except Exception:
                pass
            raise RecorderError(f"Could not start microphone stream: {exc}") from exc

    def stop_array(self) -> np.ndarray:
        """Stop recording and return a 1D float32 numpy array (cleared from recorder memory)."""
        with self._lock:
            stream = self._stream
            self._recording = False
            self._stream = None

        if stream is not None:
            try:
                stream.stop()
            finally:
                stream.close()

        with self._lock:
            chunks = self._chunks
            self._chunks = []
            self._captured_frames = 0

        if not chunks:
            return np.zeros(0, dtype=np.float32)
        return np.concatenate(chunks).astype(np.float32, copy=False)

    def stop(self) -> bytes:
        """Stop recording and return raw float32 PCM bytes (no audio file written)."""
        return self.stop_array().tobytes()

    def cancel(self) -> None:
        """Stop recording immediately and discard all buffered audio in RAM."""
        _ = self.stop_array()


_DEFAULT_RECORDER = PushToTalkRecorder()


def start_recording() -> None:
    """Begin capturing audio from the default input microphone into memory."""
    _DEFAULT_RECORDER.start()


def stop_recording() -> bytes:
    """Stop capturing audio and return raw float32 audio bytes."""
    return _DEFAULT_RECORDER.stop()
