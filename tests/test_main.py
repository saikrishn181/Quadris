"""Unit tests for main.py."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from interface.dashboard import QuadrisBridge
from main import QuadrisAppContext, initialize_app, parse_args


class TestMain(unittest.TestCase):
    """Tests for Quadris startup wiring in main.py."""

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
