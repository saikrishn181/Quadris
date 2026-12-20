"""Permission checks, path/app allowlists, argument validation, and access auth."""

from __future__ import annotations

import hashlib
import hmac
import os
from pathlib import Path, PurePath
from typing import Any

from computer.web import build_email_draft_url, normalize_website_url
from computer.windows_control import (
    MAX_SCROLL_NOTCHES,
    MAX_TYPE_CHARS,
    is_allowed_key_name,
    is_sensitive_label,
)
from config.settings import Settings

APPROVED_TOOL_SCHEMAS: dict[str, dict[str, tuple[type[Any], bool]]] = {
    "open_application": {
        "name": (str, True),
    },
    "open_website": {
        "url": (str, True),
    },
    "search_files": {
        "query": (str, True),
    },
    "create_folder": {
        "path": (str, True),
    },
    "create_note": {
        "title": (str, True),
        "content": (str, True),
        "open_in_app": (bool, False),
    },
    "draft_email": {
        "to": (str, False),
        "subject": (str, False),
        "body": (str, True),
        "provider": (str, False),
    },
    "scan_device_programs": {},
    "web_search": {
        "query": (str, True),
    },
    "move_cursor": {
        "x": (int, True),
        "y": (int, True),
    },
    "click_screen": {
        "x": (int, True),
        "y": (int, True),
        "button": (str, False),
        "double": (bool, False),
        "label": (str, False),
    },
    "type_text": {
        "text": (str, True),
        "press_enter": (bool, False),
        "chars_per_second": (int, False),
    },
    "press_key": {
        "key": (str, True),
    },
    "scroll_screen": {
        "amount": (int, False),
        "direction": (str, False),
    },
    "read_active_window": {},
}

TOOLS_REQUIRING_CONFIRMATION = frozenset({"create_folder", "create_note", "scan_device_programs"})
SHORTCUT_EXTENSIONS = frozenset({".lnk", ".url"})

_ACCESS_SALT = b"quadris-v1-access-salt"
_ACCESS_PBKDF2_ITERATIONS = 200_000
_DEFAULT_ACCESS_PBKDF2_HEX = "9ba3827c6435719bd2ba0d9a2ca569faa28931ddd4d01b79839c8a6ddf63b1e2"


def verify_access_password(password: str) -> bool:
    """Verify the first-launch access password using salted PBKDF2-HMAC-SHA256."""
    if not isinstance(password, str) or not password:
        return False

    env_override = os.environ.get("QUADRIS_ACCESS_PASSWORD")
    if env_override is not None and env_override != "":
        return hmac.compare_digest(password.encode("utf-8"), env_override.encode("utf-8"))

    expected_hex = os.environ.get("QUADRIS_ACCESS_PASSWORD_HASH", _DEFAULT_ACCESS_PBKDF2_HEX)
    derived_hex = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        _ACCESS_SALT,
        _ACCESS_PBKDF2_ITERATIONS,
    ).hex()
    return hmac.compare_digest(derived_hex, expected_hex.strip().lower())


def is_tool_allowed(tool_name: str) -> bool:
    """Return True if tool_name is one of the approved v1 tools."""
    return isinstance(tool_name, str) and tool_name in APPROVED_TOOL_SCHEMAS


def _contains_parent_traversal(raw_path: str) -> bool:
    """Detect '..' path segments across both Windows and POSIX separators."""
    normalized_slashes = raw_path.replace("\\", "/")
    parts = [part for part in normalized_slashes.split("/") if part]
    return ".." in parts


def _contains_shortcut_component(raw_path: str) -> bool:
    """Detect Windows shortcut (.lnk / .url) components in a path."""
    normalized_slashes = raw_path.replace("\\", "/")
    for part in normalized_slashes.split("/"):
        if part and PurePath(part).suffix.lower() in SHORTCUT_EXTENSIONS:
            return True
    return False


def _has_symlink_inside_root(candidate: Path, resolved_root: Path) -> bool:
    """Return True if candidate or any parent below resolved_root is a symlink."""
    try:
        absolute_candidate = candidate if candidate.is_absolute() else candidate.absolute()
        relative = absolute_candidate.relative_to(resolved_root)
    except ValueError:
        relative = None

    if relative is not None:
        cursor = resolved_root
        for part in relative.parts:
            cursor = cursor / part
            if cursor.is_symlink():
                return True
        return False

    if candidate.is_symlink():
        return True
    for parent in candidate.parents:
        if parent == resolved_root:
            break
        if parent.is_symlink():
            return True
    return False


