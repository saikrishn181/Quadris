"""Unit tests for the mandatory Windows all-permissions onboarding gate."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from config.settings import REQUIRED_DESKTOP_PERMISSIONS, Settings, load_settings
from core.ai_connector import MockConnector
from core.brain import Brain
from database.database import initialize_database
from interface.dashboard import INDEX_HTML_PATH, QuadrisBridge, WEB_DIR, WINDOWS_SETTINGS_URIS
from interface.web_server import ALLOWED_BRIDGE_METHODS
from safety.action_log import ActionLog


class TestWindowsPermissionsGate(unittest.TestCase):
    """Tests ensuring Windows desktop builds block features until all permissions are accepted."""

    def _make_bridge(
        self,
        tmp_dir: str,
        *,
        require_perms: bool = True,
        authorized: bool = True,
    ) -> tuple[QuadrisBridge, Path, Path]:
        cfg_path = Path(tmp_dir) / "settings.json"
        db_path = Path(tmp_dir) / "quadris.db"
        initialize_database(db_path)
        settings = Settings(allowed_folders=[tmp_dir], device_authorized=authorized)
        action_log = ActionLog(db_path=db_path)
        brain = Brain(
            connector=MockConnector(),
            settings=settings,
            confirm_fn=lambda tool, args: False,
            action_logger=action_log.record,
            db_path=db_path,
        )
        bridge = QuadrisBridge(
            settings=settings,
            brain=brain,
            action_log=action_log,
            config_path=cfg_path,
            db_path=db_path,
            require_desktop_permissions=require_perms,
        )
        return bridge, cfg_path, db_path

    def test_settings_normalizes_and_resets_incomplete_acceptance(self) -> None:
        """Verify Settings refuses accepted=True when any required permission is False."""
        partial = {key: True for key in REQUIRED_DESKTOP_PERMISSIONS}
        partial["notifications"] = False
        cfg = Settings(desktop_permissions_accepted=True, desktop_permissions=partial)
        self.assertFalse(cfg.desktop_permissions_accepted)
        self.assertFalse(cfg.desktop_permissions["notifications"])

        full = {key: True for key in REQUIRED_DESKTOP_PERMISSIONS}
        cfg_ok = Settings(desktop_permissions_accepted=True, desktop_permissions=full)
        self.assertTrue(cfg_ok.desktop_permissions_accepted)

    def test_bridge_blocks_everything_until_all_permissions_accepted(self) -> None:
        """Verify chat, mic, routines, reminders, settings, and initial history stay gated."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            bridge, cfg_path, _ = self._make_bridge(tmp_dir, require_perms=True, authorized=True)

            initial = bridge.get_initial_state()
            self.assertTrue(initial["desktop_permissions_required"])
            self.assertFalse(initial["desktop_permissions_accepted"])
            self.assertEqual(initial["active_messages"], [])
            self.assertEqual(initial["action_log"], [])

            self.assertFalse(bridge.send_message("hello")["ok"])
            self.assertFalse(bridge.toggle_microphone()["ok"])
            self.assertFalse(bridge.save_routine("Morning", ["open notepad"])["ok"])
            self.assertFalse(bridge.add_reminder("Stand up", "2026-12-21T10:00")["ok"])
            self.assertFalse(bridge.get_settings()["ok"])
            self.assertIn("permissions", bridge.send_message("hello")["error"].lower())

            partial = {key: True for key in REQUIRED_DESKTOP_PERMISSIONS}
            partial["cursor_accessibility"] = False
            partial_res = bridge.accept_desktop_permissions(partial)
            self.assertFalse(partial_res["ok"])
            self.assertEqual(partial_res["missing"], ["cursor_accessibility"])
            self.assertFalse(bridge.are_desktop_permissions_accepted)

            all_yes = {key: True for key in REQUIRED_DESKTOP_PERMISSIONS}
            ok_res = bridge.accept_desktop_permissions(all_yes)
            self.assertTrue(ok_res["ok"])
            self.assertTrue(ok_res["accepted"])
            self.assertTrue(bridge.are_desktop_permissions_accepted)

            reloaded = load_settings(cfg_path)
            self.assertTrue(reloaded.desktop_permissions_accepted)
            self.assertTrue(all(reloaded.desktop_permissions.values()))
            self.assertTrue(bridge.get_settings()["desktop_permissions_accepted"])

    def test_windows_settings_uri_allowlist_and_ui_assets(self) -> None:
        """Verify Settings URIs stay allowlisted, RPCs are exposed, and UI modal exists."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            bridge, _, _ = self._make_bridge(tmp_dir)
            bad = bridge.open_windows_permission_settings("cmd.exe")
            self.assertFalse(bad["ok"])
            for uri in WINDOWS_SETTINGS_URIS.values():
                self.assertTrue(uri.startswith("ms-settings:"))

            with patch("interface.dashboard.sys.platform", "win32"), patch(
                "interface.dashboard.os.startfile", create=True
            ) as mock_start:
                res = bridge.open_windows_permission_settings("microphone")
            self.assertTrue(res["ok"])
            mock_start.assert_called_once_with("ms-settings:privacy-microphone")

        self.assertIn("get_desktop_permissions_status", ALLOWED_BRIDGE_METHODS)
        self.assertIn("accept_desktop_permissions", ALLOWED_BRIDGE_METHODS)
        self.assertIn("open_windows_permission_settings", ALLOWED_BRIDGE_METHODS)

        html_text = INDEX_HTML_PATH.read_text(encoding="utf-8")
        css_text = (WEB_DIR / "styles.css").read_text(encoding="utf-8")
        js_text = (WEB_DIR / "app.js").read_text(encoding="utf-8")
        for token in (
            "win-perm-gate",
            "win-perm-list",
            "win-perm-accept-all-btn",
            "win-perm-continue-btn",
            "windows-control-section",
            "windows-control-status",
            "win-review-perms-btn",
        ):
            self.assertIn(token, html_text)
        self.assertIn(".win-perm-gate", css_text)
        for key in REQUIRED_DESKTOP_PERMISSIONS:
            self.assertIn(key, js_text)
