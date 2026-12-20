"""Unit tests for phone-number memory, anti-hallucination guard, Android sync, and prompt speed."""

from __future__ import annotations

from pathlib import Path
import unittest
from unittest.mock import patch

from api.call import handle_vercel_rpc
from core.ai_connector import AIResponse, ToolRequest
from core.memory import (
    extract_memory_facts,
    find_unverified_phone_in_text,
    resolve_phone_from_memory,
)
from core.quadris_knowledge import needs_quadris_spec


class TestMemoryAndSpeed(unittest.TestCase):
    """Tests ensuring saved numbers persist across chats, block hallucinated numbers, and trim bloat."""

    def test_phone_extraction_and_unanchored_remember(self) -> None:
        """Verify phone numbers and 'remember this forever' sentences extract cleanly."""
        facts_1 = extract_memory_facts("9876543210 remember this forever in the app")
        self.assertEqual(resolve_phone_from_memory("that number", facts_1), "9876543210")

        facts_2 = extract_memory_facts("My friend Rahul phone number is +91 91234 56789")
        self.assertEqual(resolve_phone_from_memory("Rahul", facts_2), "+919123456789")
        self.assertEqual(resolve_phone_from_memory("my friend", facts_2), "+919123456789")

        facts_3 = extract_memory_facts("This is my number 9988776655, save it")
        self.assertEqual(resolve_phone_from_memory("my number", facts_3), "9988776655")

    def test_anti_hallucination_blocks_invented_phone_number(self) -> None:
        """Verify mobile_control_step rejects typing a phone number missing from goal and memory."""
        self.assertEqual(
            find_unverified_phone_in_text("9999988888", "type that number", [{"key": "phone:saved", "value": "9876543210"}]),
            "9999988888",
        )
        self.assertIsNone(
            find_unverified_phone_in_text("9876543210", "type that number", [{"key": "phone:saved", "value": "9876543210"}]),
        )

        class _HallucinatingConn:
            def chat(self, messages: list[dict[str, object]], tools: list[dict[str, object]]) -> AIResponse:
                self.last_prompt = str(messages[0]["content"])
                return AIResponse(tool_request=ToolRequest("type_text", {"text": "9999900000"}))

        conn = _HallucinatingConn()
        screen = {"packageName": "com.whatsapp", "screenWidth": 1080, "screenHeight": 2400, "elements": []}
        with patch("api.call.create_connector", return_value=conn):
            _, res = handle_vercel_rpc(
                "mobile_control_step",
                [
                    "open WhatsApp and type that number",
                    screen,
                    ["WhatsApp"],
                    [],
                    [{"key": "phone:saved", "label": "Saved Phone Number", "value": "9876543210"}],
                ],
            )
        self.assertEqual(res["result"]["action"], "finish_task")
        self.assertIn("unverified number", res["result"]["arguments"]["summary"].lower())
        self.assertIn("9876543210", conn.last_prompt)
        self.assertNotIn("QUADRIS PIN-TO-PIN IDENTITY", conn.last_prompt)

    def test_quadris_spec_injected_only_when_relevant(self) -> None:
        """Verify heavy 7.4 KB architecture spec skips ordinary chat and mobile commands."""
        self.assertFalse(needs_quadris_spec("hello"))
        self.assertFalse(needs_quadris_spec("open WhatsApp and type that number"))
        self.assertTrue(needs_quadris_spec("open Docs and explain the script of Quadris"))
        self.assertTrue(needs_quadris_spec("what is Quadris?"))

    def test_android_and_js_memory_sync_hooks_exist(self) -> None:
        """Verify Android MainActivity, DeviceControl, OverlayService, and app.js sync memory."""
        dc = Path("android/app/src/main/java/com/quadris/app/AndroidDeviceControl.kt").read_text(encoding="utf-8")
        ma = Path("android/app/src/main/java/com/quadris/app/MainActivity.kt").read_text(encoding="utf-8")
        ov = Path("android/app/src/main/java/com/quadris/app/QuadrisOverlayService.kt").read_text(encoding="utf-8")
        js = Path("interface/web/app.js").read_text(encoding="utf-8")
        self.assertIn("KEY_MEMORY_FACTS", dc)
        self.assertIn("getMemoryFactsJson", dc)
        self.assertIn("mergeMemoryFacts", dc)
        self.assertIn("fun syncMemoryFacts(", ma)
        self.assertIn("savedMemory", ov)
        self.assertIn("syncMemoryFacts", js)
        self.assertIn("reminders: state.reminders || []", js)
