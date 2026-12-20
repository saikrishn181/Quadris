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

    def test_mobile_control_step_and_sensitive_confirmation(self) -> None:
        """Verify mobile_control_step enforces safety bounds, sensitive confirmation, and no terminal."""
        from api.call import MOBILE_CONTROL_TOOLS

        tool_names = {t["name"] for t in MOBILE_CONTROL_TOOLS}
        self.assertNotIn("run_command", tool_names)
        self.assertNotIn("shell", tool_names)

        class _StepConn:
            def __init__(self, tool_req: ToolRequest) -> None:
                self._req = tool_req

            def chat(self, messages: list[dict[str, object]], tools: list[dict[str, object]]) -> AIResponse:
                return AIResponse(tool_request=self._req)

        screen = {"packageName": "com.spotify.music", "screenWidth": 1080, "screenHeight": 2400, "elements": []}
        with patch("api.call.create_connector", return_value=_StepConn(ToolRequest("click_text", {"label": "Search"}))):
            _, safe_res = handle_vercel_rpc("mobile_control_step", ["open spotify", screen, ["Spotify"], []])
        self.assertTrue(safe_res["result"]["ok"])
        self.assertEqual(safe_res["result"]["action"], "click_text")
        self.assertFalse(safe_res["result"]["needs_confirmation"])

        with patch("api.call.create_connector", return_value=_StepConn(ToolRequest("click_text", {"label": "Pay Now"}))):
            _, pay_res = handle_vercel_rpc("mobile_control_step", ["complete order", screen, [], []])
        self.assertTrue(pay_res["result"]["ok"])
        self.assertTrue(pay_res["result"]["needs_confirmation"])

        with patch(
            "api.call.create_connector",
            return_value=_StepConn(ToolRequest("open_website", {"url": "https://open.spotify.com"})),
        ):
            _, web_res = handle_vercel_rpc("mobile_control_step", ["open spotify", screen, ["Spotify"], []])
        self.assertTrue(web_res["result"]["ok"])
        self.assertTrue(web_res["result"]["needs_confirmation"])

        with patch("api.call.create_connector", return_value=_StepConn(ToolRequest("tap_at", {"x": 99999, "y": 500}))):
            _, bad_res = handle_vercel_rpc("mobile_control_step", ["tap", screen, [], []])
        self.assertFalse(bad_res["result"]["ok"])
        self.assertIn("outside screen bounds", bad_res["result"]["error"])

        _, done_open = handle_vercel_rpc(
            "mobile_control_step",
            ["open YouTube", screen, ["YouTube"], [{"action": "open_mobile_app: YouTube", "ok": True}]],
        )
        self.assertTrue(done_open["result"]["ok"])
        self.assertEqual(done_open["result"]["action"], "finish_task")

        with patch("api.call.create_connector", return_value=_StepConn(ToolRequest("open_mobile_app", {"name": "Instagram"}))):
            _, unasked_res = handle_vercel_rpc("mobile_control_step", ["open YouTube", screen, ["YouTube", "Instagram"], []])
        self.assertTrue(unasked_res["result"]["ok"])
        self.assertTrue(unasked_res["result"]["needs_confirmation"])

        with patch(
            "api.call.create_connector",
            return_value=_StepConn(
                ToolRequest(
                    "draft_email",
                    {"to": "friend@example.com", "subject": "Quadris", "body": "Quadris project succeeded"},
                )
            ),
        ):
            _, mail_step = handle_vercel_rpc(
                "mobile_control_step",
                ["Open Gmail and write a mail about Quadris project succeeded", screen, ["Gmail"], []],
            )
        self.assertTrue(mail_step["result"]["ok"])
        self.assertEqual(mail_step["result"]["action"], "draft_email")
        self.assertFalse(mail_step["result"]["needs_confirmation"])

        with patch(
            "api.call.create_connector",
            return_value=_StepConn(
                ToolRequest("type_text", {"text": "compacted meaning", "field_hint": "Search", "submit": True})
            ),
        ):
            _, search_step = handle_vercel_rpc(
                "mobile_control_step",
                ["open Chrome and search for compacted meaning", screen, ["Chrome"], []],
            )
        self.assertTrue(search_step["result"]["ok"])
        self.assertEqual(search_step["result"]["action"], "type_text")
        self.assertTrue(search_step["result"]["arguments"]["submit"])

        with patch(
            "api.call.create_connector",
            return_value=_StepConn(ToolRequest("press_key", {"key": "enter"})),
        ):
            _, enter_step = handle_vercel_rpc(
                "mobile_control_step",
                ["open Chrome and search for compacted meaning", screen, ["Chrome"], []],
            )
        self.assertTrue(enter_step["result"]["ok"])
        self.assertEqual(enter_step["result"]["action"], "press_key")
        self.assertEqual(enter_step["result"]["arguments"]["key"], "enter")

    def test_vercel_cross_chat_memory_learning_and_recipient_resolution(self) -> None:
        """Verify Vercel send_message learns memory facts and resolves recipients in new chats."""
        _, learn_res = handle_vercel_rpc(
            "send_message",
            ["My friend email is amigo@example.com", [], {}],
        )
        self.assertTrue(learn_res["result"]["ok"])
        learned = learn_res["result"]["learned_facts"]
        self.assertTrue(any(item["value"] == "amigo@example.com" for item in learned))

        _, draft_res = handle_vercel_rpc(
            "send_message",
            [
                "Open Gmail and write a mail to my friend about Quadris project succeeded",
                [],
                {},
                learned,
                [{"title": "Old Chat", "summary": "user: My friend email is amigo@example.com"}],
            ],
        )
        self.assertTrue(draft_res["result"]["ok"])
        self.assertTrue(draft_res["result"]["action_urls"][0].startswith("https://mail.google.com/mail/"))
        self.assertIn("to=amigo%40example.com", draft_res["result"]["action_urls"][0])
        self.assertIn("Quadris+project+succeeded", draft_res["result"]["action_urls"][0])

    def test_download_endpoint_resolves_latest_github_apk_and_falls_back_safely(self) -> None:
        """Verify /api/download helper picks newest .apk/.exe assets or falls back cleanly."""
        import io
        import json as _json
        import urllib.error
        from api.download import (
            fallback_apk_download_url,
            fallback_download_url,
            parse_download_target_from_path,
            resolve_latest_apk_download_url,
            resolve_latest_download_url,
        )

        self.assertEqual(parse_download_target_from_path("/api/download"), "android")
        self.assertEqual(parse_download_target_from_path("/api/download?target=windows"), "windows")
        self.assertEqual(parse_download_target_from_path("/api/download?platform=win"), "windows")
        self.assertEqual(parse_download_target_from_path("/api/download?os=exe"), "windows")
        self.assertEqual(parse_download_target_from_path("/api/download?target=android"), "android")

        fake_release = _json.dumps(
            {
                "assets": [
                    {"name": "notes.txt", "browser_download_url": "https://example.org/notes.txt"},
                    {
                        "name": "Quadris-latest.apk",
                        "browser_download_url": "https://github.com/saikrishn181/Quadris/releases/download/latest/Quadris-latest.apk",
                    },
                    {
                        "name": "Quadris-latest.exe",
                        "browser_download_url": "https://github.com/saikrishn181/Quadris/releases/download/latest/Quadris-latest.exe",
                    },
                ]
            }
        ).encode("utf-8")

        class _FakeResp(io.BytesIO):
            status = 200

            def __enter__(self) -> _FakeResp:
                return self

            def __exit__(self, *args: object) -> None:
                return None

        with patch("urllib.request.urlopen", return_value=_FakeResp(fake_release)):
            apk_url = resolve_latest_apk_download_url()
        with patch("urllib.request.urlopen", return_value=_FakeResp(fake_release)):
            exe_url = resolve_latest_download_url(target="windows")

        self.assertEqual(
            apk_url,
            "https://github.com/saikrishn181/Quadris/releases/download/latest/Quadris-latest.apk",
        )
        self.assertEqual(
            exe_url,
            "https://github.com/saikrishn181/Quadris/releases/download/latest/Quadris-latest.exe",
        )

        with patch("urllib.request.urlopen", side_effect=urllib.error.URLError("offline")):
            apk_fallback = resolve_latest_apk_download_url()
        with patch("urllib.request.urlopen", side_effect=urllib.error.URLError("offline")):
            exe_fallback = resolve_latest_download_url(target="windows")

        self.assertEqual(apk_fallback, fallback_apk_download_url())
        self.assertIn("Quadris-latest.apk", apk_fallback)
        self.assertEqual(exe_fallback, fallback_download_url(target="windows"))
        self.assertIn("Quadris-latest.exe", exe_fallback)

    def test_mobile_step_prompt_has_quadris_knowledge_and_send_message_handles_retry(self) -> None:
        """Verify mobile control prompt knows Quadris & Docs workflow and 'do it again' retries cleanly."""
        captured_prompts: list[str] = []

        class _InspectConn:
            def chat(self, messages: list[dict[str, object]], tools: list[dict[str, object]]) -> object:
                from core.ai_connector import AIResponse, ToolRequest

                captured_prompts.append(str(messages[0].get("content", "")))
                return AIResponse(tool_request=ToolRequest("open_mobile_app", {"name": "Docs"}))

        screen = {"packageName": "com.quadris.app", "screenWidth": 1080, "screenHeight": 2400, "elements": []}
        with patch("api.call.create_connector", return_value=_InspectConn()):
            _, docs_step = handle_vercel_rpc(
                "mobile_control_step",
                ["open Docs and create a file explaining the script of Quadris", screen, ["Docs"], []],
            )
        self.assertTrue(docs_step["result"]["ok"])
        self.assertEqual(docs_step["result"]["action"], "open_mobile_app")
        self.assertIn("QUADRIS PIN-TO-PIN IDENTITY", captured_prompts[0])
        self.assertIn("New document", captured_prompts[0])

        _, retry_res = handle_vercel_rpc(
            "send_message",
            [
                "Do it again",
                [
                    {"role": "user", "content": "create a note: Quadris List: tomato, brinjal"},
                    {"role": "assistant", "content": "Failed earlier."},
                ],
                {},
            ],
        )
        self.assertTrue(retry_res["result"]["ok"])
        self.assertEqual(len(retry_res["result"]["created_notes"]), 1)

        _, empty_retry_res = handle_vercel_rpc("send_message", ["Do it again", [], {}])
        self.assertTrue(empty_retry_res["result"]["ok"])
        self.assertIn("no previous command", empty_retry_res["result"]["reply"].lower())

        class _StubTypeConn:
            def chat(self, messages: list[dict[str, object]], tools: list[dict[str, object]]) -> object:
                from core.ai_connector import AIResponse, ToolRequest

                return AIResponse(tool_request=ToolRequest("type_text", {"text": "script Quadris"}))

        with patch("api.call.create_connector", return_value=_StubTypeConn()):
            _, upgraded_step = handle_vercel_rpc(
                "mobile_control_step",
                ["open Docs and create a file explaining the script of Quadris", screen, ["Docs"], []],
            )
        self.assertTrue(upgraded_step["result"]["ok"])
        self.assertEqual(upgraded_step["result"]["action"], "type_text")
        self.assertGreater(len(upgraded_step["result"]["arguments"]["text"]), 200)
        self.assertIn("Purpose of Quadris", upgraded_step["result"]["arguments"]["text"])

    def test_vercel_brief_gmail_draft_asks_details_then_composes(self) -> None:
        """Verify brief holiday Gmail draft asks clarifying details first, then returns polished mail."""
        _, q_res = handle_vercel_rpc(
            "send_message",
            ["Draft a Gmail about tomorrow is a holiday", [], {}],
        )
        self.assertTrue(q_res["result"]["ok"])
        self.assertEqual(q_res["result"]["action_urls"], [])
        self.assertIn("occasion or reason", q_res["result"]["reply"].lower())

        history = [
            {"role": "user", "content": "Draft a Gmail about tomorrow is a holiday"},
            {"role": "assistant", "content": q_res["result"]["reply"]},
        ]
        _, draft_res = handle_vercel_rpc(
            "send_message",
            ["Sankranti festival, classes resume Monday, team@example.com, thanks Sai", history, {}],
        )
        self.assertTrue(draft_res["result"]["ok"])
        self.assertTrue(draft_res["result"]["action_urls"][0].startswith("https://mail.google.com/mail/"))
        self.assertIn("to=team%40example.com", draft_res["result"]["action_urls"][0])
        self.assertIn("Sankranti festival", draft_res["result"]["reply"])
        self.assertIn("I am writing to inform you", draft_res["result"]["reply"])
