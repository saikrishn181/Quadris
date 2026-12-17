"""Approved v1 tools, rule-based command matching, and safety-gated execution."""

from __future__ import annotations

from collections.abc import Callable
import re
from typing import Any

from computer.apps import open_application
from computer.files import create_folder, search_files
from computer.web import (
    build_site_search_url,
    normalize_website_url,
    open_website,
    resolve_website_shortcut,
    web_search,
)
from config.settings import Settings
from core.ai_connector import ToolRequest
from safety.action_log import ActionLog, record_action
from safety.permissions import (
    requires_confirmation,
    resolve_allowed_app_name,
    validate_tool_request,
)
from vision.webcam import WebcamController, WebcamError

MAX_SEARCH_RESULTS = 20

ToolHandler = Callable[[dict[str, Any], Settings], dict[str, Any]]
ConfirmationFn = Callable[[str, dict[str, Any]], bool]
ActionLogger = Callable[[str, dict[str, Any], bool, str, str], Any]

_APPROVED_TOOLS: list[dict[str, Any]] = [
    {
        "name": "open_application",
        "description": "Open an approved application by name from settings (e.g., Notepad, Calculator, Chrome).",
        "parameters": {
            "name": {"type": "string", "required": True},
        },
        "needs_confirmation": False,
    },
    {
        "name": "search_files",
        "description": "Search for files inside allowed folders (maximum 20 results).",
        "parameters": {
            "query": {"type": "string", "required": True},
        },
        "needs_confirmation": False,
    },
    {
        "name": "create_folder",
        "description": "Create a folder inside an allowed folder (requires user confirmation).",
        "parameters": {
            "path": {"type": "string", "required": True},
        },
        "needs_confirmation": True,
    },
    {
        "name": "open_website",
        "description": "Open an approved http/https website URL, domain, or site name in the default browser.",
        "parameters": {
            "url": {"type": "string", "required": True},
        },
        "needs_confirmation": False,
    },
    {
        "name": "web_search",
        "description": "Open a web search query in the user's default browser.",
        "parameters": {
            "query": {"type": "string", "required": True},
        },
        "needs_confirmation": False,
    },
    {
        "name": "describe_webcam_expression",
        "description": "Capture one RAM frame from the webcam (with user permission, nothing recorded) and describe visible facial expressions only.",
        "parameters": {},
        "needs_confirmation": True,
    },
]


def get_approved_tools() -> list[dict[str, Any]]:
    """Return metadata for all tools the AI model is allowed to request."""
    return [dict(tool) for tool in _APPROVED_TOOLS]


def get_tool_spec(tool_name: str) -> dict[str, Any] | None:
    """Look up the specification for a single approved tool."""
    for tool in _APPROVED_TOOLS:
        if tool["name"] == tool_name:
            return dict(tool)
    return None


def _run_webcam_expression(settings: Settings) -> dict[str, Any]:
    """Capture one RAM frame via WebcamController and describe visible expression only."""
    controller = WebcamController(model_path=settings.face_landmarker_model_path)
    try:
        obs = controller.capture_once_and_describe()
    except WebcamError as exc:
        return {"ok": False, "error": str(exc)}
    return {
        "ok": True,
        "face_count": obs.face_count,
        "cues": obs.cues,
        "message": obs.description,
    }


def get_default_handlers() -> dict[str, ToolHandler]:
    """Return default v1 + approved webcam tool handlers."""
    return {
        "open_application": lambda args, cfg: open_application(args["name"], settings=cfg),
        "open_website": lambda args, cfg: open_website(args["url"]),
        "search_files": lambda args, cfg: search_files(
            args["query"], cfg.allowed_folders, max_results=MAX_SEARCH_RESULTS
        ),
        "create_folder": lambda args, cfg: create_folder(args["path"], settings=cfg),
        "web_search": lambda args, cfg: web_search(args["query"]),
        "describe_webcam_expression": lambda args, cfg: _run_webcam_expression(cfg),
    }


_POLITE_PREFIX_RE = re.compile(
    r"^(?:hey\s+quadris|ok(?:ay)?\s+quadris|quadris|please|can\s+you|could\s+you|would\s+you|will\s+you|kindly|go\s+ahead\s+and)\b[\s,:-]*",
    re.IGNORECASE,
)

