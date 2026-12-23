"""Unit tests for Clipboard & Screen 'Explain This' copilot across Windows and Android."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from api.call import handle_vercel_rpc
from config.settings import Settings
from core.ai_connector import MockConnector
from core.brain import Brain
from core.explain import (
    build_explain_prompt,
    build_offline_explain_summary,
    format_screen_elements_text,
    is_screen_question,
    parse_explain_request,
    redact_sensitive_text,
)
from database.database import initialize_database
from interface.dashboard import INDEX_HTML_PATH, QuadrisBridge
from interface.web_server import ALLOWED_BRIDGE_METHODS
from safety.action_log import ActionLog


class TestExplainCopilot(unittest.TestCase):
    """Tests for trigger parsing, secret redaction, Windows RPC, Android bridge, and API."""

    def test_parse_and_redact_sensitive_values(self) -> None:
        """Verify clipboard/screen triggers and secret redaction."""
        self.assertEqual(parse_explain_request("explain this"), {"source": "clipboard", "language": "auto"})
        self.assertEqual(parse_explain_request("explain this screen in telugu"), {"source": "screen", "language": "te"})
        self.assertEqual(parse_explain_request("what does this mean?"), {"source": "clipboard", "language": "auto"})
        self.assertEqual(parse_explain_request("what is the problem?"), {"source": "clipboard", "language": "auto"})
        self.assertEqual(parse_explain_request("clear the problem"), {"source": "clipboard", "language": "auto"})
        self.assertIsNone(parse_explain_request("open notepad"))

        raw = "Error password=mysecret api_key: nvapi-1234567890abcdef failed"
        clean = redact_sensitive_text(raw)
        self.assertNotIn("mysecret", clean)
        self.assertNotIn("nvapi-1234567890abcdef", clean)
        self.assertIn("[REDACTED]", clean)
        self.assertIn("Telugu", build_explain_prompt(raw, source="clipboard", language="te"))
        self.assertIn("error message", build_offline_explain_summary(raw).lower())

    def test_bridge_vercel_and_android_hooks(self) -> None:
        """Verify explain RPC, allowlist, Vercel clipboard explain, and Android JS method."""
        self.assertIn("explain_current_context", ALLOWED_BRIDGE_METHODS)
        self.assertNotIn("explain-clipboard-btn", INDEX_HTML_PATH.read_text(encoding="utf-8"))
        main_kt = Path("android/app/src/main/java/com/quadris/app/MainActivity.kt").read_text(encoding="utf-8")
        self.assertIn("fun readClipboardText()", main_kt)

        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "quadris.db"
            initialize_database(db_path)
            settings = Settings(allowed_folders=[tmp_dir], device_authorized=True)
            log = ActionLog(db_path=db_path)
            brain = Brain(MockConnector(), settings, confirm_fn=lambda t, a: False, action_logger=log.record, db_path=db_path)
            bridge = QuadrisBridge(settings, brain, log, db_path=db_path)
            with patch(
                "interface.dashboard.read_clipboard_text",
                return_value={"ok": True, "text": "ModuleNotFoundError: foo password=secret123"},
            ):
                res = bridge.explain_current_context("clipboard", "en")
            self.assertTrue(res["ok"])
            self.assertNotIn("secret123", res["explanation"])
            self.assertIn("ModuleNotFoundError", res["explanation"])

        _, api_res = handle_vercel_rpc(
            "send_message",
            ["explain this", [], {"clipboard_text": "Timeout error password=topsecret"}],
        )
        self.assertTrue(api_res["result"]["ok"])
        self.assertNotIn("topsecret", api_res["result"]["reply"])
        self.assertIn("Timeout error", api_res["result"]["reply"])

    def test_screen_visibility_phrases_privacy_and_hooks(self) -> None:
        """Verify screen questions, redacted elements, password screenshot block, and cross-platform hooks."""
        for phrase in (
            "can you see my screen?",
            "read my screen",
            "look at my screen",
            "what's on my screen?",
            "screen lo em undi",
            "mera screen dekho",
        ):
            self.assertTrue(is_screen_question(phrase), phrase)
        self.assertEqual(parse_explain_request("describe my screen in telugu"), {"source": "screen", "language": "te"})
        self.assertFalse(is_screen_question("open youtube"))

        formatted = format_screen_elements_text(
            {
                "packageName": "com.android.chrome",
                "elements": [{"text": "Search Google"}, {"desc": "password=hiddenpass"}],
            }
        )
        self.assertIn("com.android.chrome", formatted)
        self.assertIn("Search Google", formatted)
        self.assertNotIn("hiddenpass", formatted)
        self.assertIn("[REDACTED]", formatted)

        self.assertNotIn("see-screen-btn", INDEX_HTML_PATH.read_text(encoding="utf-8"))
        main_kt = Path("android/app/src/main/java/com/quadris/app/MainActivity.kt").read_text(encoding="utf-8")
        acc_kt = Path("android/app/src/main/java/com/quadris/app/QuadrisAccessibilityService.kt").read_text(encoding="utf-8")
        ctrl_kt = Path("android/app/src/main/java/com/quadris/app/AndroidDeviceControl.kt").read_text(encoding="utf-8")
        overlay_kt = Path("android/app/src/main/java/com/quadris/app/QuadrisOverlayService.kt").read_text(encoding="utf-8")
        self.assertIn("fun captureScreenContext()", main_kt)
        self.assertIn("fun getAllPermissionsStatus()", main_kt)
        self.assertIn("fun requestAllRuntimePermissions()", main_kt)
        self.assertIn("fun completeAndroidPermissionsSetup()", main_kt)
        self.assertIn("getTargetApplicationRoot()", acc_kt)
        self.assertIn("screenContext: JSONObject?", ctrl_kt)
        self.assertIn("isScreenQuestion(cleaned)", overlay_kt)
        app_js = Path("interface/web/app.js").read_text(encoding="utf-8")
        self.assertNotIn("getDisplayMedia", app_js)
        self.assertIn("window.quadrisRefreshPermissions", app_js)
        dash_py = Path("interface/dashboard.py").read_text(encoding="utf-8")
        self.assertIn("See Screen & Screenshots", dash_py)

        _, missing_res = handle_vercel_rpc("send_message", ["can you see my screen?", [], {}])
        self.assertTrue(missing_res["result"]["ok"])
        self.assertIn("couldn't see your screen", missing_res["result"]["reply"].lower())
        self.assertNotIn("screen sharing when prompted", missing_res["result"]["reply"].lower())

        _, empty_pwd_res = handle_vercel_rpc(
            "send_message",
            ["what is on my screen?", [], {"screen_context": {"hasPassword": True, "elements": [], "screenshot_base64": "AAAA"}}],
        )
        self.assertTrue(empty_pwd_res["result"]["ok"])
        self.assertIn("password field", empty_pwd_res["result"]["reply"].lower())

        _, pwd_res = handle_vercel_rpc(
            "send_message",
            [
                "what is on my screen?",
                [],
                {
                    "screen_context": {
                        "packageName": "com.example.login",
                        "hasPassword": True,
                        "elements": [{"text": "Sign In"}],
                        "screenshot_base64": "AAAA",
                    }
                },
            ],
        )
        self.assertTrue(pwd_res["result"]["ok"])
        self.assertIn("Sign In", pwd_res["result"]["reply"])
        self.assertIn("password field", pwd_res["result"]["reply"].lower())

        class _RejectImageConnector:
            def chat(self, messages, tools=None):
                if any(isinstance(m, dict) and m.get("image_base64") for m in messages):
                    raise RuntimeError("image not supported")
                class _Resp:
                    text = "You are on YouTube showing music videos."
                    tool_request = None
                return _Resp()

        with patch("api.call.create_connector", return_value=_RejectImageConnector()):
            _, fb_res = handle_vercel_rpc(
                "send_message",
                [
                    "what is on my screen?",
                    [],
                    {
                        "ai_provider": "cloud",
                        "cloud_model": "nvidia/nemotron-3.5-super-vl-120b-a12b",
                        "screen_context": {
                            "packageName": "com.google.android.youtube",
                            "hasPassword": False,
                            "elements": [{"text": "Home"}, {"text": "Shorts"}],
                            "screenshot_base64": "AAAA",
                            "screenshot_mime": "image/jpeg",
                        },
                    },
                ],
            )
        self.assertTrue(fb_res["result"]["ok"])
        self.assertIn("YouTube", fb_res["result"]["reply"])
        self.assertIn("QUADRIS_VISION_MODEL", fb_res["result"]["reply"])
