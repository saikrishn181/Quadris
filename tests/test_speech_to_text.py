"""Unit tests for voice/speech_to_text.py."""

from __future__ import annotations

from dataclasses import dataclass
import threading
import unittest

import numpy as np

from voice.recorder import SAMPLE_RATE_HZ
from voice.speech_to_text import SpeechToTextEngine, TranscriptionResult


@dataclass
class _FakeSegment:
    """Mimics a faster-whisper segment."""

    text: str
    no_speech_prob: float = 0.05
    avg_logprob: float = -0.2


class _FakeWhisperModel:
    """Mimics faster_whisper.WhisperModel for offline unit tests."""

    def __init__(self, segments: list[_FakeSegment]) -> None:
        self.segments = segments
        self.calls: list[dict[str, object]] = []

    def transcribe(self, audio: object, **kwargs: object) -> tuple[list[_FakeSegment], dict[str, str]]:
        self.calls.append({"audio": audio, **kwargs})
        return self.segments, {"language": "en"}


class TestSpeechToText(unittest.TestCase):
    """Tests for faster-whisper English transcription, silence/noise handling, and threading."""

    def _audible_wave(self) -> np.ndarray:
        return 0.2 * np.sin(
            2 * np.pi * 350.0 * np.arange(SAMPLE_RATE_HZ, dtype=np.float32) / SAMPLE_RATE_HZ
        )

    def test_transcribe_english_with_vad_and_no_disk_files(self) -> None:
        """Verify multilingual auto-detect passes language=None, trilingual prompt, and explicit locales."""
        fake_model = _FakeWhisperModel([_FakeSegment("Chrome open cheyyi")])
        engine = SpeechToTextEngine(model_factory=lambda *args, **kwargs: fake_model)

        result = engine.transcribe(self._audible_wave().tobytes())
        self.assertTrue(result.ok)
        self.assertEqual(result.text, "Chrome open cheyyi")
        self.assertIsNone(fake_model.calls[0]["language"])
        self.assertIn("open cheyyi", str(fake_model.calls[0]["initial_prompt"]))
        self.assertTrue(fake_model.calls[0]["vad_filter"])

        engine.set_language_mode("te-IN")
        te_res = engine.transcribe(self._audible_wave())
        self.assertTrue(te_res.ok)
        self.assertEqual(fake_model.calls[1]["language"], "te")

    def test_silence_skips_model_and_noise_segments_are_filtered(self) -> None:
        """Verify silence never invokes Whisper and high no-speech-prob noise is dropped."""
        fake_model = _FakeWhisperModel(
            [_FakeSegment("Thank you.", no_speech_prob=0.92, avg_logprob=-1.5)]
        )
        engine = SpeechToTextEngine(model_factory=lambda *args, **kwargs: fake_model)

        silence_res = engine.transcribe(np.zeros(SAMPLE_RATE_HZ, dtype=np.float32))
        self.assertFalse(silence_res.ok)
        self.assertEqual(fake_model.calls, [])

        noise_res = engine.transcribe(self._audible_wave())
        self.assertFalse(noise_res.ok)
        self.assertEqual(noise_res.text, "")
        self.assertIn("noise", noise_res.reason.lower())

    def test_transcribe_async_runs_in_background_thread(self) -> None:
        """Verify transcribe_async delivers TranscriptionResult via background thread."""
        fake_model = _FakeWhisperModel([_FakeSegment("search python docs")])
        engine = SpeechToTextEngine(model_factory=lambda *args, **kwargs: fake_model)
        done = threading.Event()
        results: list[TranscriptionResult] = []

        def on_result(res: TranscriptionResult) -> None:
            results.append(res)
            done.set()

        thread = engine.transcribe_async(self._audible_wave(), on_result=on_result)
        self.assertTrue(done.wait(timeout=2.0))
        thread.join(timeout=1.0)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].text, "search python docs")
