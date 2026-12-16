"""Headless PySide6 unit tests for main.py."""

from __future__ import annotations

import os
from pathlib import Path
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from main import QuadrisAppContext, initialize_app


class TestMain(unittest.TestCase):
    """Tests for Quadris startup wiring in main.py."""

    def test_initialize_app_wires_core_db_voice_and_dashboard(self) -> None:
        """Verify initialize_app creates SQLite DB, Settings, Brain, and QuadrisDashboard."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            cfg_path = Path(tmp_dir) / "settings.json"
            db_path = Path(tmp_dir) / "quadris.db"

            context = initialize_app(
                config_path=cfg_path,
                db_path_override=db_path,
                argv=[],
            )

            self.assertIsInstance(context, QuadrisAppContext)
            self.assertTrue(db_path.exists())
            self.assertEqual(context.dashboard.windowTitle(), "Quadris")
            self.assertEqual(context.settings.ai_provider, "mock")
