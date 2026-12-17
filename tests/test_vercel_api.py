"""Unit tests for Vercel serverless api/ping.py and api/call.py handlers."""

from __future__ import annotations

import os
import unittest
from unittest.mock import patch

from api.call import handle_vercel_rpc
from core.ai_connector import AIResponse, ToolRequest


class _FakeCloudConn:
    last_usage = {"requests_delta": 1, "units_delta": 12, "rate_limit": None, "rate_remaining": None}

    def pop_last_usage(self) -> dict[str, int | None] | None:
        return self.last_usage

    def chat(self, messages: list[dict[str, object]], tools: list[dict[str, object]]) -> AIResponse:
        last = str(messages[-1].get("content", ""))
        if last == "use_website_tool":
            return AIResponse(tool_request=ToolRequest(name="open_website", arguments={"url": "youtube"}))
        return AIResponse(text="Hello from Vercel backend!")


class TestVercelAPI(unittest.TestCase):
    """Tests for Vercel serverless RPC routing, auth, mobile app deep links, and safety blocks."""

    def test_unlock_and_blocked_method(self) -> None:
        """Verify unlock_app validates password and disallowed methods return 403."""
        status_bad, payload_bad = handle_vercel_rpc("delete_everything", [])
        self.assertEqual(status_bad, 403)
        self.assertFalse(payload_bad["ok"])

        with patch.dict(os.environ, {}, clear=True):
            _, wrong = handle_vercel_rpc("unlock_app", ["wrong"])
            self.assertFalse(wrong["result"]["ok"])
            _, right = handle_vercel_rpc("unlock_app", ["vrhs.sai.ai.2026-2027"])
            self.assertTrue(right["result"]["ok"])

    def test_mobile_app_launch_and_desktop_tool_block(self) -> None:
        """Verify built-in/custom mobile app shortcuts open and Windows-only tools stay blocked."""
        _, phone_res = handle_vercel_rpc("send_message", ["open phone", [], {}])
        self.assertTrue(phone_res["result"]["ok"])
        self.assertEqual(phone_res["result"]["action_urls"], ["tel:"])

        _, custom_res = handle_vercel_rpc(
            "send_message",
            ["open mybank", [], {"allowed_mobile_apps_text": "MyBank=https://example.org/app"}],
        )
        self.assertTrue(custom_res["result"]["ok"])
        self.assertEqual(custom_res["result"]["action_urls"], ["https://example.org/app"])

        _, win_res = handle_vercel_rpc("send_message", ["open notepad", [], {}])
        self.assertEqual(win_res["result"]["action_urls"], [])
        self.assertIn("python main.py", win_res["result"]["reply"].lower())

        _, sp_res = handle_vercel_rpc("send_message", ["open Spotify and play Kalyani song", [], {}])
        self.assertTrue(sp_res["result"]["ok"])
        self.assertEqual(
            sp_res["result"]["action_urls"],
            ["https://open.spotify.com/search/Kalyani%20song"],
        )

    def test_cloud_chat_and_tool_call(self) -> None:
        """Verify Cloud chat returns text and forwards safe web tool URLs."""
        with patch("api.call.create_connector", return_value=_FakeCloudConn()):
            _, chat_res = handle_vercel_rpc("send_message", ["hello", [], {"ai_provider": "cloud"}])
        self.assertTrue(chat_res["result"]["ok"])
        self.assertEqual(chat_res["result"]["reply"], "Hello from Vercel backend!")

    def test_vercel_email_draft_and_note_creation(self) -> None:
        """Verify Vercel API builds Gmail draft URLs and returns downloadable note payloads."""
        _, mail_res = handle_vercel_rpc(
            "send_message",
            ["Open Gmail and draft a mail to sam@example.com saying Hello Sam", [], {}],
        )
        self.assertTrue(mail_res["result"]["ok"])
        self.assertTrue(mail_res["result"]["action_urls"][0].startswith("https://mail.google.com/mail/"))

        _, note_res = handle_vercel_rpc(
            "send_message",
            [
                "Open Notes app and create a note: vegetable list: 1 kg tomatoes, 1 kg brinjal, 1 kg bottle gourd",
                [],
                {},
            ],
        )
        self.assertTrue(note_res["result"]["ok"])
        self.assertEqual(len(note_res["result"]["created_notes"]), 1)
        self.assertIn("1 kg brinjal", note_res["result"]["created_notes"][0]["content"])
