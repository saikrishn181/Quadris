from __future__ import annotations

from http import HTTPStatus
from http.server import BaseHTTPRequestHandler
import json
import os
from pathlib import Path
import re
import sys
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from computer.web import (
    build_email_draft_url,
    build_search_url,
    normalize_website_url,
    resolve_mobile_app_target,
)
from config.settings import DEFAULT_CLOUD_MODEL, Settings, SettingsError, get_cloud_api_key
from core.ai_connector import CloudConnector, ConnectorError, create_connector
from core.brain import Brain
from core.tools import get_tool_spec, match_rule_command
from interface.settings import parse_allowed_apps_text, test_model_connection
from safety.permissions import verify_access_password

MAX_BODY_BYTES = 131_072
VERCEL_ALLOWED_METHODS = frozenset({"unlock_app", "test_connection", "send_message"})

VERCEL_TOOLS: list[dict[str, Any]] = [
    item
    for item in (
        get_tool_spec("open_website"),
        get_tool_spec("web_search"),
        get_tool_spec("draft_email"),
        get_tool_spec("create_note"),
    )
    if item is not None
] + [
    {
        "name": "open_mobile_app",
        "description": "Open an approved mobile/web app link or phone action (such as YouTube, WhatsApp, Instagram, Maps, Phone, SMS, Spotify) in the browser.",
        "parameters": {
            "name": {"type": "string", "required": True},
        },
        "needs_confirmation": False,
    }
]


def _parse_mobile_apps_setting(raw_text: Any) -> dict[str, str]:
    if not isinstance(raw_text, str) or not raw_text.strip():
        return {}
    try:
        return parse_allowed_apps_text(raw_text)
    except SettingsError:
        return {}


def _build_runtime_settings(payload: dict[str, Any] | None) -> Settings:
    raw = payload if isinstance(payload, dict) else {}
    provider = str(raw.get("ai_provider") or ("cloud" if get_cloud_api_key() else "mock")).strip().lower()
    if provider == "ollama":
        provider = "cloud" if get_cloud_api_key() else "mock"
    cloud_model = str(raw.get("cloud_model") or DEFAULT_CLOUD_MODEL).strip() or DEFAULT_CLOUD_MODEL
    try:
        history_limit = max(1, int(raw.get("history_limit") or 20))
    except (TypeError, ValueError):
        history_limit = 20
    return Settings(
        ai_provider=provider,
        cloud_model=cloud_model,
        history_limit=history_limit,
        save_history_enabled=False,
        device_authorized=True,
    )


def _extract_mobile_open_target(text: str, custom_apps: dict[str, str]) -> tuple[str, str] | None:
    cleaned = text.strip()
    cleaned = re.sub(
        r"^(?:hey\s+quadris|ok(?:ay)?\s+quadris|quadris|please|can\s+you|could\s+you)\b[\s,:-]*",
        "",
        cleaned,
        flags=re.IGNORECASE,
    ).strip()
    cleaned = re.sub(r"(?:\s+(?:please|for\s+me))+[.!?]*$", "", cleaned, flags=re.IGNORECASE).strip()
    match = re.fullmatch(r"(?:open|launch|start)(?:\s+up)?\s+(.+?)[.!?]*", cleaned, re.IGNORECASE)
    if not match:
        return None
    raw_target = match.group(1).strip()
    resolved = resolve_mobile_app_target(raw_target, custom_apps=custom_apps)
    if resolved is None:
        return None
    return raw_target, resolved


