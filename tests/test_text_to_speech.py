"""Unit tests for voice/text_to_speech.py."""

from __future__ import annotations

import threading
import unittest

from voice.text_to_speech import SpeechSpeaker


class _FakeTTSEngine:
    """Fake pyttsx3 engine supporting rate, word callback, runAndWait, and stop."""

    def __init__(self, hold_until_stop: bool = False) -> None:
        self.properties: dict[str, object] = {}
        self.spoken: list[str] = []
        self.callbacks: dict[str, object] = {}
        self.stop_called = False
        self.started_event = threading.Event()
        self.release_event = threading.Event()
        self._hold_until_stop = hold_until_stop

    def setProperty(self, key: str, value: object) -> None:
        self.properties[key] = value

    def connect(self, event_name: str, callback: object) -> None:
        self.callbacks[event_name] = callback

    def say(self, text: str) -> None:
        self.spoken.append(text)

    def runAndWait(self) -> None:
        self.started_event.set()
        if self._hold_until_stop:
            self.release_event.wait(timeout=2.0)

    def stop(self) -> None:
        self.stop_called = True
        self.release_event.set()


class TestTextToSpeech(unittest.TestCase):
    """Tests for background TTS playback, speed setting, mute, and Stop interruption."""

    def test_speak_async_applies_speed_and_completes(self) -> None:
        """Verify speak_async runs on a background thread and applies voice_speed."""
        engine = _FakeTTSEngine()
        speaker = SpeechSpeaker(speed=210, engine_factory=lambda: engine)
        done = threading.Event()

        thread = speaker.speak_async("Hello from Quadris", on_done=done.set)
        self.assertIsNotNone(thread)
        self.assertTrue(done.wait(timeout=2.0))
        self.assertEqual(engine.properties["rate"], 210)
        self.assertEqual(engine.spoken, ["Hello from Quadris"])
        self.assertFalse(speaker.is_speaking)

    def test_muted_speaker_does_not_initialize_or_speak(self) -> None:
        """Verify muted TTS returns immediately without running the speech engine."""
        created: list[object] = []
        speaker = SpeechSpeaker(muted=True, engine_factory=lambda: created.append(1) or _FakeTTSEngine())
        done = threading.Event()

        thread = speaker.speak_async("Should stay silent", on_done=done.set)
        self.assertIsNone(thread)
        self.assertTrue(done.is_set())
        self.assertEqual(created, [])

    def test_stop_speaking_interrupts_active_playback(self) -> None:
        """Verify stop() invokes engine.stop() and unblocks active speech."""
        engine = _FakeTTSEngine(hold_until_stop=True)
        speaker = SpeechSpeaker(engine_factory=lambda: engine)
        done = threading.Event()

        speaker.speak_async("Long message being interrupted", on_done=done.set)
        self.assertTrue(engine.started_event.wait(timeout=2.0))
        self.assertTrue(speaker.is_speaking)

        speaker.stop()
        self.assertTrue(engine.stop_called)
        self.assertTrue(done.wait(timeout=2.0))
        self.assertFalse(speaker.is_speaking)
