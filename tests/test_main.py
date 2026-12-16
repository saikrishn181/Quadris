"""Unit tests for main.py."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from interface.dashboard import QuadrisBridge
from main import QuadrisAppContext, initialize_app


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
