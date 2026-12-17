"""Unit tests for computer/files.py."""

from __future__ import annotations

import os
from pathlib import Path
import tempfile
import unittest

from computer.files import MAX_SEARCH_RESULTS, create_folder, create_note, find_files, search_files
from config.settings import Settings


class TestFiles(unittest.TestCase):
    """Tests for allowed file searching (max 20) and safe folder creation."""

    def test_search_files_caps_at_20_and_skips_shortcuts(self) -> None:
        """Verify search_files finds matches inside allowed folders, caps at 20, skips .lnk/symlinks."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            allowed = Path(tmp_dir) / "Docs"
            outside = Path(tmp_dir) / "Outside"
            allowed.mkdir()
            outside.mkdir()

            for idx in range(25):
                (allowed / f"note_{idx:02d}.txt").write_text("hi", encoding="utf-8")
            (allowed / "note_shortcut.lnk").write_text("shortcut", encoding="utf-8")
            (outside / "note_secret.txt").write_text("secret", encoding="utf-8")

            try:
                os.symlink(outside / "note_secret.txt", allowed / "note_symlink.txt")
            except OSError:
                pass

            result = search_files("note", [str(allowed)])
            self.assertTrue(result["ok"])
            self.assertEqual(result["count"], MAX_SEARCH_RESULTS)
            self.assertEqual(len(result["matches"]), 20)
            for match in result["matches"]:
                self.assertFalse(match.endswith(".lnk"))
                self.assertNotIn("Outside", match)

            direct = find_files("note", allowed, max_results=5)
            self.assertEqual(len(direct), 5)

    def test_create_folder_inside_and_outside_allowed_folders(self) -> None:
        """Verify create_folder succeeds inside allowed folders and blocks outside paths."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            allowed = Path(tmp_dir) / "Documents"
            outside = Path(tmp_dir) / "Outside"
            allowed.mkdir()
            outside.mkdir()
            settings = Settings(allowed_folders=[str(allowed)])

            ok_res = create_folder(allowed / "Projects" / "Quadris", settings=settings)
            self.assertTrue(ok_res["ok"])
            self.assertTrue(ok_res["created"])
            self.assertTrue((allowed / "Projects" / "Quadris").is_dir())

            blocked = create_folder(outside / "Bad", settings=settings)
            self.assertFalse(blocked["ok"])
            self.assertFalse((outside / "Bad").exists())

            traversal = create_folder(str(allowed) + "/../Outside/Bad2", settings=settings)
            self.assertFalse(traversal["ok"])
            self.assertFalse((outside / "Bad2").exists())

    def test_create_note_writes_file_inside_allowed_folder(self) -> None:
        """Verify create_note writes a sanitized .txt note inside allowed_folders cleanly."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            allowed = Path(tmp_dir) / "Documents"
            allowed.mkdir()
            settings = Settings(allowed_folders=[str(allowed)])
            res = create_note(
                title="Vegetable list",
                content="1 kg tomatoes, 1 kg brinjal, 1 kg bottle gourd",
                open_in_app=False,
                settings=settings,
            )
            self.assertTrue(res["ok"])
            note_path = Path(res["path"])
            self.assertTrue(note_path.is_file())
            text = note_path.read_text(encoding="utf-8")
            self.assertIn("1 kg tomatoes, 1 kg brinjal, 1 kg bottle gourd", text)