def resolve_safe_path(raw_path: str | Path, allowed_folders: list[str] | list[Path]) -> tuple[Path | None, str]:
    """Resolve raw_path and verify it stays strictly inside allowed_folders.

    Blocks '..', Windows shortcut files (.lnk/.url), symlinks pointing outside or
    nested inside allowed roots, and any path outside configured allowed folders.
    """
    raw_str = str(raw_path).strip()
    if not raw_str or "\x00" in raw_str:
        return None, "Path must be a non-empty string without null bytes."

    if _contains_parent_traversal(raw_str):
        return None, "Blocked path containing '..' parent traversal."

    if _contains_shortcut_component(raw_str):
        return None, "Blocked shortcut path (.lnk/.url)."

    candidate = Path(raw_str).expanduser()
    try:
        resolved_target = Path(os.path.realpath(candidate))
    except OSError as exc:
        return None, f"Could not resolve path '{raw_str}': {exc}"

    if resolved_target.suffix.lower() in SHORTCUT_EXTENSIONS:
        return None, "Blocked shortcut target (.lnk/.url)."

    for root_entry in allowed_folders:
        root_str = str(root_entry).strip()
        if not root_str:
            continue
        resolved_root = Path(os.path.realpath(Path(root_str).expanduser()))
        if resolved_target.is_relative_to(resolved_root):
            if _has_symlink_inside_root(candidate, resolved_root):
                return None, "Blocked symlink shortcut inside allowed folder."
            return resolved_target, "Path is inside an allowed folder."

    return None, f"Blocked path outside allowed folders: '{resolved_target}'."


def is_path_allowed(target_path: str | Path, allowed_roots: list[str] | list[Path]) -> bool:
    """Return True if target_path resolves strictly inside allowed_roots."""
    resolved, _ = resolve_safe_path(target_path, allowed_roots)
    return resolved is not None


def resolve_allowed_app_name(app_name: str, allowed_apps: dict[str, str]) -> str | None:
    """Match an app name case-insensitively against settings.allowed_apps."""
    if not isinstance(app_name, str) or not app_name.strip():
        return None
    target = app_name.strip().lower()
    for configured_name in allowed_apps:
        if configured_name.strip().lower() == target:
            return configured_name
    return None


def is_app_allowed(app_name: str, allowed_apps: dict[str, str]) -> bool:
    """Return True if app_name matches an entry in allowed_apps."""
    return resolve_allowed_app_name(app_name, allowed_apps) is not None


def requires_confirmation(tool_name: str, arguments: dict[str, Any]) -> bool:
    """Return True when the tool requires explicit user confirmation before running."""
    if tool_name in TOOLS_REQUIRING_CONFIRMATION:
        return True
    if tool_name == "click_screen" and is_sensitive_label(str(arguments.get("label", ""))):
        return True
    if tool_name == "press_key":
        key_val = str(arguments.get("key", "")).strip().lower().replace(" ", "")
        if key_val in {"delete", "ctrl+enter"}:
            return True
    return False


def _validate_argument_types(tool_name: str, arguments: dict[str, Any]) -> tuple[bool, str]:
    """Check argument dictionary keys, types, and non-empty string values."""
    if not isinstance(arguments, dict):
        return False, "Tool arguments must be a dictionary."

    schema = APPROVED_TOOL_SCHEMAS[tool_name]
    unexpected_keys = set(arguments.keys()) - set(schema.keys())
    if unexpected_keys:
        joined = ", ".join(sorted(unexpected_keys))
        return False, f"Unexpected argument(s) for '{tool_name}': {joined}."

    for arg_name, (expected_type, required) in schema.items():
        if arg_name not in arguments:
            if required:
                return False, f"Missing required argument '{arg_name}' for '{tool_name}'."
            continue

        value = arguments[arg_name]
        if expected_type is int and isinstance(value, bool):
            return False, f"Argument '{arg_name}' for '{tool_name}' must be an integer."
        if not isinstance(value, expected_type):
            return (
                False,
                f"Argument '{arg_name}' for '{tool_name}' must be {expected_type.__name__}.",
            )
        if expected_type is str and required and not value.strip():
            return False, f"Argument '{arg_name}' for '{tool_name}' cannot be empty."

    return True, "Arguments are valid."


