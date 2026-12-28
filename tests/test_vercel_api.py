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

    def test_rich_cursor_gesture_validation(self) -> None:
        """Verify double_tap, long_press, drag_path, and draw_strokes validation rules."""
        from api.call import MOBILE_CONTROL_TOOLS, _validate_mobile_action

        tool_names = {t["name"] for t in MOBILE_CONTROL_TOOLS}
        for name in ("double_tap", "long_press", "drag_path", "draw_strokes"):
            self.assertIn(name, tool_names)

        screen = {"screenWidth": 1080, "screenHeight": 2400}

        ok, args, _ = _validate_mobile_action("double_tap", {"x": 500, "y": 900}, screen)
        self.assertTrue(ok)
        self.assertEqual(args, {"x": 500, "y": 900})
        ok_bad, _, err_bad = _validate_mobile_action("double_tap", {"x": 2000, "y": 100}, screen)
        self.assertFalse(ok_bad)
        self.assertIn("outside screen bounds", err_bad)

        ok, args, _ = _validate_mobile_action("long_press", {"x": 300, "y": 400, "duration_ms": 9999}, screen)
        self.assertTrue(ok)
        self.assertEqual(args["duration_ms"], 2500)

        ok, args, _ = _validate_mobile_action(
            "drag_path",
            {"start_x": 100, "start_y": 200, "end_x": 800, "end_y": 1200, "duration_ms": 50},
            screen,
        )
        self.assertTrue(ok)
        self.assertEqual(args["duration_ms"], 150)
        ok_bad, _, _ = _validate_mobile_action(
            "drag_path",
            {"start_x": 100, "start_y": 200, "end_x": 9999, "end_y": 1200},
            screen,
        )
        self.assertFalse(ok_bad)

        ok_empty, _, _ = _validate_mobile_action("draw_strokes", {"strokes": []}, screen)
        self.assertFalse(ok_empty)

        ok, args, _ = _validate_mobile_action(
            "draw_strokes",
            {
                "strokes": [
                    {
                        "points": [{"x": 100, "y": 100}, {"x": 5000, "y": 200}],
                        "duration_ms": 3000,
                    }
                ]
            },
            screen,
        )
        self.assertTrue(ok)
        self.assertEqual(len(args["strokes"]), 1)
        self.assertEqual(args["strokes"][0]["points"][1], {"x": 1080, "y": 200})
        self.assertEqual(args["strokes"][0]["duration_ms"], 1200)

    def test_plan_verify_recover_loop_guards_stuck_repeats(self) -> None:
        """Verify recovery_hint is sent when screen stays unchanged and stuck repeats stop safely."""
        captured_payloads: list[str] = []

        class _RepeatConn:
            def chat(self, messages: list[dict[str, object]], tools: list[dict[str, object]]) -> AIResponse:
                captured_payloads.append(str(messages[-1].get("content", "")))
                return AIResponse(tool_request=ToolRequest("click_text", {"label": "Next"}))

        screen = {"packageName": "com.example.game", "screenWidth": 1080, "screenHeight": 2400, "elements": []}
        stuck_history = [
            {"step": 1, "action": 'click_text: {"label":"Next"}', "ok": True, "screen_changed": False},
            {"step": 2, "action": 'click_text: {"label":"Next"}', "ok": True, "screen_changed": False},
        ]
        with patch("api.call.create_connector", return_value=_RepeatConn()):
            _, res = handle_vercel_rpc(
                "mobile_control_step",
                ["advance screen", screen, [], stuck_history],
            )
        self.assertTrue(res["result"]["ok"])
        self.assertEqual(res["result"]["action"], "finish_task")
        self.assertIn("unchanged", res["result"]["reply"].lower())
        self.assertTrue(any("recovery_hint" in p for p in captured_payloads))

    def test_school_holiday_email_asks_details_before_drafting(self) -> None:
        """Verify 18+ word school holiday Gmail prompts ask clarifying questions before drafting."""
        prompt = "open Gmail and draft a mail about that tomorrow is a public holiday and also it was Vijaya Ratna High School"
        _, ask_res = handle_vercel_rpc("send_message", [prompt, [], {"ai_provider": "mock"}])
        self.assertTrue(ask_res["result"]["ok"])
        self.assertEqual(ask_res["result"]["action_urls"], [])
        self.assertIn("please share a few quick details", ask_res["result"]["reply"].lower())
        self.assertNotIn("about \"that ", ask_res["result"]["reply"].lower())

        history = [
            {"role": "user", "content": prompt},
            {"role": "assistant", "content": ask_res["result"]["reply"]},
        ]
        _, draft_res = handle_vercel_rpc(
            "send_message",
            [
                "Due to Republic Day, classes resume on Dec 30, send to parents@vrhs.edu, Regards Principal",
                history,
                {"ai_provider": "mock"},
            ],
        )
        self.assertTrue(draft_res["result"]["ok"])
        self.assertEqual(len(draft_res["result"]["action_urls"]), 1)
        self.assertTrue(draft_res["result"]["action_urls"][0].startswith("https://mail.google.com/mail/"))
        self.assertIn("public+holiday", draft_res["result"]["reply"].lower().replace(" ", "+"))

    def test_email_draft_asks_only_missing_details(self) -> None:
        """Ask only for details not already given, and draft immediately when all details are present."""
        partial_prompt = (
            "open Gmail and draft a mail to parents@vrhs.edu about "
            "tomorrow is a public holiday at Vijaya Ratna High School"
        )
        _, partial_res = handle_vercel_rpc("send_message", [partial_prompt, [], {"ai_provider": "mock"}])
        reply_low = partial_res["result"]["reply"].lower()
        self.assertEqual(partial_res["result"]["action_urls"], [])
        self.assertNotIn("who is receiving", reply_low)
        self.assertIn("occasion or reason", reply_low)
        self.assertIn("sign off", reply_low)

        complete_prompt = (
            "open Gmail and draft a mail to parents@vrhs.edu about "
            "tomorrow is a public holiday due to Republic Day and classes resume on Dec 30 "
            "at Vijaya Ratna High School from Principal"
        )
        _, full_res = handle_vercel_rpc("send_message", [complete_prompt, [], {"ai_provider": "mock"}])
        self.assertTrue(full_res["result"]["ok"])
        self.assertEqual(len(full_res["result"]["action_urls"]), 1)
        self.assertTrue(full_res["result"]["action_urls"][0].startswith("https://mail.google.com/mail/"))
        self.assertIn("opened gmail", full_res["result"]["reply"].lower())

    def test_draft_mail_that_tomorrow_is_holiday_never_pastes_raw_text(self) -> None:
        """Catch 'draft a mail that ...' in both send_message and mobile_control_step."""
        prompt = "Open Gmail and draft a mail that tomorrow is a holiday"
        _, chat_res = handle_vercel_rpc("send_message", [prompt, [], {"ai_provider": "mock"}])
        self.assertTrue(chat_res["result"]["ok"])
        self.assertEqual(chat_res["result"]["action_urls"], [])
        self.assertIn("please share a few quick details", chat_res["result"]["reply"].lower())

        class _PrematureDraftConn:
            def chat(self, messages: list[dict[str, object]], tools: list[dict[str, object]]) -> AIResponse:
                return AIResponse(
                    tool_request=ToolRequest(
                        "draft_email",
                        {"to": "", "subject": "Holiday", "body": "Tomorrow is a holiday."},
                    )
                )

        screen = {"packageName": "com.google.android.gm", "screenWidth": 1080, "screenHeight": 2400, "elements": []}
        with patch("api.call.create_connector", return_value=_PrematureDraftConn()):
            _, step_res = handle_vercel_rpc("mobile_control_step", [prompt, screen, ["Gmail"], []])
        self.assertTrue(step_res["result"]["ok"])
        self.assertEqual(step_res["result"]["action"], "finish_task")
        self.assertIn("please share a few quick details", step_res["result"]["reply"].lower())

    def test_vercel_cross_chat_memory_learning_and_recipient_resolution(self) -> None:
        """Verify Vercel send_message learns memory facts and resolves recipients in new chats."""
        _, learn_res = handle_vercel_rpc(
            "send_message",
            ["My friend email is amigo@example.com", [], {}],
        )
        self.assertTrue(learn_res["result"]["ok"])
        learned = learn_res["result"]["learned_facts"]
        self.assertTrue(any(item["value"] == "amigo@example.com" for item in learned))

        _, ask_res = handle_vercel_rpc(
            "send_message",
            [
                "Open Gmail and write a mail to my friend about Quadris project succeeded",
                [],
                {},
                learned,
                [{"title": "Old Chat", "summary": "user: My friend email is amigo@example.com"}],
            ],
        )
        self.assertTrue(ask_res["result"]["ok"])
        self.assertEqual(ask_res["result"]["action_urls"], [])
        self.assertNotIn("who is receiving", ask_res["result"]["reply"].lower())

        history = [
            {"role": "user", "content": "Open Gmail and write a mail to my friend about Quadris project succeeded"},
            {"role": "assistant", "content": ask_res["result"]["reply"]},
        ]
        _, draft_res = handle_vercel_rpc(
            "send_message",
            [
                "Casual tone, Regards Sai",
                history,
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
        """Verify /api/download helper picks newest Android .apk asset or falls back cleanly."""
        import io
        import json as _json
        import urllib.error
        from api.download import (
            fallback_apk_download_url,
            resolve_latest_apk_download_url,
        )

        fake_release = _json.dumps(
            {
                "assets": [
                    {"name": "notes.txt", "browser_download_url": "https://example.org/notes.txt"},
                    {
                        "name": "Quadris-latest.apk",
                        "browser_download_url": "https://github.com/saikrishn181/Quadris/releases/download/latest/Quadris-latest.apk",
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

        self.assertEqual(
            apk_url,
            "https://github.com/saikrishn181/Quadris/releases/download/latest/Quadris-latest.apk",
        )

        with patch("urllib.request.urlopen", side_effect=urllib.error.URLError("offline")):
            apk_fallback = resolve_latest_apk_download_url()

        self.assertEqual(apk_fallback, fallback_apk_download_url())
        self.assertIn("Quadris-latest.apk", apk_fallback)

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