_APP_ALIASES: dict[str, str] = {
    "calc": "calculator",
    "ms calculator": "calculator",
    "windows calculator": "calculator",
    "google chrome": "chrome",
    "chrome browser": "chrome",
    "browser": "chrome",
    "vscode": "vs code",
    "visual studio code": "vs code",
    "ms edge": "microsoft edge",
}


def _strip_polite_wrappers(text: str) -> str:
    """Strip conversational prefixes and trailing polite fillers from direct commands."""
    cleaned = text.strip()
    while cleaned:
        updated = _POLITE_PREFIX_RE.sub("", cleaned, count=1).strip()
        if updated == cleaned:
            break
        cleaned = updated
    cleaned = re.sub(r"(?:\s+(?:please|for\s+me))+[.!?]*$", "", cleaned, flags=re.IGNORECASE).strip()
    return cleaned


def _match_allowed_app(raw_target: str, allowed_apps: dict[str, str]) -> str | None:
    """Match an app name or safe alias against settings.allowed_apps."""
    candidate = raw_target.strip().strip("\"'")
    if candidate.lower().endswith(" app"):
        candidate = candidate[:-4].strip()

    direct = resolve_allowed_app_name(candidate, allowed_apps)
    if direct is not None:
        return direct

    alias_target = _APP_ALIASES.get(candidate.lower())
    if alias_target is not None:
        return resolve_allowed_app_name(alias_target, allowed_apps)
    return None


def _match_website_target(raw_target: str) -> str | None:
    """Return a normalized http/https URL if raw_target names a website or domain."""
    candidate = raw_target.strip().strip("\"'")
    if re.match(r"^the\s+", candidate, re.IGNORECASE):
        candidate = candidate[4:].strip()
    candidate = re.sub(r"\s+(?:website|site|page)$", "", candidate, flags=re.IGNORECASE).strip()
    if not candidate:
        return None

    shortcut = resolve_website_shortcut(candidate)
    if shortcut is not None:
        return shortcut

    if "://" in candidate or "." in candidate or candidate.lower().startswith("localhost"):
        try:
            return normalize_website_url(candidate)
        except ValueError:
            return None
    return None


def _match_site_search(cleaned: str) -> str | None:
    """Match 'open youtube and search for AI', 'search youtube for AI', or 'search AI on youtube'."""
    patterns = (
        r"(?:open|launch|go\s+to|visit)\s+(?P<site>[a-z0-9.\s]+?)\s+(?:and|then)\s+(?:search(?:\s+for)?|find|look\s+up)\s+(?P<query>.+?)[.!?]*",
        r"search\s+(?:on\s+)?(?P<site>youtube|google|github|wikipedia|reddit|amazon)\s+(?:for\s+)?(?P<query>.+?)[.!?]*",
        r"(?:search(?:\s+for)?|find)\s+(?P<query>.+?)\s+(?:on|in)\s+(?P<site>youtube|google|github|wikipedia|reddit|amazon)[.!?]*",
    )
    for pattern in patterns:
        match = re.fullmatch(pattern, cleaned, re.IGNORECASE)
        if not match:
            continue
        raw_site = re.sub(r"^(?:the\s+)", "", match.group("site").strip(), flags=re.IGNORECASE)
        raw_site = re.sub(r"\s+(?:website|site|app)$", "", raw_site, flags=re.IGNORECASE).strip()
        raw_site = raw_site.removesuffix(".com").removesuffix(".org").removesuffix(".in").strip()
        query = match.group("query").strip()
        try:
            return build_site_search_url(raw_site, query)
        except ValueError:
            continue
    return None