def validate_tool_request(
    tool_name: str,
    arguments: dict[str, Any],
    settings: Settings | dict[str, Any],
) -> tuple[bool, str]:
    """Validate tool existence, argument types, app allowlist, and folder containment."""
    if not is_tool_allowed(tool_name):
        return False, f"Unknown or disallowed tool '{tool_name}'."

    args_ok, args_reason = _validate_argument_types(tool_name, arguments)
    if not args_ok:
        return False, args_reason

    allowed_apps = (
        settings.allowed_apps if isinstance(settings, Settings) else settings.get("allowed_apps", {})
    )
    allowed_folders = (
        settings.allowed_folders
        if isinstance(settings, Settings)
        else settings.get("allowed_folders", [])
    )

    if tool_name == "open_application":
        matched_app = resolve_allowed_app_name(arguments["name"], allowed_apps)
        if matched_app is None:
            return False, f"Application '{arguments['name']}' is not in allowed apps."
        return True, f"Allowed application '{matched_app}'."

    if tool_name == "create_folder":
        resolved, reason = resolve_safe_path(arguments["path"], allowed_folders)
        if resolved is None:
            return False, reason
        return True, reason

    if tool_name == "create_note":
        if not allowed_folders:
            return False, "No allowed folders configured for create_note."
        title = arguments["title"].strip()
        if _contains_parent_traversal(title) or _contains_shortcut_component(title) or "\x00" in title:
            return False, "Blocked invalid note title containing '..' or shortcut extension."
        return True, "Note creation inside allowed folders requires confirmation."

    if tool_name == "draft_email":
        try:
            build_email_draft_url(
                to=arguments.get("to", ""),
                subject=arguments.get("subject", ""),
                body=arguments.get("body", ""),
                provider=arguments.get("provider", "gmail"),
            )
        except ValueError as exc:
            return False, str(exc)
        return True, "Email draft parameters are valid."

    if tool_name == "scan_device_programs":
        return True, "Scanning installed programs and devices requires user confirmation."

    if tool_name == "search_files":
        if not allowed_folders:
            return False, "No allowed folders configured for search_files."
        query = arguments["query"]
        if _contains_parent_traversal(query) or "\x00" in query:
            return False, "Blocked invalid search query containing '..' or null bytes."
        return True, "Search query is valid."

    if tool_name == "open_website":
        try:
            normalized = normalize_website_url(arguments["url"])
        except ValueError as exc:
            return False, str(exc)
        return True, f"Allowed website URL '{normalized}'."

    if tool_name == "web_search":
        return True, "Web search query is valid."

    if tool_name == "move_cursor":
        if arguments["x"] < 0 or arguments["y"] < 0:
            return False, "Cursor coordinates must be non-negative integers."
        return True, "Cursor coordinates are valid."

    if tool_name == "click_screen":
        if arguments["x"] < 0 or arguments["y"] < 0:
            return False, "Click coordinates must be non-negative integers."
        button = str(arguments.get("button", "left")).strip().lower()
        if button not in {"left", "right"}:
            return False, "Click button must be 'left' or 'right'."
        return True, "Click parameters are valid."

    if tool_name == "type_text":
        if len(arguments["text"]) > MAX_TYPE_CHARS:
            return False, f"Text exceeds {MAX_TYPE_CHARS}-character safety limit."
        return True, "Typing text is valid."

    if tool_name == "press_key":
        ok_key, reason_key = is_allowed_key_name(arguments["key"])
        if not ok_key:
            return False, reason_key
        return True, f"Allowed key '{reason_key}'."

    if tool_name == "scroll_screen":
        direction = str(arguments.get("direction", "down")).strip().lower()
        if direction not in {"up", "down"}:
            return False, "Scroll direction must be 'up' or 'down'."
        amount = int(arguments.get("amount", 4))
        if abs(amount) < 1 or abs(amount) > MAX_SCROLL_NOTCHES:
            return False, f"Scroll amount must be between 1 and {MAX_SCROLL_NOTCHES}."
        return True, "Scroll parameters are valid."

    if tool_name == "read_active_window":
        return True, "Active window inspection is valid."

    return False, f"Unhandled tool '{tool_name}'."
