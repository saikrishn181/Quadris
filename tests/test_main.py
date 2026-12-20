"""Unit tests for main.py."""

from __future__ import annotations

import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from interface.dashboard import QuadrisBridge, _resolve_web_dir
from main import DEFAULT_CONFIG_PATH, QuadrisAppContext, initialize_app, parse_args, resolve_runtime_paths


class TestMain(unittest.TestCase):
    """Tests for Quadris startup wiring and frozen path resolution in main.py."""

    def test_initialize_app_wires_core_db_voice_and_bridge(self) -> None:
        """Verify initialize_app creates SQLite DB, Settings, Brain, and QuadrisBridge."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            cfg_path = Path(tmp_dir) / "settings.json"
            db_path = Path(tmp_dir) / "quadris.db"

            context = initialize_app(
                config_path=cfg_path,
                db_path_override=db_path,
            )

            self.assertIsInstance(context, QuadrisAppContext)
            self.assertIsInstance(context.bridge, QuadrisBridge)
            self.assertTrue(db_path.exists())
            self.assertEqual(context.settings.ai_provider, "mock")

    def test_parse_args_web_mode(self) -> None:
        """Verify CLI arguments support --web, --host, and --port flags."""
        default_args = parse_args([])
        self.assertFalse(default_args.web)
        self.assertEqual(default_args.host, "127.0.0.1")
        self.assertEqual(default_args.port, 8090)

        web_args = parse_args(["--web", "--port", "8095"])
        self.assertTrue(web_args.web)
        self.assertEqual(web_args.port, 8095)

    def test_frozen_runtime_paths_and_meipass_web_dir(self) -> None:
        """Verify frozen Windows builds use LocalAppData storage and bundled web assets."""
        src_cfg, src_db = resolve_runtime_paths(DEFAULT_CONFIG_PATH, None)
        self.assertEqual(src_cfg, DEFAULT_CONFIG_PATH)
        self.assertIsNone(src_db)

        with tempfile.TemporaryDirectory() as tmp_dir:
            local_root = Path(tmp_dir) / "LocalAppData"
            bundled_web = Path(tmp_dir) / "bundle" / "interface" / "web"
            bundled_web.mkdir(parents=True)

            with patch.object(sys, "frozen", True, create=True), patch.dict(
                os.environ, {"LOCALAPPDATA": str(local_root)}, clear=False
            ):
                cfg_path, db_path = resolve_runtime_paths(DEFAULT_CONFIG_PATH, None)

            self.assertEqual(cfg_path, local_root / "Quadris" / "settings.json")
            self.assertEqual(db_path, local_root / "Quadris" / "quadris.db")

            with patch.object(sys, "_MEIPASS", str(Path(tmp_dir) / "bundle"), create=True):
                self.assertEqual(_resolve_web_dir(), bundled_web)
