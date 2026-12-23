"""Unit tests for Quadris pin-to-pin self-knowledge and failed-task retry resolution."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from config.settings import DEFAULT_SYSTEM_PROMPT, Settings
from core.ai_connector import MockConnector
from core.brain import Brain
from core.quadris_knowledge import (
    QUADRIS_IDENTITY_BOOK_BRIEF,
    QUADRIS_PIN_TO_PIN_SPEC,
    QUADRIS_SCRIPT_DOCUMENT,
    answer_quadris_question_offline,
    is_retry_command,
    load_quadris_book,
    resolve_retry_command,
)


class TestQuadrisKnowledge(unittest.TestCase):
    """Tests for pin-to-pin Quadris knowledge and retry resolution."""

    def test_system_prompt_contains_pin_to_pin_quadris_knowledge(self) -> None:
        """Verify QUADRIS_PIN_TO_PIN_SPEC holds architecture details and injects on demand for speed."""
        self.assertIn("Quadris", DEFAULT_SYSTEM_PROMPT)
        self.assertIn("NEVER invent, guess, or make up any phone number", DEFAULT_SYSTEM_PROMPT)
        self.assertIn("QuadrisOverlayService.kt", QUADRIS_PIN_TO_PIN_SPEC)
        self.assertIn("QuadrisAccessibilityService.kt", QUADRIS_PIN_TO_PIN_SPEC)
        self.assertIn("api/call.py", QUADRIS_PIN_TO_PIN_SPEC)
        self.assertIn("main.py", QUADRIS_PIN_TO_PIN_SPEC)
        self.assertIn("QUADRIS PIN-TO-PIN IDENTITY", QUADRIS_PIN_TO_PIN_SPEC)
        self.assertIn("no-terminal", QUADRIS_PIN_TO_PIN_SPEC.lower())
        self.assertIn("Replaceable", QUADRIS_PIN_TO_PIN_SPEC)

        brain = Brain(MockConnector(), Settings())
        fast_msgs = brain._build_model_messages([{"role": "user", "content": "hello"}])
        self.assertIn("THE BOOK OF QUADRIS", fast_msgs[0]["content"])
        self.assertNotIn("QUADRIS PIN-TO-PIN IDENTITY", fast_msgs[0]["content"])
        spec_msgs = brain._build_model_messages([{"role": "user", "content": "explain the script of Quadris"}])
        self.assertIn("QUADRIS PIN-TO-PIN IDENTITY", spec_msgs[0]["content"])

        book_text = load_quadris_book()
        for chapter in ("Chapter 1", "Chapter 2", "Chapter 3", "Chapter 4", "Chapter 5"):
            self.assertIn(chapter, book_text)
        self.assertIn("QUADRIS_ROUTER_API_KEY", book_text)
        self.assertIn("QUADRIS_WORKER_API_KEY", book_text)
        self.assertIn("Never claim 'I can't open apps'", QUADRIS_IDENTITY_BOOK_BRIEF)

    def test_mock_connector_answers_quadris_questions_accurately(self) -> None:
        """Verify offline MockConnector answers purpose and script questions without placeholder echo."""
        self.assertIsNone(answer_quadris_question_offline("hello quadris"))
        reply = answer_quadris_question_offline("What is the purpose of Quadris?")
        self.assertIsNotNone(reply)
        self.assertEqual(reply, QUADRIS_SCRIPT_DOCUMENT)

        connector = MockConnector()
        res = connector.chat(
            [{"role": "user", "content": "Explain the script of Quadris pin to pin"}],
            tools=[],
        )
        self.assertFalse(res.is_tool_request)
        self.assertIn("Purpose of Quadris", res.text or "")
        self.assertIn("QuadrisAccessibilityService.kt", res.text or "")

    def test_retry_command_resolution_and_brain_execution(self) -> None:
        """Verify 'do it again' resolves to prior user task in history and Brain runs it cleanly."""
        self.assertTrue(is_retry_command("Do it again"))
        self.assertTrue(is_retry_command("try again please"))
        self.assertFalse(is_retry_command("open youtube"))

        history = [
            {"role": "user", "content": "open youtube"},
            {"role": "assistant", "content": "Could not open."},
            {"role": "user", "content": "do it again"},
        ]
        self.assertEqual(resolve_retry_command("do it again", history), "open youtube")

        with tempfile.TemporaryDirectory() as tmp_dir:
            opened: list[str] = []
            brain = Brain(
                connector=MockConnector(),
                settings=Settings(allowed_folders=[tmp_dir]),
                tool_executor=lambda name, args: (
                    opened.append(f"{name}:{args.get('url', '')}") or {"ok": True, "message": "Opened YouTube."}
                ),
                db_path=Path(tmp_dir) / "quadris.db",
                session_id="retry-session",
            )
            first = brain.ask("open youtube")
            self.assertTrue(first.ok)
            retry = brain.ask("Do it again")
            self.assertTrue(retry.ok)
            self.assertEqual(len(opened), 2)
            self.assertEqual(opened[0], opened[1])
