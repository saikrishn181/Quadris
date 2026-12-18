"""Unit tests for config/settings.py."""

from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from config.settings import (
    DEFAULT_AI_PROVIDER,
    DEFAULT_CLOUD_REQUEST_LIMIT,
    DEFAULT_DEVICE_AUTHORIZED,
    DEFAULT_HISTORY_LIMIT,
    DEFAULT_OLLAMA_MODEL,
    DEFAULT_SAVE_HISTORY_ENABLED,
    DEFAULT_SPEECH_LANGUAGE,
    DEFAULT_STT_MODEL_SIZE,
    DEFAULT_SYSTEM_PROMPT,
    DEFAULT_TIMEOUT_SECONDS,
    Settings,
    SettingsError,
    get_default_settings,
    load_settings,
    save_settings,
)


class TestConfigSettings(unittest.TestCase):
    """Tests for default settings, validation, persistence, and env overrides."""

    def test_get_default_settings(self) -> None:
        """Verify all required default v1 settings values."""
        settings = get_default_settings()
        self.assertEqual(settings.ai_provider, DEFAULT_AI_PROVIDER)
        self.assertEqual(settings.ai_provider, "mock")
        self.assertEqual(settings.ollama_model, DEFAULT_OLLAMA_MODEL)
        self.assertEqual(settings.ollama_model, "")
        self.assertEqual(settings.timeout_seconds, DEFAULT_TIMEOUT_SECONDS)
        self.assertEqual(settings.timeout_seconds, 60)
        self.assertEqual(settings.history_limit, DEFAULT_HISTORY_LIMIT)
        self.assertEqual(settings.history_limit, 20)
        self.assertEqual(settings.cloud_request_limit, DEFAULT_CLOUD_REQUEST_LIMIT)
        self.assertEqual(settings.cloud_request_limit, 1000)
        self.assertEqual(settings.system_prompt, DEFAULT_SYSTEM_PROMPT)
        self.assertIn("Quadris", settings.system_prompt)
        self.assertGreaterEqual(len(settings.allowed_folders), 1)
        self.assertEqual(set(settings.allowed_apps.keys()), {"Notepad", "Calculator", "Chrome"})
        self.assertEqual(settings.stt_model_size, DEFAULT_STT_MODEL_SIZE)
        self.assertEqual(settings.stt_model_size, "base")
        self.assertEqual(settings.speech_language, DEFAULT_SPEECH_LANGUAGE)
        self.assertEqual(settings.speech_language, "auto")
        self.assertEqual(settings.save_history_enabled, DEFAULT_SAVE_HISTORY_ENABLED)
        self.assertTrue(settings.save_history_enabled)
        self.assertEqual(settings.device_authorized, DEFAULT_DEVICE_AUTHORIZED)
        self.assertFalse(settings.device_authorized)

    def test_load_and_save_settings(self) -> None:
        """Verify settings round-trip save and load using JSON."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            config_file = Path(tmp_dir) / "settings.json"
            custom = Settings(
                ai_provider="mock",
                ollama_model="",
                timeout_seconds=45,
                history_limit=15,
                allowed_folders=[tmp_dir],
                save_history_enabled=False,
                device_authorized=True,
            )
            save_settings(custom, config_file)
            with patch.dict(os.environ, {}, clear=True):
                loaded = load_settings(config_file)

            self.assertEqual(loaded.timeout_seconds, 45)
            self.assertEqual(loaded.history_limit, 15)
            self.assertEqual(loaded.allowed_folders, [tmp_dir])
            self.assertFalse(loaded.save_history_enabled)
            self.assertTrue(loaded.device_authorized)

    def test_env_overrides_loaded_settings(self) -> None:
        """Verify environment variables override saved values."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            config_file = Path(tmp_dir) / "settings.json"
            config_file.write_text(json.dumps({"ai_provider": "mock"}), encoding="utf-8")
            with patch.dict(
                os.environ,
                {
                    "AI_PROVIDER": "cloud",
                    "OLLAMA_MODEL": "llama3.2:3b",
                    "QUADRIS_CLOUD_MODEL": "gemini-2.5-flash-lite",
                },
                clear=True,
            ):
                loaded = load_settings(config_file)

            self.assertEqual(loaded.ai_provider, "cloud")
            self.assertEqual(loaded.ollama_model, "llama3.2:3b")
            self.assertEqual(loaded.cloud_model, "gemini-2.5-flash-lite")

    def test_dotenv_loads_cloud_key_without_saving_secret_to_settings_json(self) -> None:
        """Verify local .env supplies env defaults while API keys are never persisted in settings.json."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp = Path(tmp_dir)
            cfg_file = tmp / "settings.json"
            dotenv_file = tmp / ".env"
            dotenv_file.write_text("QUADRIS_CLOUD_API_KEY=dummy-secret-env\n", encoding="utf-8")

            with patch.dict(os.environ, {}, clear=True):
                loaded = load_settings(cfg_file, dotenv_path=dotenv_file)
                self.assertEqual(os.environ.get("QUADRIS_CLOUD_API_KEY"), "dummy-secret-env")
                save_settings(loaded, cfg_file)

            saved_text = cfg_file.read_text(encoding="utf-8")
            self.assertNotIn("dummy-secret-env", saved_text)

    def test_default_data_config_path_loads_parent_root_dotenv(self) -> None:
        """Verify data/settings.json loads .env from the project directory beside data/."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            data_dir = root / "data"
            data_dir.mkdir()
            cfg_file = data_dir / "settings.json"
            (root / ".env").write_text("QUADRIS_AI_PROVIDER=cloud\n", encoding="utf-8")

            with patch.dict(os.environ, {}, clear=True):
                loaded = load_settings(cfg_file)
            self.assertEqual(loaded.ai_provider, "cloud")

    def test_invalid_settings_raise_readable_error(self) -> None:
        """Verify invalid timeout, history limit, or stt_model_size raises SettingsError."""
        with self.assertRaises(SettingsError):
            Settings(timeout_seconds=0)
        with self.assertRaises(SettingsError):
            Settings(history_limit=-5)
        with self.assertRaises(SettingsError):
            Settings(stt_model_size="")
        with self.assertRaises(SettingsError):
            Settings(speech_language="xx-BAD")
        with self.assertRaises(SettingsError):
            Settings(cloud_request_limit=0)