def handle_vercel_rpc(method: str, args: list[Any]) -> tuple[HTTPStatus, dict[str, Any]]:
    if method not in VERCEL_ALLOWED_METHODS:
        return HTTPStatus.FORBIDDEN, {"ok": False, "error": f"Method '{method}' is not allowed."}

    if method == "unlock_app":
        password = str(args[0]) if args else ""
        if not verify_access_password(password):
            return HTTPStatus.OK, {"ok": True, "result": {"ok": False, "message": "Incorrect password."}}
        return HTTPStatus.OK, {"ok": True, "result": {"ok": True, "unlocked": True}}

    if method == "test_connection":
        payload = args[0] if args and isinstance(args[0], dict) else {}
        session_key = str(payload.get("session_api_key") or "").strip()
        old_key = os.environ.get("QUADRIS_CLOUD_API_KEY")
        if session_key:
            os.environ["QUADRIS_CLOUD_API_KEY"] = session_key
        try:
            draft = _build_runtime_settings(payload)
            ok, message = test_model_connection(draft)
            return HTTPStatus.OK, {"ok": True, "result": {"ok": ok, "message": message}}
        finally:
            if session_key:
                if old_key is None:
                    os.environ.pop("QUADRIS_CLOUD_API_KEY", None)
                else:
                    os.environ["QUADRIS_CLOUD_API_KEY"] = old_key

    text = str(args[0] if len(args) > 0 else "").strip()
    history = args[1] if len(args) > 1 and isinstance(args[1], list) else []
    settings_payload = args[2] if len(args) > 2 and isinstance(args[2], dict) else {}

    if not text:
        return HTTPStatus.OK, {"ok": True, "result": {"ok": False, "error": "Enter a message first."}}

    session_key = str(settings_payload.get("session_api_key") or "").strip()
    old_key = os.environ.get("QUADRIS_CLOUD_API_KEY")
    if session_key:
        os.environ["QUADRIS_CLOUD_API_KEY"] = session_key

    try:
        settings = _build_runtime_settings(settings_payload)
        custom_apps = _parse_mobile_apps_setting(settings_payload.get("allowed_mobile_apps_text"))
        action_urls: list[str] = []
        tool_events: list[dict[str, str]] = []
        created_notes: list[dict[str, str]] = []

        mobile_match = _extract_mobile_open_target(text, custom_apps)
        rule_req = match_rule_command(text, settings)

        if rule_req is not None and rule_req.name == "scan_device_programs":
            msg = (
                "Web browsers cannot list private apps installed on mobile phones. "
                "Use the Devices button for browser hardware checks, or run python main.py on Windows to scan installed PC programs."
            )
            tool_events.append({"tool": "scan_device_programs", "status": "blocked", "detail": msg})
            return HTTPStatus.OK, {
                "ok": True,
                "result": {
                    "ok": True,
                    "reply": msg,
                    "action_urls": [],
                    "tool_events": tool_events,
                    "created_notes": [],
                    "usage": None,
                },
            }

        if rule_req is not None and rule_req.name == "draft_email":
            try:
                draft_url = build_email_draft_url(
                    to=str(rule_req.arguments.get("to", "")),
                    subject=str(rule_req.arguments.get("subject", "Draft")),
                    body=str(rule_req.arguments.get("body", "")),
                    provider=str(rule_req.arguments.get("provider", "gmail")),
                )
            except ValueError as exc:
                return HTTPStatus.OK, {"ok": True, "result": {"ok": False, "error": str(exc)}}
            action_urls.append(draft_url)
            tool_events.append({"tool": "draft_email", "status": "ok", "detail": f"Prepared email draft ({draft_url})"})
            return HTTPStatus.OK, {
                "ok": True,
                "result": {
                    "ok": True,
                    "reply": "Opened pre-filled email draft in Gmail.",
                    "action_urls": action_urls,
                    "tool_events": tool_events,
                    "created_notes": [],
                    "usage": None,
                },
            }

        if rule_req is not None and rule_req.name == "create_note":
            note_title = str(rule_req.arguments.get("title", "Quadris Note"))
            note_content = str(rule_req.arguments.get("content", ""))
            created_notes.append({"title": note_title, "content": note_content})
            tool_events.append({"tool": "create_note", "status": "ok", "detail": f"Prepared note '{note_title}'"})
            return HTTPStatus.OK, {
                "ok": True,
                "result": {
                    "ok": True,
                    "reply": f"Created note '{note_title}':\n\n{note_content}",
                    "action_urls": [],
                    "tool_events": tool_events,
                    "created_notes": created_notes,
                    "usage": None,
                },
            }

        if mobile_match is not None and (rule_req is None or rule_req.name == "open_application"):
            app_label, target_url = mobile_match
            action_urls.append(target_url)
            tool_events.append({"tool": "open_mobile_app", "status": "ok", "detail": f"Opened {app_label} ({target_url})"})
            return HTTPStatus.OK, {
                "ok": True,
                "result": {
                    "ok": True,
                    "reply": f"Opening {app_label} ({target_url}).",
                    "action_urls": action_urls,
                    "tool_events": tool_events,
                    "usage": None,
                },
            }

        if rule_req is not None and rule_req.name in {"open_application", "search_files", "create_folder"}:
            msg = "Local Windows files and desktop apps are only available when running python main.py on your PC."
            tool_events.append({"tool": rule_req.name, "status": "blocked", "detail": msg})
            return HTTPStatus.OK, {
                "ok": True,
                "result": {
                    "ok": True,
                    "reply": msg,
                    "action_urls": [],
                    "tool_events": tool_events,
                    "usage": None,
                },
            }

        def execute_vercel_tool(tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
            if tool_name == "open_website":
                try:
                    url = normalize_website_url(str(arguments.get("url", "")))
                except ValueError as exc:
                    return {"ok": False, "error": str(exc)}
                action_urls.append(url)
                tool_events.append({"tool": "open_website", "status": "ok", "detail": f"Opened {url}"})
                return {"ok": True, "url": url, "message": f"Opened {url} in browser."}

            if tool_name == "web_search":
                try:
                    url = build_search_url(str(arguments.get("query", "")))
                except ValueError as exc:
                    return {"ok": False, "error": str(exc)}
                action_urls.append(url)
                tool_events.append({"tool": "web_search", "status": "ok", "detail": f"Searched: {arguments.get('query', '')}"})
                return {"ok": True, "url": url, "message": f"Opened web search {url}."}

            if tool_name == "open_mobile_app":
                app_name = str(arguments.get("name", "")).strip()
                resolved = resolve_mobile_app_target(app_name, custom_apps=custom_apps)
                if resolved is None:
                    detail = f"No deep link configured for mobile app '{app_name}'."
                    tool_events.append({"tool": "open_mobile_app", "status": "blocked", "detail": detail})
                    return {"ok": False, "error": detail}
                action_urls.append(resolved)
                tool_events.append({"tool": "open_mobile_app", "status": "ok", "detail": f"Opened {app_name} ({resolved})"})
                return {"ok": True, "url": resolved, "message": f"Opening {app_name} ({resolved})."}

            if tool_name == "draft_email":
                try:
                    url = build_email_draft_url(
                        to=str(arguments.get("to", "")),
                        subject=str(arguments.get("subject", "Draft")),
                        body=str(arguments.get("body", "")),
                        provider=str(arguments.get("provider", "gmail")),
                    )
                except ValueError as exc:
                    return {"ok": False, "error": str(exc)}
                action_urls.append(url)
                tool_events.append({"tool": "draft_email", "status": "ok", "detail": f"Opened email draft ({url})"})
                return {"ok": True, "url": url, "message": "Opened email draft."}

            if tool_name == "create_note":
                note_title = str(arguments.get("title", "Quadris Note")).strip() or "Quadris Note"
                note_content = str(arguments.get("content", "")).strip()
                if not note_content:
                    return {"ok": False, "error": "Note content cannot be empty."}
                created_notes.append({"title": note_title, "content": note_content})
                tool_events.append({"tool": "create_note", "status": "ok", "detail": f"Created note '{note_title}'"})
                return {
                    "ok": True,
                    "title": note_title,
                    "content": note_content,
                    "message": f"Created note '{note_title}': {note_content}",
                }

            detail = f"Tool '{tool_name}' is not available in cloud web mode."
            tool_events.append({"tool": tool_name, "status": "blocked", "detail": detail})
            return {"ok": False, "error": detail}

        try:
            connector = create_connector(settings)
        except ConnectorError as exc:
            return HTTPStatus.OK, {"ok": True, "result": {"ok": False, "error": str(exc)}}

        brain = Brain(
            connector=connector,
            settings=settings,
            tools=VERCEL_TOOLS,
            safety_checker=lambda name, args_dict, cfg: (
                (True, "Allowed web/mobile tool.")
                if name in {"open_website", "web_search", "open_mobile_app", "draft_email", "create_note"}
                else (False, f"Tool '{name}' requires desktop mode.")
            ),
            confirm_fn=lambda name, args_dict: name == "create_note",
            tool_executor=execute_vercel_tool,
        )
        safe_history = [
            {"role": str(item.get("role", "user")), "content": str(item.get("content", ""))}
            for item in history[-settings.history_limit :]
            if isinstance(item, dict) and item.get("role") in {"user", "assistant"}
        ]
        brain._history = safe_history

        reply = brain.ask(text)
        if not reply.ok:
            return HTTPStatus.OK, {"ok": True, "result": {"ok": False, "error": reply.text}}

        usage = brain.cloud_usage_stats if isinstance(connector, CloudConnector) else None
        return HTTPStatus.OK, {
            "ok": True,
            "result": {
                "ok": True,
                "reply": reply.text,
                "action_urls": action_urls,
                "tool_events": tool_events,
                "created_notes": created_notes,
                "usage": usage,
            },
        }
    finally:
        if session_key:
            if old_key is None:
                os.environ.pop("QUADRIS_CLOUD_API_KEY", None)
            else:
                os.environ["QUADRIS_CLOUD_API_KEY"] = old_key


class handler(BaseHTTPRequestHandler):
    """Vercel serverless JSON-RPC handler for Quadris web and mobile requests."""

    def _send_json(self, status: HTTPStatus, payload: dict[str, Any]) -> None:
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def do_POST(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Invalid Content-Length."})
            return

        if length <= 0 or length > MAX_BODY_BYTES:
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Missing or oversized request body."})
            return

        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": f"Invalid JSON: {exc}"})
            return

        if not isinstance(body, dict):
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Payload must be a JSON object."})
            return

        method = str(body.get("method", "")).strip()
        args = body.get("args", [])
        if not isinstance(args, list):
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "'args' must be an array."})
            return

        status, payload = handle_vercel_rpc(method, args)
        self._send_json(status, payload)
