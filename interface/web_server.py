"""Localhost HTTP + SSE server exposing QuadrisBridge to standard web browsers."""

from __future__ import annotations

from functools import partial
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import queue
import re
import socket
import threading
from typing import Any
from urllib.parse import urlsplit

from api.download import resolve_latest_apk_download_url
from interface.dashboard import QuadrisBridge, WEB_DIR

ALLOWED_BRIDGE_METHODS = frozenset(
    {
        "get_initial_state",
        "unlock_app",
        "lock_app",
        "resolve_confirmation",
        "send_message",
        "toggle_microphone",
        "stop_all",
        "set_save_history",
        "get_saved_history",
        "list_chats",
        "create_new_chat",
        "switch_chat",
        "rename_chat",
        "delete_chat",
        "get_memories",
        "delete_memory",
        "rewind_chat_from_message",
        "request_delete_history",
        "get_settings",
        "reset_cloud_usage",
        "test_connection",
        "save_settings_form",
        "sync_with_cloud",
        "list_routines",
        "save_routine",
        "delete_routine",
        "list_reminders",
        "add_reminder",
        "complete_reminder",
        "delete_reminder",
        "get_desktop_permissions_status",
        "accept_desktop_permissions",
        "open_windows_permission_settings",
        "get_windows_control_status",
        "run_windows_cursor_test",
        "start_floating_bar",
        "stop_floating_bar",
        "resize_floating_bar",
        "move_floating_bar",
        "show_main_window",
        "set_windows_wake_word",
        "run_windows_task",
        "show_notification",
        "get_windows_startup_status",
        "set_windows_startup",
        "hide_main_window",
        "get_daily_brief",
        "explain_current_context",
        "get_macro_recording_status",
        "preview_organize_folder",
    }
)

MAX_API_BODY_BYTES = 65_536
_LOOPBACK_ORIGIN_RE = re.compile(r"^https?://(?:localhost|127\.0\.0\.1|\[::1\])(?::\d{1,5})?$", re.IGNORECASE)


class EventBroadcaster:
    """Thread-safe fan-out queue list for Server-Sent Events (SSE)."""

    def __init__(self) -> None:
        """Initialize empty subscriber registry."""
        self._lock = threading.Lock()
        self._subscribers: list[queue.Queue[dict[str, Any]]] = []

    def subscribe(self) -> queue.Queue[dict[str, Any]]:
        """Register a new browser SSE client queue."""
        sub: queue.Queue[dict[str, Any]] = queue.Queue(maxsize=200)
        with self._lock:
            self._subscribers.append(sub)
        return sub

    def unsubscribe(self, sub: queue.Queue[dict[str, Any]]) -> None:
        """Remove a disconnected browser SSE client queue."""
        with self._lock:
            self._subscribers = [item for item in self._subscribers if item is not sub]

    def publish(self, event: dict[str, Any]) -> None:
        """Broadcast a bridge event to all active SSE subscribers."""
        with self._lock:
            targets = list(self._subscribers)
        for sub in targets:
            try:
                sub.put_nowait(event)
            except queue.Full:
                try:
                    sub.get_nowait()
                    sub.put_nowait(event)
                except Exception:
                    pass


def _resolve_static_asset(web_root: Path, request_path: str) -> Path | None:
    """Resolve a static UI asset path strictly within web_root."""
    clean_path = urlsplit(request_path).path
    if clean_path in {"", "/"}:
        relative = "index.html"
    elif clean_path == "/download":
        relative = "download.html"
    else:
        relative = clean_path.lstrip("/")
    if "\x00" in relative:
        return None
    root_resolved = web_root.resolve()
    candidate = (root_resolved / relative).resolve()
    if not candidate.is_relative_to(root_resolved) or not candidate.is_file():
        return None
    return candidate


