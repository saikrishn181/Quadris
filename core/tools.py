"""Approved v1 tools, rule-based command matching, and safety-gated execution."""

from __future__ import annotations

from collections.abc import Callable
import re
from typing import Any

from computer.apps import open_application
from computer.files import create_folder, create_note, search_files
from computer.system_scan import scan_device_summary
from computer.windows_control import (
    DEFAULT_CHARS_PER_SECOND,
    click_screen,
    move_cursor_smooth,
    press_key,
    read_active_window,
    scroll_screen,
    type_text_human,
)
from core.memory import resolve_recipient_from_memory
from core.multilingual import normalize_multilingual_command
from computer.web import (
    build_site_search_url,
    draft_email,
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
        "name": "draft_email",
        "description": "Open a pre-filled email draft in Gmail or mailto without sending it.",
        "parameters": {
            "to": {"type": "string", "required": False},
            "subject": {"type": "string", "required": False},
            "body": {"type": "string", "required": True},
            "provider": {"type": "string", "required": False},
        },
        "needs_confirmation": False,
    },
    {
        "name": "create_note",
        "description": "Create a .txt note inside an allowed folder and optionally open it in Notepad (requires confirmation).",
        "parameters": {
            "title": {"type": "string", "required": True},
            "content": {"type": "string", "required": True},
            "open_in_app": {"type": "boolean", "required": False},
        },
        "needs_confirmation": True,
    },
    {
        "name": "scan_device_programs",
        "description": "Ask permission and list installed desktop programs and audio hardware devices on this computer.",
        "parameters": {},
        "needs_confirmation": True,
    },
    {
        "name": "move_cursor",
        "description": "Smoothly move the Windows desktop cursor to exact pixel coordinates (x, y).",
        "parameters": {
            "x": {"type": "integer", "required": True},
            "y": {"type": "integer", "required": True},
        },
        "needs_confirmation": False,
    },
    {
        "name": "click_screen",
        "description": "Smoothly move the cursor to (x, y) and perform a left, right, or double click.",
        "parameters": {
            "x": {"type": "integer", "required": True},
            "y": {"type": "integer", "required": True},
            "button": {"type": "string", "required": False},
            "double": {"type": "boolean", "required": False},
            "label": {"type": "string", "required": False},
        },
        "needs_confirmation": False,
    },
    {
        "name": "type_text",
        "description": "Type text naturally char-by-char at fast human speed without overwriting clipboard.",
        "parameters": {
            "text": {"type": "string", "required": True},
            "press_enter": {"type": "boolean", "required": False},
            "chars_per_second": {"type": "integer", "required": False},
        },
        "needs_confirmation": False,
    },
    {
        "name": "press_key",
        "description": "Press an allowlisted keyboard key or safe shortcut (enter, tab, escape, ctrl+s).",
        "parameters": {
            "key": {"type": "string", "required": True},
        },
        "needs_confirmation": False,
    },
    {
        "name": "scroll_screen",
        "description": "Scroll the active window up or down by a safe number of notches.",
        "parameters": {
            "amount": {"type": "integer", "required": False},
            "direction": {"type": "string", "required": False},
        },
        "needs_confirmation": False,
    },
    {
        "name": "read_active_window",
        "description": "Inspect the active window title, bounds, safe controls, and password field status.",
        "parameters": {},
        "needs_confirmation": False,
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


def get_default_handlers() -> dict[str, ToolHandler]:
    """Return default approved tool handlers."""
    return {
        "open_application": lambda args, cfg: open_application(args["name"], settings=cfg),
        "open_website": lambda args, cfg: open_website(args["url"]),
        "search_files": lambda args, cfg: search_files(
            args["query"], cfg.allowed_folders, max_results=MAX_SEARCH_RESULTS
        ),
        "create_folder": lambda args, cfg: create_folder(args["path"], settings=cfg),
        "create_note": lambda args, cfg: create_note(
            title=args["title"],
            content=args["content"],
            open_in_app=bool(args.get("open_in_app", True)),
            settings=cfg,
        ),
        "draft_email": lambda args, cfg: draft_email(
            to=args.get("to", ""),
            subject=args.get("subject", ""),
            body=args["body"],
            provider=args.get("provider", "gmail"),
        ),
        "scan_device_programs": lambda args, cfg: scan_device_summary(),
        "web_search": lambda args, cfg: web_search(args["query"]),
        "move_cursor": lambda args, cfg: move_cursor_smooth(args["x"], args["y"]),
        "click_screen": lambda args, cfg: click_screen(
            args["x"],
            args["y"],
            button=args.get("button", "left"),
            double=bool(args.get("double", False)),
        ),
        "type_text": lambda args, cfg: type_text_human(
            args["text"],
            press_enter=bool(args.get("press_enter", False)),
            chars_per_second=float(args.get("chars_per_second", DEFAULT_CHARS_PER_SECOND)),
        ),
        "press_key": lambda args, cfg: press_key(args["key"]),
        "scroll_screen": lambda args, cfg: scroll_screen(
            amount=int(args.get("amount", 4)),
            direction=args.get("direction", "down"),
        ),
        "read_active_window": lambda args, cfg: read_active_window(),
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
    """Match 'open Spotify/YouTube and play/search ...' and 'play/search ... on Spotify/YouTube'."""
    patterns = (
        r"(?:open|launch|go\s+to|visit)\s+(?P<site>[a-z0-9.\s]+?)\s+(?:and|then)\s+(?:search(?:\s+for)?|find|look\s+up|play|listen\s+to)\s+(?P<query>.+?)[.!?]*",
        r"(?:search(?:\s+(?:on|in))?|play(?:\s+(?:on|in))?|listen(?:\s+to)?(?:\s+(?:on|in))?)\s+(?P<site>spotify|youtube|google|github|wikipedia|reddit|amazon)\s+(?:for\s+)?(?P<query>.+?)[.!?]*",
        r"(?:search(?:\s+for)?|find|play|listen\s+to)\s+(?P<query>.+?)\s+(?:on|in)\s+(?P<site>spotify|youtube|google|github|wikipedia|reddit|amazon)[.!?]*",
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


def _match_email_draft_command(
    cleaned: str,
    memory_facts: list[dict[str, Any]] | None = None,
) -> ToolRequest | None:
    """Match 'open gmail and write/draft a mail to ... about/saying ...' commands."""
    match = re.fullmatch(
        r"(?:(?:open|launch)\s+(?:gmail|mail|email)\s+(?:and\s+)?)?(?:draft|write|compose|send)\s+(?:an?\s+)?(?:e?mail|mail|message)(?:\s+to\s+(?P<recipient>.+?))?\s+(?P<sep>saying|about|regarding|with\s+(?:body|text)|:)\s*(?P<body>.+)",
        cleaned,
        re.IGNORECASE,
    )
    if not match:
        return None
    raw_recipient = (match.group("recipient") or "").strip().strip(",.")
    sep = (match.group("sep") or "").strip().lower()
    raw_body = match.group("body").strip()
    if sep in {"about", "regarding"} and raw_body.lower().startswith("that "):
        raw_body = raw_body[5:].strip()
    if not raw_body:
        return None
    subject = raw_body[:60].strip().rstrip(".") if sep in {"about", "regarding"} else "Draft"
    args: dict[str, Any] = {"body": raw_body, "subject": subject or "Draft", "provider": "gmail"}
    if raw_recipient:
        if re.fullmatch(r"[^\s,;]+@[^\s,;]+", raw_recipient):
            args["to"] = raw_recipient
        elif memory_facts:
            resolved = resolve_recipient_from_memory(raw_recipient, memory_facts)
            if resolved:
                args["to"] = resolved
    return ToolRequest(name="draft_email", arguments=args)


def _match_note_command(cleaned: str) -> ToolRequest | None:
    """Match 'open notepad/notes and create a note: ...' commands."""
    match = re.fullmatch(
        r"(?:(?:open|launch)\s+(?:notepad|notes(?:\s+app)?)\s+(?:and\s+)?)?(?:create|make|write)\s+(?:a\s+)?note\s*[:,-]?\s*(?P<content>.+)",
        cleaned,
        re.IGNORECASE,
    )
    if not match:
        return None
    content = match.group("content").strip()
    if not content:
        return None
    title = "Quadris Note"
    titled = re.match(r"^(?P<title>[^:]{2,50}):\s*(?P<rest>.+)$", content)
    if titled:
        title = titled.group("title").strip()
        content = titled.group("rest").strip()
    return ToolRequest(
        name="create_note",
        arguments={"title": title, "content": content, "open_in_app": True},
    )


def match_rule_command(
    user_text: str,
    settings: Settings,
    memory_facts: list[dict[str, Any]] | None = None,
) -> ToolRequest | None:
    """Match direct app, website, search, folder, note, email, and scan commands without AI."""
    cleaned = _strip_polite_wrappers(normalize_multilingual_command(user_text))
    if not cleaned:
        return None

    if re.fullmatch(
        r"(?:scan|check|list)\s+(?:my\s+)?(?:device|pc|laptop|computer|installed\s+programs|installed\s+apps|programs)[.!?]*",
        cleaned,
        re.IGNORECASE,
    ):
        return ToolRequest(name="scan_device_programs", arguments={})

    if re.fullmatch(
        r"(?:read|inspect|check)\s+(?:the\s+)?(?:screen|active\s+window|current\s+window)[.!?]*",
        cleaned,
        re.IGNORECASE,
    ):
        return ToolRequest(name="read_active_window", arguments={})

    move_match = re.fullmatch(
        r"(?:move\s+(?:the\s+)?cursor(?:\s+to)?|point\s+(?:at|to))\s+(\d+)[,\s]+(\d+)[.!?]*",
        cleaned,
        re.IGNORECASE,
    )
    if move_match:
        return ToolRequest(
            name="move_cursor",
            arguments={"x": int(move_match.group(1)), "y": int(move_match.group(2))},
        )

    click_match = re.fullmatch(
        r"(?P<double>double\s+)?(?P<btn>right\s+)?(?:click|tap)(?:\s+at)?\s+(?P<x>\d+)[,\s]+(?P<y>\d+)[.!?]*",
        cleaned,
        re.IGNORECASE,
    )
    if click_match:
        btn = "right" if click_match.group("btn") else "left"
        return ToolRequest(
            name="click_screen",
            arguments={
                "x": int(click_match.group("x")),
                "y": int(click_match.group("y")),
                "button": btn,
                "double": bool(click_match.group("double")),
            },
        )

    scroll_match = re.fullmatch(
        r"scroll\s+(?P<dir>up|down)(?:\s+(?P<amt>\d+))?[.!?]*",
        cleaned,
        re.IGNORECASE,
    )
    if scroll_match:
        amt = int(scroll_match.group("amt")) if scroll_match.group("amt") else 4
        return ToolRequest(
            name="scroll_screen",
            arguments={"direction": scroll_match.group("dir").lower(), "amount": max(1, min(20, amt))},
        )

    key_match = re.fullmatch(
        r"press\s+(?:the\s+)?(?P<key>enter|return|tab|escape|esc|backspace|space|up|down|left|right|home|end|ctrl\+[a-z]|ctrl\+enter)[.!?]*",
        cleaned,
        re.IGNORECASE,
    )
    if key_match:
        return ToolRequest(name="press_key", arguments={"key": key_match.group("key").lower()})

    type_match = re.fullmatch(
        r"type\s+(?P<text>.+?)(?P<enter>\s+and\s+press\s+enter)?$",
        cleaned,
        re.IGNORECASE,
    )
    if type_match:
        typed_text = type_match.group("text").strip().strip("\"'")
        if typed_text:
            return ToolRequest(
                name="type_text",
                arguments={"text": typed_text, "press_enter": bool(type_match.group("enter"))},
            )

    note_req = _match_note_command(cleaned)
    if note_req is not None:
        return note_req

    email_req = _match_email_draft_command(cleaned, memory_facts=memory_facts)
    if email_req is not None:
        return email_req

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
