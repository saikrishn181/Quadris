"""Unit tests for core/multilingual.py covering Telugu, Hindi, English, and all mixed commands."""

from __future__ import annotations

import unittest

from config.settings import Settings
from core.multilingual import normalize_multilingual_command
from core.tools import match_rule_command


class TestMultilingual(unittest.TestCase):
    """Tests for Telugu, Hindi, English, Tenglish, Hinglish, and trilingual commands."""

    def test_tenglish_hinglish_trilingual_and_unicode_normalization(self) -> None:
        """Verify all 2-way and 3-way mixes normalize into valid Quadris rule commands."""
        settings = Settings(device_authorized=True)

        cases = [
            ("Chrome open cheyyi", "open_application", {"name": "Chrome"}),
            ("Bro YouTube kholo", "open_website", {"url": "https://www.youtube.com"}),
            (
                "YouTube lo AI search cheyyi",
                "open_website",
                {"url": "https://www.youtube.com/results?search_query=AI"},
            ),
            (
                "Spotify mein Kalyani song play karo",
                "open_website",
                {"url": "https://open.spotify.com/search/Kalyani%20song"},
            ),
            (
                "Chrome open karo aur compacted meaning search cheyyi",
                "open_website",
                {"url": "https://www.google.com/search?q=compacted+meaning"},
            ),
            (
                "యూట్యూబ్‌లో AI సెర్చ్ చేయి",
                "open_website",
                {"url": "https://www.youtube.com/results?search_query=AI"},
            ),
            (
                "क्रोम खोलो",
                "open_application",
                {"name": "Chrome"},
            ),
        ]

        for spoken, expected_tool, expected_args in cases:
            req = match_rule_command(spoken, settings)
            self.assertIsNotNone(req, msg=f"Failed to match: {spoken}")
            assert req is not None
            self.assertEqual(req.name, expected_tool, msg=spoken)
            self.assertEqual(req.arguments, expected_args, msg=spoken)

    def test_mixed_email_note_and_chat_preservation(self) -> None:
        """Verify mixed email/note commands parse cleanly while normal mixed chat passes through."""
        settings = Settings(device_authorized=True)
        facts = [{"key": "contact:my friend", "label": "My Friend", "value": "amigo@example.com"}]

        mail_req = match_rule_command(
            "Gmail open chesi my friend ki mail rayi about Quadris project succeeded",
            settings,
            memory_facts=facts,
        )
        self.assertIsNotNone(mail_req)
        assert mail_req is not None
        self.assertEqual(mail_req.name, "draft_email")
        self.assertEqual(mail_req.arguments["to"], "amigo@example.com")

        note_req = match_rule_command(
            "Notes lo ek note likho: 1 kg tomatoes, 1 kg brinjal",
            settings,
        )
        self.assertIsNotNone(note_req)
        assert note_req is not None
        self.assertEqual(note_req.name, "create_note")
        self.assertIn("1 kg brinjal", note_req.arguments["content"])

        self.assertEqual(
            normalize_multilingual_command("Ela unnav kaise ho bro?"),
            "Ela unnav kaise ho bro?",
        )
        self.assertIsNone(match_rule_command("Telugu lo cheppu bro", settings))
