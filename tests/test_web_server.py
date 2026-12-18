"""Unit tests for interface/web_server.py (localhost HTTP + SSE web mode)."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

from config.settings import Settings
from core.ai_connector import MockConnector
from core.brain import Brain
from interface.dashboard import QuadrisBridge
from interface.web_server import create_web_server
from safety.action_log import ActionLog


class TestWebServer(unittest.TestCase):
    """Tests for Python web server mode serving UI assets, /api/ping, /api/call, and SSE."""

    def test_ping_static_allowlisted_rpc_and_blocked_paths(self) -> None:
        """Verify /api/ping, index.html, /api/call, and blocked non-allowlisted methods."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "quadris.db"
            settings = Settings(allowed_folders=[tmp_dir], device_authorized=True)
            bridge = QuadrisBridge(
                settings=settings,
                brain=Brain(connector=MockConnector(), settings=settings, db_path=db_path),
                action_log=ActionLog(db_path=db_path),
                db_path=db_path,
            )
            server, broadcaster = create_web_server(bridge, host="127.0.0.1", port=0)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            port = server.server_address[1]
            base_url = f"http://127.0.0.1:{port}"

            try:
                with urllib.request.urlopen(f"{base_url}/api/ping", timeout=3) as resp:
                    ping = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(ping["ok"])
                self.assertEqual(ping["mode"], "python_web")

                cors_req = urllib.request.Request(
                    f"{base_url}/api/ping",
                    headers={"Origin": "http://localhost:8090"},
                    method="GET",
                )
                with urllib.request.urlopen(cors_req, timeout=3) as cors_resp:
                    self.assertEqual(
                        cors_resp.headers.get("Access-Control-Allow-Origin"),
                        "http://localhost:8090",
                    )
                    self.assertEqual(
                        cors_resp.headers.get("Access-Control-Allow-Private-Network"),
                        "true",
                    )

                evil_req = urllib.request.Request(
                    f"{base_url}/api/ping",
                    headers={"Origin": "https://evil.example"},
                    method="GET",
                )
                with urllib.request.urlopen(evil_req, timeout=3) as evil_resp:
                    self.assertIsNone(evil_resp.headers.get("Access-Control-Allow-Origin"))

                with urllib.request.urlopen(f"{base_url}/", timeout=3) as resp:
                    html = resp.read().decode("utf-8")
                self.assertIn("Quadris", html)

                with urllib.request.urlopen(f"{base_url}/download", timeout=3) as resp:
                    dl_html = resp.read().decode("utf-8")
                self.assertIn("download-apk-btn", dl_html)
                self.assertIn('href="/api/download"', dl_html)

                from unittest.mock import patch

                class _NoRedirect(urllib.request.HTTPRedirectHandler):
                    def redirect_request(self, req, fp, code, msg, headers, newurl):
                        return None

                opener = urllib.request.build_opener(_NoRedirect)
                with patch(
                    "interface.web_server.resolve_latest_apk_download_url",
                    return_value="https://github.com/saikrishn181/Quadris/releases/download/latest/Quadris-latest.apk",
                ):
                    with self.assertRaises(urllib.error.HTTPError) as redir:
                        opener.open(f"{base_url}/api/download", timeout=3)
                self.assertEqual(redir.exception.code, 302)
                self.assertEqual(
                    redir.exception.headers.get("Location"),
                    "https://github.com/saikrishn181/Quadris/releases/download/latest/Quadris-latest.apk",
                )
                redir.exception.close()

                req = urllib.request.Request(
                    f"{base_url}/api/call",
                    data=json.dumps({"method": "get_initial_state", "args": []}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=3) as resp:
                    rpc_res = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(rpc_res["ok"])
                self.assertTrue(rpc_res["result"]["unlocked"])

                reset_req = urllib.request.Request(
                    f"{base_url}/api/call",
                    data=json.dumps({"method": "reset_cloud_usage", "args": []}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(reset_req, timeout=3) as resp:
                    reset_res = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(reset_res["ok"])
                self.assertEqual(reset_res["result"]["usage_limits"]["cloud"]["remaining_pct"], 100.0)

                bad_req = urllib.request.Request(
                    f"{base_url}/api/call",
                    data=json.dumps({"method": "__class__", "args": []}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with self.assertRaises(urllib.error.HTTPError) as forbidden:
                    urllib.request.urlopen(bad_req, timeout=3)
                self.assertEqual(forbidden.exception.code, 403)
                forbidden.exception.close()

                with self.assertRaises(urllib.error.HTTPError) as traversal:
                    urllib.request.urlopen(f"{base_url}/../main.py", timeout=3)
                self.assertEqual(traversal.exception.code, 404)
                traversal.exception.close()

                sub = broadcaster.subscribe()
                bridge.stop_all()
                seen: list[dict[str, object]] = []
                while not sub.empty():
                    seen.append(sub.get_nowait())
                self.assertTrue(any(evt.get("type") == "status" for evt in seen))
                broadcaster.unsubscribe(sub)
            finally:
                server.shutdown()
                server.server_close()
