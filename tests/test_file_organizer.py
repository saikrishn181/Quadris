"""Unit tests for the approval-first local file organizer."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from api.call import handle_vercel_rpc
from computer.file_organizer import (
    apply_folder_organization,
    parse_organize_request,
    plan_folder_organization,
)
from config.settings import Settings
from interface.web_server import ALLOWED_BRIDGE_METHODS


class TestFileOrganizer(unittest.TestCase):
    """Tests for organize command parsing, safety rules, non-overwrite moves, and Android note."""

    def test_parse_plan_and_apply_without_overwrite(self) -> None:
        """Verify categories group safely, skip hidden/shortcuts, block outside roots, and avoid overwrite."""
        self.assertEqual(parse_organize_request("organize my downloads"), "downloads")
        self.assertEqual(parse_organize_request("sort documents"), "documents")
        self.assertIsNone(parse_organize_request("open downloads"))

        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            dl = root / "Downloads"
            dl.mkdir()
            (dl / "photo.png").write_text("img", encoding="utf-8")
            (dl / "report.pdf").write_text("pdf", encoding="utf-8")
            (dl / "app.exe").write_text("bin", encoding="utf-8")
            (dl / "shortcut.lnk").write_text("lnk", encoding="utf-8")
            (dl / ".hidden.txt").write_text("dot", encoding="utf-8")
            (dl / "Images").mkdir()
            (dl / "Images" / "photo.png").write_text("existing", encoding="utf-8")

            outside = root / "Outside"
            outside.mkdir()
            settings = Settings(allowed_folders=[str(dl)])

            blocked = plan_folder_organization(str(outside), settings)
            self.assertFalse(blocked["ok"])

            plan = plan_folder_organization(str(dl), settings)
            self.assertTrue(plan["ok"])
            self.assertEqual(plan["counts"], {"Documents": 1, "Images": 1, "Installers": 1})
            self.assertIn("No files will be deleted", plan["preview"])

            applied = apply_folder_organization(plan)
            self.assertTrue(applied["ok"])
            self.assertEqual(applied["moved"], 3)
            self.assertTrue((dl / "Images" / "photo.png").is_file())
            self.assertEqual((dl / "Images" / "photo.png").read_text(encoding="utf-8"), "existing")
            self.assertTrue((dl / "Images" / "photo_1.png").is_file())
            self.assertTrue((dl / "Documents" / "report.pdf").is_file())
            self.assertTrue((dl / "Installers" / "app.exe").is_file())
            self.assertTrue((dl / "shortcut.lnk").is_file())
            self.assertTrue((dl / ".hidden.txt").is_file())

    def test_allowlist_and_android_vercel_message(self) -> None:
        """Verify preview RPC is allowlisted and Android/Vercel responds honestly."""
        self.assertIn("preview_organize_folder", ALLOWED_BRIDGE_METHODS)
        _, res = handle_vercel_rpc("send_message", ["organize my downloads", [], {}])
        self.assertTrue(res["result"]["ok"])
        self.assertIn("Windows Quadris desktop app", res["result"]["reply"])
