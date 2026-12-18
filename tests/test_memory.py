"""Unit tests for cross-chat memory extraction, mistake learning, and Brain multi-session recall."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from config.settings import Settings
from core.ai_connector import AIResponse
from core.brain import Brain
from core.memory import (
    extract_memory_facts,
    format_memory_context,
    resolve_recipient_from_memory,
)
from database.database import create_chat_session


class _CaptureConnector:
    """Test connector that captures prompts sent to the AI model across sessions."""

    def __init__(self) -> None:
        self.calls: list[list[dict[str, object]]] = []

    def chat(self, messages: list[dict[str, object]], tools: list[dict[str, object]]) -> AIResponse:
        self.calls.append(messages)
        return AIResponse(text="Understood, noted across chats.")


class TestMemoryAndMultiChat(unittest.TestCase):
    """Tests for cross-chat memory learning, mistake recall, and session isolation."""

    def test_extract_contacts_identity_preferences_and_mistakes(self) -> None:
        """Verify email contacts, user identity, rules, and mistake lessons are extracted safely."""
        facts = extract_memory_facts(
            "This is my mail sai@example.com and my friend Rahul email is rahul99@example.com"
        )
        by_key = {item["key"]: item for item in facts}
        self.assertEqual(by_key["my_email"]["value"], "sai@example.com")
        self.assertEqual(by_key["contact:my friend"]["value"], "rahul99@example.com")
        self.assertEqual(by_key["contact:rahul"]["value"], "rahul99@example.com")

        self.assertEqual(resolve_recipient_from_memory("my friend", facts), "rahul99@example.com")
        self.assertEqual(resolve_recipient_from_memory("rahul", facts), "rahul99@example.com")
        self.assertEqual(resolve_recipient_from_memory("myself", facts), "sai@example.com")

        lesson_facts = extract_memory_facts(
            "That was a mistake, don't do only 6 steps when drafting a full email."
        )
        self.assertTrue(any(item["key"].startswith("lesson:") for item in lesson_facts))
        self.assertEqual(extract_memory_facts("My password is secret123"), [])

    def test_brain_cross_chat_memory_and_recipient_resolution_in_new_chat(self) -> None:
        """Verify facts saved in chat 1 persist into chat 2 and resolve email drafts to friends."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "quadris.db"
            settings = Settings(allowed_folders=[tmp_dir], device_authorized=True)
            connector = _CaptureConnector()
            chat1 = create_chat_session(db_path, title="New Chat")["id"]
            brain = Brain(connector=connector, settings=settings, db_path=db_path, session_id=chat1)

            brain.ask("My friend email is dost@example.com")
            brain.ask("Next time, never open Gmail empty without filling the body.")

            chat2 = create_chat_session(db_path, title="New Chat")["id"]
            brain.set_active_session(chat2)

            opened_urls: list[str] = []

            def fake_executor(tool_name: str, arguments: dict[str, object]) -> dict[str, object]:
                opened_urls.append(f"{tool_name}:{arguments.get('to', '')}:{arguments.get('body', '')}")
                return {"ok": True, "output": f"Drafted email to {arguments.get('to', '')}"}

            brain._tool_executor = fake_executor
            draft_reply = brain.ask(
                "Open Gmail and write a mail to my friend about that Quadris project succeeded"
            )
            self.assertTrue(draft_reply.ok)
            self.assertEqual(len(opened_urls), 1)
            self.assertIn("draft_email:dost@example.com:", opened_urls[0])
            self.assertIn("Quadris project succeeded", opened_urls[0])

            brain.ask("What did I teach you?")
            system_msg = str(connector.calls[-1][0]["content"])
            self.assertIn("dost@example.com", system_msg)
            self.assertIn("Recent Past Chats Context", system_msg)

            ctx = format_memory_context(brain.get_memory_facts())
            self.assertIn("dost@example.com", ctx)