def match_rule_command(user_text: str, settings: Settings) -> ToolRequest | None:
    """Match direct app, website, search, folder, and webcam commands without calling an AI model."""
    cleaned = _strip_polite_wrappers(user_text)
    if not cleaned:
        return None

    site_search_url = _match_site_search(cleaned)
    if site_search_url is not None:
        return ToolRequest(name="open_website", arguments={"url": site_search_url})

    visit_match = re.fullmatch(
        r"(?:go\s+to|visit|browse(?:\s+to)?)\s+(.+?)[.!?]*",
        cleaned,
        re.IGNORECASE,
    )
    if visit_match:
        website_url = _match_website_target(visit_match.group(1))
        if website_url is not None:
            return ToolRequest(name="open_website", arguments={"url": website_url})

    open_match = re.fullmatch(
        r"(?:open|launch|start)(?:\s+up)?\s+(.+?)[.!?]*",
        cleaned,
        re.IGNORECASE,
    )
    if open_match:
        raw_target = open_match.group(1).strip()
        matched_app = _match_allowed_app(raw_target, settings.allowed_apps)
        if matched_app is not None:
            return ToolRequest(name="open_application", arguments={"name": matched_app})

        website_url = _match_website_target(raw_target)
        if website_url is not None:
            return ToolRequest(name="open_website", arguments={"url": website_url})

    web_match = re.fullmatch(
        r"(?:web\s+search(?:\s+for)?|search\s+(?:the\s+web|online)(?:\s+for)?|google)\s+(.+?)[.!?]*",
        cleaned,
        re.IGNORECASE,
    )
    if web_match:
        query = web_match.group(1).strip()
        if query:
            return ToolRequest(name="web_search", arguments={"query": query})

    file_match = re.fullmatch(
        r"(?:search\s+files(?:\s+for)?|find\s+files?(?:\s+named)?)\s+(.+?)[.!?]*",
        cleaned,
        re.IGNORECASE,
    )
    if file_match:
        query = file_match.group(1).strip()
        if query:
            return ToolRequest(name="search_files", arguments={"query": query})

    folder_match = re.fullmatch(
        r"(?:create|make)(?:\s+a)?\s+(?:folder|directory)(?:\s+at|\s+named)?\s+(.+?)[.!?]*",
        cleaned,
        re.IGNORECASE,
    )
    if folder_match:
        folder_path = folder_match.group(1).strip().strip("\"'")
        if folder_path:
            return ToolRequest(name="create_folder", arguments={"path": folder_path})

    if re.fullmatch(
        r"(?:check\s+my\s+expression|describe\s+my\s+expression|what\s+is\s+my\s+expression|look\s+at\s+me|check\s+webcam)[.!?]*",
        cleaned,
        re.IGNORECASE,
    ):
        return ToolRequest(name="describe_webcam_expression", arguments={})

    return None


def execute_tool_safely(
    tool_name: str,
    arguments: dict[str, Any],
    settings: Settings,
    handlers: dict[str, ToolHandler] | None = None,
    confirm_fn: ConfirmationFn | None = None,
    action_log: ActionLog | None = None,
    action_logger: ActionLogger | None = None,
) -> dict[str, Any]:
    """Validate, check confirmation, run an approved tool, and log time/tool/args/result."""
    log_fn: ActionLogger
    if action_logger is not None:
        log_fn = action_logger
    elif action_log is not None:
        log_fn = action_log.record
    else:
        log_fn = record_action

    is_valid, reason = validate_tool_request(tool_name, arguments, settings)
    if not is_valid:
        log_fn(tool_name, arguments, False, "blocked", reason)
        return {"ok": False, "approved": False, "status": "blocked", "error": reason}

    if requires_confirmation(tool_name, arguments):
        if confirm_fn is None or not confirm_fn(tool_name, arguments):
            cancel_msg = f"Cancelled tool '{tool_name}'."
            log_fn(tool_name, arguments, False, "cancelled", cancel_msg)
            return {
                "ok": False,
                "approved": False,
                "status": "cancelled",
                "error": cancel_msg,
            }

    handler_map = handlers if handlers is not None else get_default_handlers()
    handler = handler_map.get(tool_name)
    if handler is None:
        missing_msg = f"No handler configured for tool '{tool_name}'."
        log_fn(tool_name, arguments, True, "error", missing_msg)
        return {"ok": False, "approved": True, "status": "error", "error": missing_msg}

    try:
        raw_result = handler(arguments, settings)
    except Exception as exc:
        error_msg = f"Tool '{tool_name}' failed: {exc}"
        log_fn(tool_name, arguments, True, "error", error_msg)
        return {"ok": False, "approved": True, "status": "error", "error": error_msg}

    ok = bool(raw_result.get("ok", False)) if isinstance(raw_result, dict) else False
    detail = str(
        raw_result.get("message") or raw_result.get("error") or raw_result
        if isinstance(raw_result, dict)
        else raw_result
    )
    status = "ok" if ok else "error"
    log_fn(tool_name, arguments, True, status, detail)
    return {
        "ok": ok,
        "approved": True,
        "status": status,
        "message": detail if ok else "",
        "error": "" if ok else detail,
        "data": raw_result if isinstance(raw_result, dict) else {},
    }


def execute_tool(tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """Convenience entry point using default settings and fail-closed confirmation."""
    return execute_tool_safely(tool_name=tool_name, arguments=arguments, settings=Settings())
