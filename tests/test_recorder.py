"""Unit tests for voice/recorder.py."""

from __future__ import annotations

import unittest

import numpy as np

from voice.recorder import (
    PushToTalkRecorder,
    RecorderError,
    SAMPLE_RATE_HZ,
    SILENCE_AUTO_STOP_SECONDS,
    analyze_audio_quality,
    list_input_devices,
)


class _FakeInputStream:
    """Minimal fake sounddevice.InputStream driving the callback in RAM."""

    def __init__(self, samplerate: int, channels: int, dtype: str, callback: object) -> None:
        self.samplerate = samplerate
        self.channels = channels
        self.dtype = dtype
        self.callback = callback
        self.started = False
        self.stopped = False
        self.closed = False

    def start(self) -> None:
        self.started = True
        tone = 0.2 * np.sin(
            2 * np.pi * 440.0 * np.arange(SAMPLE_RATE_HZ // 2, dtype=np.float32) / SAMPLE_RATE_HZ
        )
        self.callback(tone.reshape(-1, 1), len(tone), None, None)

    def stop(self) -> None:
        self.stopped = True

    def close(self) -> None:
        self.closed = True


class _FakeSoundDevice:
    """Fake sounddevice module for hardware-independent recorder tests."""

    def __init__(self, devices: list[dict[str, object]]) -> None:
        self._devices = devices
        self.last_stream: _FakeInputStream | None = None

    def query_devices(self) -> list[dict[str, object]]:
        return self._devices

    def InputStream(self, samplerate: int, channels: int, dtype: str, callback: object) -> _FakeInputStream:
        self.last_stream = _FakeInputStream(samplerate, channels, dtype, callback)
        return self.last_stream


class TestRecorder(unittest.TestCase):
    """Tests for push-to-talk RAM recording, missing mic handling, and silence checks."""

    def test_start_and_stop_recording_in_memory(self) -> None:
        """Verify recording captures float32 audio in memory and clears buffers on stop."""
        sd = _FakeSoundDevice([{"name": "USB Mic", "max_input_channels": 1}])
        recorder = PushToTalkRecorder(sd_module=sd)

        self.assertFalse(recorder.is_recording)
        recorder.start()
        self.assertTrue(recorder.is_recording)

        audio_array = recorder.stop_array()
        self.assertFalse(recorder.is_recording)
        self.assertEqual(audio_array.dtype, np.float32)
        self.assertEqual(audio_array.shape[0], SAMPLE_RATE_HZ // 2)
        self.assertTrue(sd.last_stream.stopped and sd.last_stream.closed)

    def test_no_microphone_raises_readable_error(self) -> None:
        """Verify missing microphone devices surface a clear RecorderError."""
        sd = _FakeSoundDevice([{"name": "Speakers", "max_input_channels": 0}])
        recorder = PushToTalkRecorder(sd_module=sd)

        with self.assertRaises(RecorderError) as ctx:
            recorder.start()
        self.assertIn("No microphone", str(ctx.exception))
        self.assertEqual(list_input_devices(sd_module=sd), [])

    def test_auto_stop_triggers_after_speech_and_trailing_silence(self) -> None:
        """Verify on_auto_stop fires after audible speech followed by configured silence gap."""
        import threading

        sd = _FakeSoundDevice([{"name": "USB Mic", "max_input_channels": 1}])
        recorder = PushToTalkRecorder(silence_auto_stop_seconds=0.5, sd_module=sd)
        fired = threading.Event()
        recorder.set_on_auto_stop(fired.set)

        recorder.start()
        stream = sd.last_stream
        self.assertIsNotNone(stream)
        silence = np.zeros((int(SAMPLE_RATE_HZ * 0.6), 1), dtype=np.float32)
        stream.callback(silence, silence.shape[0], None, None)

        self.assertTrue(fired.wait(timeout=2.0))
        _ = recorder.stop_array()

    def test_analyze_audio_quality_handles_silence_short_and_speech(self) -> None:
        """Verify silence and very short taps are rejected while audible waveforms pass."""
        silence = np.zeros(SAMPLE_RATE_HZ, dtype=np.float32)
        silence_res = analyze_audio_quality(silence)
        self.assertFalse(silence_res.usable)
        self.assertIn("silence", silence_res.reason.lower())

        too_short = np.ones(100, dtype=np.float32) * 0.1
        short_res = analyze_audio_quality(too_short)
        self.assertFalse(short_res.usable)
        self.assertIn("short", short_res.reason.lower())

        audible = 0.15 * np.sin(
            2 * np.pi * 300.0 * np.arange(SAMPLE_RATE_HZ, dtype=np.float32) / SAMPLE_RATE_HZ
        )
        ok_res = analyze_audio_quality(audible)
        self.assertTrue(ok_res.usable)

    def test_default_silence_auto_stop_is_five_seconds(self) -> None:
        """Verify default push-to-talk silence auto-stop timeout is 5.0 seconds."""
        self.assertEqual(SILENCE_AUTO_STOP_SECONDS, 5.0)
        recorder = PushToTalkRecorder(sd_module=_FakeSoundDevice([]))
        self.assertEqual(recorder.silence_auto_stop_seconds, 5.0)
