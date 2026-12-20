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
        self.assertIn("explain-clipboard-btn", INDEX_HTML_PATH.read_text(encoding="utf-8"))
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
