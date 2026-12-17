"""Unit tests for safety/permissions.py."""

from __future__ import annotations

import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from config.settings import Settings
from safety.permissions import (
    is_app_allowed,
    is_path_allowed,
    is_tool_allowed,
    requires_confirmation,
    validate_tool_request,
    verify_access_password,
)


class TestPermissions(unittest.TestCase):
    """Tests for tool existence, argument types, path/shortcut blocking, confirmations, and auth."""

    def test_verify_access_password(self) -> None:
        """Verify first-launch password check without storing plaintext in code."""
        with patch.dict(os.environ, {}, clear=True):
            self.assertTrue(verify_access_password("vrhs.sai.ai.2026-2027"))
            self.assertFalse(verify_access_password("wrong-password"))
            self.assertFalse(verify_access_password(""))

        with patch.dict(os.environ, {"QUADRIS_ACCESS_PASSWORD": "custom-override"}, clear=True):
            self.assertTrue(verify_access_password("custom-override"))
            self.assertFalse(verify_access_password("vrhs.sai.ai.2026-2027"))

    def test_only_v1_tools_are_allowed(self) -> None:
        """Verify only the approved tools are permitted; delete/terminal tools are blocked."""
        self.assertTrue(is_tool_allowed("open_application"))
        self.assertTrue(is_tool_allowed("open_website"))
        self.assertTrue(is_tool_allowed("search_files"))
        self.assertTrue(is_tool_allowed("create_folder"))
        self.assertTrue(is_tool_allowed("create_note"))
        self.assertTrue(is_tool_allowed("draft_email"))
        self.assertTrue(is_tool_allowed("scan_device_programs"))
        self.assertTrue(is_tool_allowed("web_search"))

        self.assertFalse(is_tool_allowed("delete_file"))
        self.assertFalse(is_tool_allowed("run_terminal"))
        self.assertFalse(is_tool_allowed("powershell"))

    def test_is_path_allowed_and_blocks_traversal_and_shortcuts(self) -> None:
        """Verify paths inside allowed roots pass, while .., outside paths, and shortcuts fail."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            base = Path(tmp_dir)
            docs = base / "Documents"
            outside = base / "Outside"
            docs.mkdir()
            outside.mkdir()

            self.assertTrue(is_path_allowed(docs / "MyProject", [docs]))
            self.assertFalse(is_path_allowed(outside / "Secret", [docs]))
            self.assertFalse(is_path_allowed(str(docs) + "/../Outside/Secret", [docs]))
            self.assertFalse(is_path_allowed("..\\Outside\\Secret", [docs]))
            self.assertFalse(is_path_allowed(docs / "evil.lnk", [docs]))
            self.assertFalse(is_path_allowed(docs / "link.url", [docs]))

            symlink_escape = docs / "escape_link"
            try:
                os.symlink(outside, symlink_escape, target_is_directory=True)
            except OSError:
                self.skipTest("Symlink creation not permitted in this environment.")

            self.assertFalse(is_path_allowed(symlink_escape / "nested", [docs]))

    def test_is_app_allowed_case_insensitive(self) -> None:
        """Verify app allowlist permits configured apps and rejects unapproved apps."""
        apps = {"Notepad": "notepad.exe", "Calculator": "calc.exe", "Chrome": "chrome.exe"}
        self.assertTrue(is_app_allowed("notepad", apps))
        self.assertTrue(is_app_allowed("Chrome", apps))
        self.assertFalse(is_app_allowed("cmd", apps))
        self.assertFalse(is_app_allowed("powershell", apps))

    def test_validate_tool_request_checks_types_and_rules(self) -> None:
        """Verify argument types, unknown keys, and tool-specific policies are enforced."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            settings = Settings(allowed_folders=[tmp_dir])

            ok, _ = validate_tool_request("open_application", {"name": "notepad"}, settings)
            self.assertTrue(ok)

            ok, reason = validate_tool_request("open_application", {"name": 123}, settings)
            self.assertFalse(ok)
            self.assertIn("str", reason)

            ok, _ = validate_tool_request(
                "create_folder", {"path": str(Path(tmp_dir) / "NewDir"), "extra": 1}, settings
            )
            self.assertFalse(ok)

            ok, _ = validate_tool_request(
                "create_folder", {"path": str(Path(tmp_dir) / "NewDir")}, settings
            )
            self.assertTrue(ok)

            ok, _ = validate_tool_request("search_files", {"query": "../secret"}, settings)
            self.assertFalse(ok)

            ok, _ = validate_tool_request("web_search", {"query": "python 3.12"}, settings)
            self.assertTrue(ok)

            ok, _ = validate_tool_request("open_website", {"url": "youtube"}, settings)
            self.assertTrue(ok)

            ok, _ = validate_tool_request("open_website", {"url": "https://github.com"}, settings)
            self.assertTrue(ok)

            ok, reason = validate_tool_request(
                "open_website", {"url": "javascript:alert(1)"}, settings
            )
            self.assertFalse(ok)
            self.assertIn("http and https", reason)

            ok, _ = validate_tool_request("open_website", {"url": 42}, settings)
            self.assertFalse(ok)

    def test_confirmation_policy(self) -> None:
        """Verify state-changing/scan tools require confirmation while read/launch tools do not."""
        self.assertTrue(requires_confirmation("create_folder", {"path": "Documents/New"}))
        self.assertTrue(requires_confirmation("create_note", {"title": "List", "content": "Items"}))
        self.assertTrue(requires_confirmation("scan_device_programs", {}))
        self.assertFalse(requires_confirmation("draft_email", {"body": "Hello"}))
        self.assertFalse(requires_confirmation("open_application", {"name": "Notepad"}))
        self.assertFalse(requires_confirmation("open_website", {"url": "https://github.com"}))
        self.assertFalse(requires_confirmation("search_files", {"query": "notes"}))
        self.assertFalse(requires_confirmation("web_search", {"query": "weather"}))