class _QuadrisWebHandler(BaseHTTPRequestHandler):
    """HTTP handler serving Quadris static HUD assets, SSE events, and JSON RPC calls."""

    server_version = "QuadrisWeb/1.0"

    def __init__(
        self,
        *args: Any,
        bridge: QuadrisBridge,
        broadcaster: EventBroadcaster,
        web_dir: Path,
        **kwargs: Any,
    ) -> None:
        self._bridge = bridge
        self._broadcaster = broadcaster
        self._web_dir = web_dir
        super().__init__(*args, **kwargs)

    def log_message(self, format: str, *args: Any) -> None:
        """Suppress noisy default HTTP access logs during normal operation."""
        return

    def _send_cors_headers(self) -> None:
        """Allow cross-port calls strictly from local loopback origins (e.g., 8080/8090 -> 8091)."""
        origin = str(self.headers.get("Origin", "")).strip()
        if origin and _LOOPBACK_ORIGIN_RE.fullmatch(origin):
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Access-Control-Allow-Private-Network", "true")
            self.send_header("Vary", "Origin")

    def do_OPTIONS(self) -> None:
        """Handle CORS preflight checks for local loopback origins."""
        self.send_response(HTTPStatus.NO_CONTENT)
        self._send_cors_headers()
        self.end_headers()

    def do_HEAD(self) -> None:
        """Handle HEAD checks cleanly for /api/download and static pages."""
        path = urlsplit(self.path).path
        if path == "/api/download":
            dl_url = resolve_latest_apk_download_url()
            self.send_response(HTTPStatus.FOUND)
            self.send_header("Location", dl_url)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        asset = _resolve_static_asset(self._web_dir, self.path)
        if asset is None:
            self.send_response(HTTPStatus.NOT_FOUND)
            self.end_headers()
            return
        content_type, _ = mimetypes.guess_type(str(asset))
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", f"{content_type or 'application/octet-stream'}; charset=utf-8")
        self.send_header("Content-Length", str(asset.stat().st_size))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def _send_json(self, status: HTTPStatus, payload: dict[str, Any]) -> None:
        """Write a JSON response with no-store cache headers."""
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self._send_cors_headers()
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:
        """Serve /api/ping, /api/events SSE stream, or static files inside web_dir."""
        path = urlsplit(self.path).path

        if path == "/api/ping":
            self._send_json(HTTPStatus.OK, {"ok": True, "mode": "python_web"})
            return

        if path == "/api/download":
            dl_url = resolve_latest_apk_download_url()
            self.send_response(HTTPStatus.FOUND)
            self.send_header("Location", dl_url)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return

        if path == "/api/events":
            self._serve_sse()
            return

        asset = _resolve_static_asset(self._web_dir, self.path)
        if asset is None:
            self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Not found."})
            return

        content_type, _ = mimetypes.guess_type(str(asset))
        try:
            data = asset.read_bytes()
        except OSError as exc:
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": str(exc)})
            return

        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", f"{content_type or 'application/octet-stream'}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _serve_sse(self) -> None:
        """Stream JSON events from QuadrisBridge to the connected browser tab."""
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self._send_cors_headers()
        self.end_headers()

        sub = self._broadcaster.subscribe()
        try:
            self.wfile.write(b": connected\n\n")
            self.wfile.flush()
            while True:
                try:
                    event = sub.get(timeout=15.0)
                    line = f"data: {json.dumps(event)}\n\n".encode("utf-8")
                except queue.Empty:
                    line = b": keepalive\n\n"
                self.wfile.write(line)
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        finally:
            self._broadcaster.unsubscribe(sub)

    def do_POST(self) -> None:
        """Handle allowlisted bridge method calls via POST /api/call."""
        path = urlsplit(self.path).path
        if path != "/api/call":
            self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Not found."})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Invalid Content-Length."})
            return

        if length <= 0 or length > MAX_API_BODY_BYTES:
            self._send_json(
                HTTPStatus.BAD_REQUEST,
                {"ok": False, "error": "Request body missing or too large."},
            )
            return

        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": f"Invalid JSON: {exc}"})
            return

        if not isinstance(body, dict):
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Payload must be a JSON object."})
            return

        method_name = str(body.get("method", "")).strip()
        if method_name not in ALLOWED_BRIDGE_METHODS:
            self._send_json(
                HTTPStatus.FORBIDDEN,
                {"ok": False, "error": f"Bridge method '{method_name}' is not allowed."},
            )
            return

        args = body.get("args", [])
        if not isinstance(args, list):
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "'args' must be a JSON array."})
            return

        method = getattr(self._bridge, method_name, None)
        if not callable(method):
            self._send_json(
                HTTPStatus.NOT_FOUND,
                {"ok": False, "error": f"Bridge method '{method_name}' not available."},
            )
            return

        try:
            result = method(*args)
        except TypeError as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": f"Invalid arguments: {exc}"})
            return
        except Exception as exc:
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": str(exc)})
            return

        self._send_json(HTTPStatus.OK, {"ok": True, "result": result})


class _ReusableThreadingHTTPServer(ThreadingHTTPServer):
    """Threading HTTP server with instant port reuse and daemon SSE worker threads."""

    allow_reuse_address = True
    daemon_threads = True


class _ReusableIPv6HTTPServer(_ReusableThreadingHTTPServer):
    """IPv6 loopback companion HTTP server sharing the same QuadrisBridge handler."""

    address_family = socket.AF_INET6


def create_web_server(
    bridge: QuadrisBridge,
    host: str = "127.0.0.1",
    port: int = 8090,
    web_dir: Path = WEB_DIR,
) -> tuple[ThreadingHTTPServer, EventBroadcaster]:
    """Wire QuadrisBridge to a ThreadingHTTPServer and return (server, broadcaster)."""
    broadcaster = EventBroadcaster()
    bridge.set_emit_override(broadcaster.publish)
    bridge.set_web_mode(True)

    handler_cls = partial(
        _QuadrisWebHandler,
        bridge=bridge,
        broadcaster=broadcaster,
        web_dir=Path(web_dir),
    )
    server = _ReusableThreadingHTTPServer((host, port), handler_cls)
    return server, broadcaster


def launch_web_server(
    bridge: QuadrisBridge,
    host: str = "127.0.0.1",
    port: int = 8090,
    web_dir: Path = WEB_DIR,
) -> int:
    """Start the local Quadris Python web backend (IPv4 + optional IPv6 loopback) until interrupted."""
    server, _ = create_web_server(bridge=bridge, host=host, port=port, web_dir=web_dir)
    actual_host, actual_port = server.server_address[:2]

    ipv6_server: _ReusableIPv6HTTPServer | None = None
    if host in {"127.0.0.1", "localhost"} and socket.has_ipv6:
        try:
            ipv6_server = _ReusableIPv6HTTPServer(("::1", actual_port), server.RequestHandlerClass)
            threading.Thread(target=ipv6_server.serve_forever, daemon=True).start()
        except OSError:
            ipv6_server = None

    print(f"Quadris Web Mode running at http://{actual_host}:{actual_port} (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        bridge.stop_all()
        server.server_close()
        if ipv6_server is not None:
            ipv6_server.shutdown()
            ipv6_server.server_close()
    return 0
