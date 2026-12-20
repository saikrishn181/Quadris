"""Unit tests for multimodal visual screen fallback, privacy guards, and text-only fallback."""

from __future__ import annotations

import base64
import unittest
from unittest.mock import patch

from api.call import handle_vercel_rpc
from core.ai_connector import (
    AIResponse,
    ConnectorError,
    ToolRequest,
    _to_openai_messages,
    _to_vertex_contents,
)


class TestVisualScreenFallback(unittest.TestCase):
    """Tests for vision message formatting, password screen blocking, and graceful fallback."""

    def test_openai_and_gemini_format_multimodal_images(self) -> None:
        """Verify CloudConnector serializers attach inlineData (Gemini) and image_url (OpenAI)."""
        sample_b64 = base64.b64encode(b"fakejpeg").decode("ascii")
        messages = [
            {"role": "system", "content": "You are Quadris."},
            {"role": "user", "content": "Find the plus button.", "image_base64": sample_b64, "image_mime": "image/jpeg"},
        ]
        oai = _to_openai_messages(messages)
        self.assertIsInstance(oai[1]["content"], list)
        self.assertEqual(oai[1]["content"][1]["type"], "image_url")
        self.assertIn(sample_b64, oai[1]["content"][1]["image_url"]["url"])

        sys_inst, contents = _to_vertex_contents(messages)
        self.assertIsNotNone(sys_inst)
        self.assertEqual(contents[0]["parts"][1]["inlineData"]["mimeType"], "image/jpeg")
        self.assertEqual(contents[0]["parts"][1]["inlineData"]["data"], sample_b64)

    def test_mobile_step_blocks_screenshot_on_password_and_falls_back_on_error(self) -> None:
        """Verify screenshots are dropped when hasPassword=True and text fallback runs on model error."""
        sample_b64 = base64.b64encode(b"fakejpeg").decode("ascii")
        seen_messages: list[dict[str, object]] = []

        class _VisionRejectThenTextConn:
            def chat(self, messages: list[dict[str, object]], tools: list[dict[str, object]]) -> AIResponse:
                seen_messages.append(dict(messages[1]))
                if messages[1].get("image_base64"):
                    raise ConnectorError("Model does not support image input.")
                return AIResponse(tool_request=ToolRequest("tap_at", {"x": 920, "y": 2150}))

        screen_normal = {
            "packageName": "com.google.android.apps.docs.editors.docs",
            "screenWidth": 1080,
            "screenHeight": 2400,
            "hasPassword": False,
            "elements": [],
            "screenshot_base64": sample_b64,
            "screenshot_mime": "image/jpeg",
        }
        with patch("api.call.create_connector", return_value=_VisionRejectThenTextConn()):
            _, res = handle_vercel_rpc(
                "mobile_control_step",
                ["tap the plus button", screen_normal, ["Docs"], []],
            )
        self.assertTrue(res["result"]["ok"])
        self.assertEqual(res["result"]["action"], "tap_at")
        self.assertEqual(len(seen_messages), 2)
        self.assertIn("image_base64", seen_messages[0])
        self.assertNotIn("image_base64", seen_messages[1])

        seen_messages.clear()
        screen_pw = dict(screen_normal, hasPassword=True)
        with patch("api.call.create_connector", return_value=_VisionRejectThenTextConn()):
            _, pw_res = handle_vercel_rpc(
                "mobile_control_step",
                ["tap the plus button", screen_pw, ["Docs"], []],
            )
        self.assertTrue(pw_res["result"]["ok"])
        self.assertEqual(len(seen_messages), 1)
        self.assertNotIn("image_base64", seen_messages[0])
