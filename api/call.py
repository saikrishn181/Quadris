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

from computer.file_organizer import parse_organize_request
from computer.web import (
    build_email_draft_url,
    build_search_url,
    normalize_website_url,
    resolve_mobile_app_target,
)
from config.settings import (
    DEFAULT_CLOUD_MODEL,
    Settings,
    SettingsError,
    get_cloud_api_key,
    get_router_api_key,
    get_router_model,
    get_worker_api_key,
    get_worker_models_env,
)
from core.ai_connector import CloudConnector, ConnectorError, create_connector
from core.model_router import (
    RouterDecision,
    parse_worker_models_list,
    route_request,
    run_with_worker_fallback,
)
from core.brain import Brain
from core.daily_brief import build_daily_brief, is_daily_brief_request
from core.diagrams import (
    build_diagram_prompt,
    build_fallback_diagram_svg,
    derive_diagram_title,
    extract_svg_and_caption,
    is_diagram_request,
)
from core.explain import (
    build_explain_prompt,
    build_offline_explain_summary,
    format_screen_elements_text,
    parse_explain_request,
    redact_sensitive_text,
)
from core.macro_recorder import (
    is_cancel_macro_command,
    is_stop_macro_command,
    parse_start_macro_command,
    sanitize_macro_step,
)
from core.email_draft import (
    build_email_composer_prompt,
    build_email_detail_questions,
    build_professional_email_draft,
    detect_brief_email_draft_request,
    extract_email_address,
    find_missing_email_details,
    is_email_draft_cancel,
    is_email_draft_skip_details,
    parse_ai_email_draft,
)
from core.memory import (
    extract_memory_facts,
    find_unverified_phone_in_text,
    format_memory_context,
    resolve_recipient_from_memory,
)
from core.quadris_knowledge import (
    QUADRIS_IDENTITY_BOOK_BRIEF,
    QUADRIS_PIN_TO_PIN_SPEC,
    build_quadris_script_document,
    is_retry_command,
    needs_quadris_spec,
    resolve_retry_command,
)
from core.routines import (
    find_routine_by_name,
    parse_list_command,
    parse_reminder_command,
    parse_run_routine_command,
    parse_save_routine_command,
)
from core.tools import get_tool_spec, match_rule_command
from database.supabase_sync import (
    SupabaseSyncError,
    SupabaseSyncSecurityError,
    sync_state_with_supabase,
)
from interface.settings import parse_allowed_apps_text, test_model_connection
from safety.permissions import verify_access_password

MAX_BODY_BYTES = 1_048_576
VERCEL_ALLOWED_METHODS = frozenset(
    {"unlock_app", "test_connection", "send_message", "mobile_control_step", "sync_with_cloud"}
)

MOBILE_CONTROL_TOOLS: list[dict[str, Any]] = [
    {
        "name": "open_mobile_app",
        "description": "Open an installed Android app by name from the user's installed app list.",
        "parameters": {"name": {"type": "string", "required": True}},
        "needs_confirmation": False,
    },
    {
        "name": "open_website",
        "description": "Open a validated http/https URL on the user's phone.",
        "parameters": {"url": {"type": "string", "required": True}},
        "needs_confirmation": False,
    },
    {
        "name": "click_text",
        "description": "Move the cursor and tap an on-screen UI button or label matching the exact visible text or description.",
        "parameters": {"label": {"type": "string", "required": True}},
        "needs_confirmation": False,
    },
    {
        "name": "tap_at",
        "description": "Move the cursor and tap exact pixel coordinates (x, y) from screen elements.",
        "parameters": {
            "x": {"type": "integer", "required": True},
            "y": {"type": "integer", "required": True},
        },
        "needs_confirmation": False,
    },
    {
        "name": "double_tap",
        "description": "Move the cursor and double-tap exact pixel coordinates (x, y) to open items, zoom, or like/select in apps and turn-based games.",
        "parameters": {
            "x": {"type": "integer", "required": True},
            "y": {"type": "integer", "required": True},
        },
        "needs_confirmation": False,
    },
    {
        "name": "long_press",
        "description": "Move the cursor and press-and-hold at (x, y) for duration_ms (300-2500ms) for context menus, selecting text, or game actions.",
        "parameters": {
            "x": {"type": "integer", "required": True},
            "y": {"type": "integer", "required": True},
            "duration_ms": {"type": "integer", "required": False},
        },
        "needs_confirmation": False,
    },
    {
        "name": "drag_path",
        "description": "Drag continuously from (start_x, start_y) to (end_x, end_y) over duration_ms (150-2500ms) for sliders, drag-and-drop, board/puzzle games, or straight lines.",
        "parameters": {
            "start_x": {"type": "integer", "required": True},
            "start_y": {"type": "integer", "required": True},
            "end_x": {"type": "integer", "required": True},
            "end_y": {"type": "integer", "required": True},
            "duration_ms": {"type": "integer", "required": False},
        },
        "needs_confirmation": False,
    },
    {
        "name": "draw_strokes",
        "description": "Draw up to 12 smooth sequential strokes (each with up to 40 {x, y} points) on a whiteboard, canvas, or drawing app.",
        "parameters": {
            "strokes": {
                "type": "array",
                "required": True,
            },
        },
        "needs_confirmation": False,
    },
    {
        "name": "type_text",
        "description": "Type text into a visible input box on the current Android screen. Set submit=true to press Enter/Search automatically right after typing (use true for search bars and browser address bars).",
        "parameters": {
            "text": {"type": "string", "required": True},
            "field_hint": {"type": "string", "required": False},
            "submit": {"type": "boolean", "required": False},
        },
        "needs_confirmation": False,
    },
    {
        "name": "swipe",
        "description": "Swipe/scroll the screen in direction: up, down, left, or right.",
        "parameters": {"direction": {"type": "string", "required": True}},
        "needs_confirmation": False,
    },
    {
        "name": "press_key",
        "description": "Press Android key: back, home, recents, notifications, enter, or search.",
        "parameters": {"key": {"type": "string", "required": True}},
        "needs_confirmation": False,
    },
    {
        "name": "draft_email",
        "description": "Open the Android mail app / Gmail compose screen pre-filled with recipient email, subject, and body in one step.",
        "parameters": {
            "to": {"type": "string", "required": False},
            "subject": {"type": "string", "required": True},
            "body": {"type": "string", "required": True},
        },
        "needs_confirmation": False,
    },
    {
        "name": "create_note",
        "description": "Share/save a structured text note directly to the user's Notes app.",
        "parameters": {
            "title": {"type": "string", "required": True},
            "content": {"type": "string", "required": True},
        },
        "needs_confirmation": False,
    },
    {
        "name": "finish_task",
        "description": "Stop when the user's mobile task is completed or cannot proceed safely.",
        "parameters": {"summary": {"type": "string", "required": True}},
        "needs_confirmation": False,
    },
]

_SENSITIVE_MOBILE_WORDS = (
    "pay",
    "send",
    "transfer",
    "delete",
    "remove",
    "uninstall",
    "buy",
    "purchase",
    "checkout",
    "reset",
    "erase",
)


def _is_sensitive_mobile_action(action: str, arguments: dict[str, Any]) -> bool:
    if action not in {"click_text", "type_text", "tap_at"}:
        return False
    combined = " ".join(str(v) for v in arguments.values()).lower()
    return any(re.search(rf"\b{re.escape(word)}\b", combined) for word in _SENSITIVE_MOBILE_WORDS)


def _validate_mobile_action(
    action: str,
    arguments: dict[str, Any],
    screen_state: dict[str, Any],
) -> tuple[bool, dict[str, Any], str]:
    allowed = {item["name"] for item in MOBILE_CONTROL_TOOLS}
    if action not in allowed:
        return False, {}, f"Action '{action}' is not allowed."

    if action == "open_mobile_app":
        name = str(arguments.get("name", "")).strip()
        return (True, {"name": name}, "") if name else (False, {}, "Missing app name.")

    if action == "open_website":
        try:
            url = normalize_website_url(str(arguments.get("url", "")))
        except ValueError as exc:
            return False, {}, str(exc)
        return True, {"url": url}, ""

    if action == "click_text":
        label = str(arguments.get("label", "")).strip()
        return (True, {"label": label}, "") if label else (False, {}, "Missing target label.")

    if action == "tap_at":
        try:
            x = int(float(arguments.get("x", -1)))
            y = int(float(arguments.get("y", -1)))
        except (TypeError, ValueError):
            return False, {}, "Coordinates x and y must be numbers."
        max_w = max(1, int(screen_state.get("screenWidth") or 4000))
        max_h = max(1, int(screen_state.get("screenHeight") or 4000))
        if x < 0 or y < 0 or x > max_w or y > max_h:
            return False, {}, f"Coordinates ({x}, {y}) outside screen bounds."
        return True, {"x": x, "y": y}, ""

    if action == "double_tap":
        try:
            x = int(float(arguments.get("x", -1)))
            y = int(float(arguments.get("y", -1)))
        except (TypeError, ValueError):
            return False, {}, "Coordinates x and y must be numbers."
        max_w = max(1, int(screen_state.get("screenWidth") or 4000))
        max_h = max(1, int(screen_state.get("screenHeight") or 4000))
        if x < 0 or y < 0 or x > max_w or y > max_h:
            return False, {}, f"Coordinates ({x}, {y}) outside screen bounds."
        return True, {"x": x, "y": y}, ""

    if action == "long_press":
        try:
            x = int(float(arguments.get("x", -1)))
            y = int(float(arguments.get("y", -1)))
            duration_ms = int(float(arguments.get("duration_ms", 650)))
        except (TypeError, ValueError):
            return False, {}, "long_press requires numeric x, y, and duration_ms."
        max_w = max(1, int(screen_state.get("screenWidth") or 4000))
        max_h = max(1, int(screen_state.get("screenHeight") or 4000))
        if x < 0 or y < 0 or x > max_w or y > max_h:
            return False, {}, f"Coordinates ({x}, {y}) outside screen bounds."
        return True, {"x": x, "y": y, "duration_ms": max(300, min(2500, duration_ms))}, ""

    if action == "drag_path":
        try:
            sx = int(float(arguments.get("start_x", -1)))
            sy = int(float(arguments.get("start_y", -1)))
            ex = int(float(arguments.get("end_x", -1)))
            ey = int(float(arguments.get("end_y", -1)))
            duration_ms = int(float(arguments.get("duration_ms", 450)))
        except (TypeError, ValueError):
            return False, {}, "drag_path requires numeric start/end coordinates and duration_ms."
        max_w = max(1, int(screen_state.get("screenWidth") or 4000))
        max_h = max(1, int(screen_state.get("screenHeight") or 4000))
        if sx < 0 or sy < 0 or sx > max_w or sy > max_h or ex < 0 or ey < 0 or ex > max_w or ey > max_h:
            return False, {}, "drag_path coordinates outside screen bounds."
        return (
            True,
            {
                "start_x": sx,
                "start_y": sy,
                "end_x": ex,
                "end_y": ey,
                "duration_ms": max(150, min(2500, duration_ms)),
            },
            "",
        )

    if action == "draw_strokes":
        raw_strokes = arguments.get("strokes")
        if not isinstance(raw_strokes, list) or not raw_strokes:
            return False, {}, "draw_strokes requires a non-empty list of strokes."
        max_w = max(1, int(screen_state.get("screenWidth") or 4000))
        max_h = max(1, int(screen_state.get("screenHeight") or 4000))
        clean_strokes: list[dict[str, Any]] = []
        for raw_stroke in raw_strokes[:12]:
            if not isinstance(raw_stroke, dict):
                continue
            raw_points = raw_stroke.get("points")
            if not isinstance(raw_points, list) or len(raw_points) < 2:
                continue
            clean_points: list[dict[str, int]] = []
            for pt in raw_points[:40]:
                if not isinstance(pt, dict):
                    continue
                try:
                    px = int(float(pt.get("x", -1)))
                    py = int(float(pt.get("y", -1)))
                except (TypeError, ValueError):
                    return False, {}, "Stroke point coordinates must be numbers."
                px = max(0, min(max_w, px))
                py = max(0, min(max_h, py))
                clean_points.append({"x": px, "y": py})
            if len(clean_points) >= 2:
                try:
                    duration_ms = int(float(raw_stroke.get("duration_ms", 260)))
                except (TypeError, ValueError):
                    duration_ms = 260
                clean_strokes.append(
                    {"points": clean_points, "duration_ms": max(120, min(1200, duration_ms))}
                )
        if not clean_strokes:
            return False, {}, "draw_strokes requires at least one stroke with 2+ valid points."
        return True, {"strokes": clean_strokes}, ""

    if action == "type_text":
        text_val = str(arguments.get("text", ""))
        if not text_val:
            return False, {}, "Text to type cannot be empty."
        hint = str(arguments.get("field_hint", "")).strip()
        submit_raw = arguments.get("submit", False)
        submit_val = submit_raw if isinstance(submit_raw, bool) else str(submit_raw).strip().lower() in {"true", "1", "yes"}
        return True, {"text": text_val, "field_hint": hint, "submit": submit_val}, ""

    if action == "swipe":
        direction = str(arguments.get("direction", "")).strip().lower()
        if direction not in {"up", "down", "left", "right"}:
            return False, {}, f"Invalid swipe direction '{direction}'."
        return True, {"direction": direction}, ""

    if action == "press_key":
        key = str(arguments.get("key", "")).strip().lower()
        if key not in {"back", "home", "recents", "notifications", "enter", "search"}:
            return False, {}, f"Invalid key '{key}'."
        return True, {"key": key}, ""

    if action == "draft_email":
        to_addr = str(arguments.get("to", "")).strip()
        subject = str(arguments.get("subject", "")).strip() or "Draft"
        body = str(arguments.get("body", "")).strip()
        if not body and not subject:
            return False, {}, "Email draft needs a subject or body."
        return True, {"to": to_addr, "subject": subject, "body": body}, ""

    if action == "create_note":
        title = str(arguments.get("title", "")).strip() or "Quadris Note"
        content = str(arguments.get("content", "")).strip()
        if not content:
            return False, {}, "Note content cannot be empty."
        return True, {"title": title, "content": content}, ""

    summary = str(arguments.get("summary", "")).strip()
    return True, {"summary": summary}, ""


def _is_single_open_goal(goal: str) -> bool:
    cleaned = goal.strip()
    if re.search(r"\b(?:and|then|search|find|play|listen|click|tap|press|type|scroll|swipe)\b", cleaned, re.IGNORECASE):
        return False
    return bool(re.fullmatch(r"(?:please\s+)?(?:open|launch|start)(?:\s+up)?\s+.+?[.!?]*", cleaned, re.IGNORECASE))


def _is_explicit_browser_request(goal: str) -> bool:
    """Return True only when the user explicitly requested opening a browser, website, URL, or web search."""
    return bool(
        re.search(
            r"\b(?:browser|website|web\s*page|webpage|site|url|http|https|www|web\s+search|google\s+search|search\s+google|search\s+online|search\s+the\s+web)\b|\.(?:com|org|net|in|io|edu|gov)\b",
            goal,
            re.IGNORECASE,
        )
    )


def _action_target_not_requested(goal: str, action: str, arguments: dict[str, Any]) -> bool:
    goal_lower = goal.lower()
    if action == "open_mobile_app":
        name = str(arguments.get("name", "")).strip().lower()
        return bool(name) and name not in goal_lower
    if action == "open_website":
        if not _is_explicit_browser_request(goal):
            return True
        url = str(arguments.get("url", "")).strip().lower()
        tokens = [t for t in re.findall(r"[a-z0-9]{3,}", url) if t not in {"http", "https", "www", "com", "org", "net", "open", "app"}]
        return bool(tokens) and not any(tok in goal_lower for tok in tokens)
    return False


def _resolve_vision_connector(
    connector: Any,
    settings: Settings,
    has_image: bool,
) -> Any:
    """Return a QUADRIS_VISION_MODEL connector when an image is attached and override is configured."""
    vision_model_override = os.environ.get("QUADRIS_VISION_MODEL", "").strip()
    if has_image and vision_model_override and settings.ai_provider == "cloud":
        vision_settings = Settings(
            ai_provider="cloud",
            cloud_model=vision_model_override,
            history_limit=settings.history_limit,
            save_history_enabled=False,
            device_authorized=True,
        )
        try:
            return create_connector(vision_settings)
        except ConnectorError:
            return connector
    return connector


def _sanitize_screen_context(raw: Any) -> dict[str, Any]:
    """Validate incoming screen metadata, redact UI text, and block password-screen images."""
    if not isinstance(raw, dict):
        return {"has_password": False, "summary_text": "", "screenshot_b64": "", "screenshot_mime": "image/jpeg"}
    has_password = bool(raw.get("hasPassword", False))
    summary_text = format_screen_elements_text(raw)
    raw_shot = str(raw.get("screenshot_base64") or "").strip()
    raw_mime = str(raw.get("screenshot_mime") or "image/jpeg").strip().lower()
    safe_mime = raw_mime if raw_mime in {"image/jpeg", "image/png"} else "image/jpeg"
    safe_shot = (
        raw_shot
        if (not has_password and raw_shot and len(raw_shot) <= 350_000 and re.fullmatch(r"[A-Za-z0-9+/=]+", raw_shot))
        else ""
    )
    return {
        "has_password": has_password,
        "summary_text": summary_text,
        "screenshot_b64": safe_shot,
        "screenshot_mime": safe_mime,
    }


def _handle_mobile_control_step(args: list[Any]) -> tuple[HTTPStatus, dict[str, Any]]:
    goal = str(args[0] if len(args) > 0 else "").strip()
    screen_state = args[1] if len(args) > 1 and isinstance(args[1], dict) else {}
    installed_apps = args[2] if len(args) > 2 and isinstance(args[2], list) else []
    step_history = args[3] if len(args) > 3 and isinstance(args[3], list) else []
    raw_memory = args[4] if len(args) > 4 and isinstance(args[4], list) else []
    memory_facts = [item for item in raw_memory if isinstance(item, dict)]
    raw_past_chats = args[5] if len(args) > 5 and isinstance(args[5], list) else []
    past_chats = [item for item in raw_past_chats if isinstance(item, dict)]

    if not goal:
        return HTTPStatus.OK, {"ok": True, "result": {"ok": False, "error": "Command goal is empty."}}

    if _is_single_open_goal(goal) and any(
        isinstance(item, dict) and item.get("ok") is True and (
            "open_mobile_app" in str(item.get("action", "")) or "open_website" in str(item.get("action", ""))
        )
        for item in step_history
    ):
        return HTTPStatus.OK, {
            "ok": True,
            "result": {
                "ok": True,
                "action": "finish_task",
                "arguments": {"summary": "Opened requested target."},
                "needs_confirmation": False,
                "reply": "Opened requested target.",
            },
        }

    if step_history and any(
        isinstance(item, dict) and item.get("ok") is True and (
            "draft_email" in str(item.get("action", "")) or "create_note" in str(item.get("action", ""))
        )
        for item in step_history
    ):
        return HTTPStatus.OK, {
            "ok": True,
            "result": {
                "ok": True,
                "action": "finish_task",
                "arguments": {"summary": "Completed requested draft/note action."},
                "needs_confirmation": False,
                "reply": "Done.",
            },
        }

    settings = _build_runtime_settings(None)
    try:
        connector = create_connector(settings)
    except ConnectorError as exc:
        return HTTPStatus.OK, {"ok": True, "result": {"ok": False, "error": str(exc)}}

    compact_screen = {
        "packageName": str(screen_state.get("packageName", "")),
        "screenWidth": int(screen_state.get("screenWidth") or 1080),
        "screenHeight": int(screen_state.get("screenHeight") or 2400),
        "elements": list(screen_state.get("elements") or [])[:70],
    }
    raw_shot = str(screen_state.get("screenshot_base64") or "").strip()
    has_password = bool(screen_state.get("hasPassword", False))
    safe_shot_b64 = (
        raw_shot
        if (not has_password and raw_shot and len(raw_shot) <= 350_000 and re.fullmatch(r"[A-Za-z0-9+/=]+", raw_shot))
        else ""
    )
    safe_shot_mime = str(screen_state.get("screenshot_mime") or "image/jpeg").strip() or "image/jpeg"
    compact_apps = [str(item) for item in installed_apps[:80]]
    compact_history = list(step_history[-6:])

    memory_context = format_memory_context(memory_facts, past_chats=past_chats)
    spec_block = f"\n\n{QUADRIS_PIN_TO_PIN_SPEC}" if needs_quadris_spec(goal) else ""
    mem_block = f"\n\n{memory_context}" if memory_context else ""
    system_prompt = (
        f"{QUADRIS_IDENTITY_BOOK_BRIEF}\n\n"
        "You are Quadris Mobile Control. STRICT RULE: Do ONLY what the user explicitly ordered—never perform extra unrequested actions, "
        "never open unmentioned apps or sites, and never click unrequested buttons without permission.\n"
        "CRITICAL ANTI-HALLUCINATION RULE: NEVER invent, guess, or type any fake phone number, email address, or personal detail. "
        "Use ONLY exact phone numbers/emails present in the user's goal or Saved User Memory below. If missing, call finish_task and ask the user for it!\n"
        "APP DOCUMENT CREATION (Google Docs / Word / Docs):\n"
        "- If the user asks to open Docs and create a file / write content:\n"
        "  Step 1: Open 'Docs' using open_mobile_app.\n"
        "  Step 2: On the Docs home/file list screen, NEVER call type_text on 'Search in Docs'. Instead tap the '+' / 'Create' FAB (check elements near bottom-right for 'Create', 'New', '+', or 'New document'), then tap 'New docs file' / 'New document' if a menu appears so a blank document editor actually opens.\n"
        "  Step 3: Inside the blank document editor, focus the document page if needed (tap_at near middle of screen) and call type_text (submit=false) with the FULL requested written content. Never type only a short phrase like 'script Quadris' when asked to explain Quadris—write the complete explanation.\n"
        "  Step 4: Only call finish_task after type_text succeeded inside the document editor.\n"
        "VISUAL SCREENSHOT FALLBACK:\n"
        "- If a screenshot image is attached alongside elements, use it to locate unlabeled icons (like '+', Send, New document, or blank editor areas) and tap their exact (x, y) pixel coordinates scaled to screenWidth x screenHeight.\n"
        "GENERAL MOBILE RULES:\n"
        "- STRICT NO-BROWSER RULE: NEVER call open_website to open a browser unless the user explicitly asked for a browser, website, URL, or web search. Always use open_mobile_app so Quadris opens the installed app manually with cursor accessibility.\n"
        "- When typing a search query or URL into Chrome or any search box, set submit=true on type_text so Enter/Search runs immediately after typing.\n"
        "- If search text is already typed in the input box and results have not opened yet, call press_key with key='enter' (or key='search') or tap the matching Go/Search suggestion, then finish_task once search results appear.\n"
        "- ASK FIRST WHEN INCOMPLETE: You are Quadris itself, NOT a blind shortcut bot. Never rush to execute an incomplete or ambiguous command. "
        "If ANY request (email draft, message, call, document, reminder, or task) is missing key details (recipient, reason/content, date, sender/role, or target), "
        "STOP and call finish_task asking ONLY for the missing details instead of guessing or pasting raw prompt text.\n"
        "- Only call draft_email when all key details are already provided (or explicitly literal with 'saying'/'with body').\n"
        "- When the user explicitly asks to create a quick note in Notes/Keep, call create_note directly.\n"
        "- If the user said only 'open <app>', open only that app and immediately call finish_task on the next step.\n"
        "Choose EXACTLY ONE next tool call using draft_email, create_note, open_mobile_app, click_text, tap_at (cx, cy from elements), double_tap, long_press, drag_path, draw_strokes, type_text, swipe, press_key, or finish_task."
        "\nRICH GESTURES & DRAWING: Use double_tap for zoom/double-tap actions, long_press (duration_ms 300-2500) for hold menus or selection, drag_path (start_x, start_y, end_x, end_y) for sliders/drag-and-drop/turn-based board games, and draw_strokes (strokes=[{points:[{x,y},...], duration_ms:260}]) to sketch shapes or diagrams on canvas/whiteboard apps."
        "\nPLAN-VERIFY-RECOVER LOOP: Check previous_steps for screen_changed=false or consecutive_no_change>=1. If the last step did not change the screen, do NOT repeat the exact same action—recover smartly by tapping exact screenshot coordinates, scrolling/swiping to reveal hidden targets, pressing back, or calling finish_task with a clear explanation."
        f"{mem_block}{spec_block}"
    )
    recent_no_change = [
        item for item in compact_history[-2:] if isinstance(item, dict) and item.get("screen_changed") is False
    ]
    payload_dict: dict[str, Any] = {
        "goal": goal,
        "current_screen": compact_screen,
        "installed_apps_sample": compact_apps,
        "previous_steps": compact_history,
    }
    if len(recent_no_change) >= 2:
        payload_dict["recovery_hint"] = (
            "The last 2 actions did not change the screen. Choose a different recovery strategy "
            "(scroll/swipe, press back, different coordinate from screenshot, or finish_task safely)."
        )
    user_payload = json.dumps(payload_dict, ensure_ascii=False)
    user_message: dict[str, Any] = {"role": "user", "content": user_payload}
    if safe_shot_b64:
        user_message["image_base64"] = safe_shot_b64
        user_message["image_mime"] = safe_shot_mime

    step_decision, worker_key, _ = _resolve_router_and_worker(
        None,
        goal,
        has_image=bool(safe_shot_b64),
        is_mobile_step=True,
    )
    step_messages = [
        {"role": "system", "content": system_prompt},
        user_message,
    ]

    def _make_step_connector(model_id: str) -> Any:
        return create_connector(
            Settings(
                ai_provider=settings.ai_provider,
                cloud_model=model_id,
                history_limit=settings.history_limit,
                save_history_enabled=False,
                device_authorized=True,
            ),
            api_key_override=worker_key or None,
            model_override=model_id,
        )

    try:
        if safe_shot_b64:
            vision_conn = _make_step_connector(step_decision.assigned_model)
            response = vision_conn.chat(step_messages, tools=MOBILE_CONTROL_TOOLS)
        else:
            response, _, _ = run_with_worker_fallback(
                step_decision,
                step_messages,
                MOBILE_CONTROL_TOOLS,
                _make_step_connector,
            )
    except ConnectorError as exc:
        if not safe_shot_b64:
            return HTTPStatus.OK, {"ok": True, "result": {"ok": False, "error": str(exc)}}
        try:
            text_conn = _make_step_connector(step_decision.assigned_model)
            response = text_conn.chat(
                [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_payload},
                ],
                tools=MOBILE_CONTROL_TOOLS,
            )
        except ConnectorError as fallback_exc:
            return HTTPStatus.OK, {"ok": True, "result": {"ok": False, "error": str(fallback_exc)}}

    if response.tool_request is None:
        return HTTPStatus.OK, {
            "ok": True,
            "result": {
                "ok": True,
                "action": "finish_task",
                "arguments": {},
                "needs_confirmation": False,
                "reply": response.text or "Done.",
            },
        }

    raw_action = response.tool_request.name
    raw_args = dict(response.tool_request.arguments or {})
    valid, clean_args, err = _validate_mobile_action(raw_action, raw_args, compact_screen)
    if not valid:
        return HTTPStatus.OK, {"ok": True, "result": {"ok": False, "error": err}}

    candidate_sig = f"{raw_action}: {json.dumps(clean_args, ensure_ascii=False, sort_keys=True)}"
    compact_args_sig = json.dumps(clean_args, ensure_ascii=False, separators=(",", ":"))
    if (
        raw_action != "finish_task"
        and len(recent_no_change) >= 2
        and all(str(item.get("action", "")).startswith(f"{raw_action}:") for item in recent_no_change)
        and all(
            compact_args_sig in str(item.get("action", "")).replace(" ", "")
            or str(item.get("action", "")) == candidate_sig
            for item in recent_no_change
        )
    ):
        stuck_reply = (
            f"Stopped safely after '{raw_action}' left the screen unchanged twice in a row. "
            "Please check the screen and tell me how you want to continue."
        )
        return HTTPStatus.OK, {
            "ok": True,
            "result": {
                "ok": True,
                "action": "finish_task",
                "arguments": {"summary": stuck_reply},
                "needs_confirmation": False,
                "reply": stuck_reply,
            },
        }

    if raw_action == "finish_task":
        return HTTPStatus.OK, {
            "ok": True,
            "result": {
                "ok": True,
                "action": "finish_task",
                "arguments": clean_args,
                "needs_confirmation": False,
                "reply": str(clean_args.get("summary") or "Task completed."),
            },
        }

    if raw_action == "draft_email" and not re.search(r"\b(?:saying|with\s+(?:body|text)|body\s*:)\b", goal, re.IGNORECASE):
        draft_topic = f"{clean_args.get('subject', '')} {clean_args.get('body', '')}".strip()
        draft_to = str(clean_args.get("to", "")).strip()
        missing_mail = find_missing_email_details(draft_topic, draft_to, goal)
        is_notice_mail = any(k in f"{goal} {draft_topic}".lower() for k in ("holiday", "leave", "closed"))
        if missing_mail and (not draft_to or is_notice_mail):
            ask_msg = build_email_detail_questions(str(clean_args.get("subject") or draft_topic), draft_to, goal)
            return HTTPStatus.OK, {
                "ok": True,
                "result": {
                    "ok": True,
                    "action": "finish_task",
                    "arguments": {"summary": ask_msg},
                    "needs_confirmation": False,
                    "reply": ask_msg,
                },
            }

    if raw_action == "type_text":
        fake_phone = find_unverified_phone_in_text(
            str(clean_args.get("text", "")),
            goal,
            memory_facts,
        )
        if fake_phone:
            return HTTPStatus.OK, {
                "ok": True,
                "result": {
                    "ok": True,
                    "action": "finish_task",
                    "arguments": {
                        "summary": f"Stopped before typing unverified number ({fake_phone}). Please share the exact phone number and tell me to remember it."
                    },
                    "needs_confirmation": False,
                    "reply": "I stopped before typing a number that was not in your message or saved memory. Please share the exact phone number and say 'remember this number'.",
                },
            }

    if (
        raw_action == "type_text"
        and re.search(
            r"\bquadris\b.*\b(?:script|explain|purpose|about|architecture|details)\b|"
            r"\b(?:script|explain|purpose|about|architecture|details)\b.*\bquadris\b",
            goal,
            re.IGNORECASE,
        )
        and len(str(clean_args.get("text", "")).strip()) < 80
    ):
        clean_args["text"] = build_quadris_script_document()

    needs_confirm = _is_sensitive_mobile_action(raw_action, clean_args) or _action_target_not_requested(
        goal, raw_action, clean_args
    )
    return HTTPStatus.OK, {
        "ok": True,
        "result": {
            "ok": True,
            "action": raw_action,
            "arguments": clean_args,
            "needs_confirmation": needs_confirm,
            "reply": "",
        },
    }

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


def _resolve_router_and_worker(
    settings_payload: dict[str, Any] | None,
    user_text: str,
    *,
    has_image: bool = False,
    is_mobile_step: bool = False,
) -> tuple[RouterDecision, str, str]:
    """Use API Key 1 (Router) to pick a worker model from API Key 2's Nemotron pool."""
    raw = settings_payload if isinstance(settings_payload, dict) else {}
    router_key = str(raw.get("session_router_api_key") or "").strip() or get_router_api_key()
    router_model = str(raw.get("router_model") or "").strip() or get_router_model()
    worker_key = (
        str(raw.get("session_api_key") or "").strip()
        or get_worker_api_key()
        or get_cloud_api_key()
    )
    raw_pool = str(raw.get("worker_models_text") or "").strip() or str(raw.get("cloud_model") or "").strip() or get_worker_models_env()
    pool = parse_worker_models_list(raw_pool)

    router_conn = None
    if router_key and router_model:
        try:
            router_conn = create_connector(
                Settings(ai_provider="cloud", cloud_model=router_model, save_history_enabled=False, device_authorized=True),
                api_key_override=router_key,
                model_override=router_model,
            )
        except ConnectorError:
            router_conn = None

    decision = route_request(
        user_text,
        has_image=has_image,
        is_mobile_step=is_mobile_step,
        router_connector=router_conn,
        worker_pool=pool,
    )
    return decision, worker_key, router_model


def _build_runtime_settings(payload: dict[str, Any] | None) -> Settings:
    raw = payload if isinstance(payload, dict) else {}
    has_any_key = bool(get_cloud_api_key() or get_router_api_key() or get_worker_api_key())
    provider = str(raw.get("ai_provider") or ("cloud" if has_any_key else "mock")).strip().lower()
    if provider == "ollama":
        provider = "cloud" if has_any_key else "mock"
    cloud_model = str(raw.get("cloud_model") or DEFAULT_CLOUD_MODEL).strip()
    router_model = str(raw.get("router_model") or get_router_model()).strip()
    worker_models_text = str(raw.get("worker_models_text") or get_worker_models_env()).strip()
    try:
        history_limit = max(1, int(raw.get("history_limit") or 20))
    except (TypeError, ValueError):
        history_limit = 20
    return Settings(
        ai_provider=provider,
        cloud_model=cloud_model,
        router_model=router_model,
        worker_models_text=worker_models_text,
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

    if method == "mobile_control_step":
        return _handle_mobile_control_step(args)

    if method == "sync_with_cloud":
        local_state = args[0] if args and isinstance(args[0], dict) else {}
        creds = args[1] if len(args) > 1 and isinstance(args[1], dict) else {}
        try:
            synced = sync_state_with_supabase(
                local_state,
                url_override=str(creds.get("supabase_url") or "").strip() or None,
                key_override=str(creds.get("supabase_key") or "").strip() or None,
                sync_id_override=str(creds.get("supabase_sync_id") or "").strip() or None,
            )
            return HTTPStatus.OK, {"ok": True, "result": {"ok": True, **synced}}
        except (SupabaseSyncError, SupabaseSyncSecurityError) as exc:
            return HTTPStatus.OK, {"ok": True, "result": {"ok": False, "error": str(exc)}}

    if method == "test_connection":
        payload = args[0] if args and isinstance(args[0], dict) else {}
        session_key = str(payload.get("session_api_key") or "").strip()
        old_key = os.environ.get("QUADRIS_CLOUD_API_KEY")
        if session_key:
            os.environ["QUADRIS_CLOUD_API_KEY"] = session_key
        try:
            draft = _build_runtime_settings(payload)
            if draft.ai_provider == "cloud" and not draft.cloud_model:
                decision, worker_key, router_model = _resolve_router_and_worker(payload, "hello")
                draft.cloud_model = decision.assigned_model
                try:
                    test_conn = create_connector(
                        draft,
                        api_key_override=worker_key or None,
                        model_override=decision.assigned_model,
                    )
                    resp = test_conn.chat([{"role": "user", "content": "Say ok."}], [])
                    reply_preview = str(resp.text or "OK").strip()[:60]
                    route_label = f"Router ({router_model})" if decision.used_llm_router and router_model else "Auto-Router"
                    message = f"Connected via {route_label} -> {decision.assigned_model} ({reply_preview})."
                    return HTTPStatus.OK, {"ok": True, "result": {"ok": True, "message": message}}
                except ConnectorError as exc:
                    return HTTPStatus.OK, {
                        "ok": True,
                        "result": {"ok": False, "message": f"Connection check failed: {exc}"},
                    }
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

    if is_retry_command(text):
        prior_command = resolve_retry_command(text, history)
        if prior_command is None:
            return HTTPStatus.OK, {
                "ok": True,
                "result": {
                    "ok": True,
                    "reply": "There is no previous command in this chat yet. Tell me what task you want me to run.",
                    "action_urls": [],
                    "tool_events": [],
                    "created_notes": [],
                    "learned_facts": [],
                    "usage": None,
                },
            }
        text = prior_command

    session_key = str(settings_payload.get("session_api_key") or "").strip()
    old_key = os.environ.get("QUADRIS_CLOUD_API_KEY")
    if session_key:
        os.environ["QUADRIS_CLOUD_API_KEY"] = session_key

    try:
        settings = _build_runtime_settings(settings_payload)
        raw_memory = args[3] if len(args) > 3 and isinstance(args[3], list) else settings_payload.get("memory_facts")
        incoming_facts: list[dict[str, Any]] = [
            item for item in raw_memory if isinstance(item, dict)
        ] if isinstance(raw_memory, list) else []
        newly_learned = extract_memory_facts(text)
        merged_map: dict[str, dict[str, Any]] = {
            str(item.get("key", "")): dict(item) for item in incoming_facts if item.get("key")
        }
        for item in newly_learned:
            merged_map[item["key"]] = item
        all_facts = list(merged_map.values())
        raw_past_chats = args[4] if len(args) > 4 and isinstance(args[4], list) else settings_payload.get("past_chats")
        past_chats = [
            item for item in raw_past_chats if isinstance(item, dict)
        ] if isinstance(raw_past_chats, list) else []
        memory_block = format_memory_context(all_facts, past_chats=past_chats)
        if "THE BOOK OF QUADRIS" not in settings.system_prompt:
            settings.system_prompt = f"{settings.system_prompt}\n\n{QUADRIS_IDENTITY_BOOK_BRIEF}"
        raw_device_mode = str(settings_payload.get("device_mode") or "").strip().lower()
        if raw_device_mode == "unlimited":
            settings.system_prompt = (
                f"{settings.system_prompt}\n\n"
                "CURRENT DEVICE MODE: UNLIMITED MODE. All Android permissions (cursor accessibility, screen reading, "
                "screenshots, overlay bar, microphone, notifications) are ENABLED. You have full device control."
            )
        elif raw_device_mode == "limited":
            settings.system_prompt = (
                f"{settings.system_prompt}\n\n"
                "CURRENT DEVICE MODE: LIMITED MODE (restricted Android board or Accessibility not yet granted). "
                "Cursor control and screen screenshots are currently unavailable, while chat, memory, voice, Telugu STT, "
                "Gmail drafts, notes, and direct native app launching work. If asked for cursor/screen control, say you "
                "are in Limited Mode and they can grant Accessibility in Menu -> Devices to upgrade to Unlimited Mode."
            )
        if needs_quadris_spec(text) and "QUADRIS PIN-TO-PIN IDENTITY" not in settings.system_prompt:
            settings.system_prompt = f"{settings.system_prompt}\n\n{QUADRIS_PIN_TO_PIN_SPEC}"
        if memory_block:
            settings.system_prompt = f"{settings.system_prompt}\n\n{memory_block}"

        custom_apps = _parse_mobile_apps_setting(settings_payload.get("allowed_mobile_apps_text"))
        action_urls: list[str] = []
        tool_events: list[dict[str, str]] = []
        created_notes: list[dict[str, str]] = []

        mobile_match = _extract_mobile_open_target(text, custom_apps)
        rule_req = match_rule_command(text, settings, memory_facts=all_facts)

        if is_diagram_request(text):
            diag_title = derive_diagram_title(text)
            diag_svg: str | None = None
            diag_caption = ""
            if settings.ai_provider == "cloud":
                try:
                    _, worker_key, _ = _resolve_router_and_worker(settings_payload, text)
                    diag_conn = create_connector(settings, api_key_override=worker_key or None)
                    diag_resp = diag_conn.chat(
                        [
                            {
                                "role": "system",
                                "content": "You are Quadris Vector Designer. Output one clean, valid standalone SVG diagram and a short caption.",
                            },
                            {"role": "user", "content": build_diagram_prompt(text)},
                        ],
                        [],
                    )
                    diag_svg, diag_caption = extract_svg_and_caption(str(diag_resp.text or ""))
                except Exception:
                    diag_svg = None
            if not diag_svg:
                diag_svg = build_fallback_diagram_svg(text)
                if not diag_caption:
                    diag_caption = f"Here is your vector diagram for {diag_title}."
            elif not diag_caption:
                diag_caption = f"Created diagram: {diag_title}."
            tool_events.append({"tool": "generate_diagram", "status": "ok", "detail": diag_title})
            return HTTPStatus.OK, {
                "ok": True,
                "result": {
                    "ok": True,
                    "reply": diag_caption,
                    "action_urls": [],
                    "tool_events": tool_events,
                    "created_notes": [],
                    "diagrams": [{"title": diag_title, "svg": diag_svg}],
                    "learned_facts": newly_learned,
                    "usage": None,
                },
            }

        prev_assistant = ""
        prev_user = ""
        for idx in range(len(history) - 1, -1, -1):
            item = history[idx]
            if not isinstance(item, dict):
                continue
            r = str(item.get("role", "")).lower()
            if not prev_assistant and r == "assistant":
                prev_assistant = str(item.get("content", ""))
            elif prev_assistant and not prev_user and r == "user":
                prev_user = str(item.get("content", ""))
                break

        if "please share a few quick details:" in prev_assistant.lower() and prev_user:
            orig_brief = detect_brief_email_draft_request(prev_user) or {"topic": "", "recipient": ""}
            if is_email_draft_cancel(text):
                msg = "Cancelled the Gmail draft."
                tool_events.append({"tool": "draft_email", "status": "cancelled", "detail": msg})
                return HTTPStatus.OK, {
                    "ok": True,
                    "result": {
                        "ok": True,
                        "reply": msg,
                        "action_urls": [],
                        "tool_events": tool_events,
                        "created_notes": [],
                        "learned_facts": newly_learned,
                        "usage": None,
                    },
                }
            extracted_to = extract_email_address(text) or orig_brief.get("recipient", "")
            if extracted_to and "@" not in extracted_to:
                resolved_mem = resolve_recipient_from_memory(extracted_to, all_facts)
                extracted_to = resolved_mem or ""
            details_txt = "" if is_email_draft_skip_details(text) else text
            subject, body = build_professional_email_draft(
                topic=orig_brief.get("topic", ""),
                details=details_txt,
                recipient=extracted_to,
            )
            if settings.ai_provider == "cloud":
                try:
                    composer = create_connector(settings)
                    ai_draft = composer.chat(
                        [
                            {
                                "role": "system",
                                "content": "Write a crisp, natural, professional email draft without copying the prompt verbatim.",
                            },
                            {
                                "role": "user",
                                "content": build_email_composer_prompt(
                                    orig_brief.get("topic", ""), details_txt, extracted_to
                                ),
                            },
                        ],
                        [],
                    )
                    if ai_draft.text:
                        subject, body = parse_ai_email_draft(ai_draft.text, subject)
                except Exception:
                    pass
            gmail_url = build_email_draft_url(to=extracted_to, subject=subject, body=body, provider="gmail")
            action_urls.append(gmail_url)
            msg = f"Opened Gmail with your polished draft.\n\nSubject: {subject}\n\n{body}"
            tool_events.append({"tool": "draft_email", "status": "ok", "detail": f"Drafted '{subject}'"})
            return HTTPStatus.OK, {
                "ok": True,
                "result": {
                    "ok": True,
                    "reply": msg,
                    "action_urls": action_urls,
                    "tool_events": tool_events,
                    "created_notes": [],
                    "learned_facts": newly_learned,
                    "usage": None,
                },
            }

        brief_email = detect_brief_email_draft_request(text)
        if brief_email is not None:
            raw_rec = brief_email.get("recipient", "")
            resolved_rec = raw_rec
            if raw_rec and "@" not in raw_rec:
                resolved_rec = resolve_recipient_from_memory(raw_rec, all_facts) or ""
            effective_rec = resolved_rec or raw_rec
            missing_details = find_missing_email_details(brief_email.get("topic", ""), effective_rec, text)
            if missing_details:
                questions = build_email_detail_questions(brief_email.get("topic", ""), effective_rec, text)
                tool_events.append(
                    {
                        "tool": "ask_email_details",
                        "status": "ok",
                        "detail": f"Asked for missing details: {', '.join(missing_details)}.",
                    }
                )
                return HTTPStatus.OK, {
                    "ok": True,
                    "result": {
                        "ok": True,
                        "reply": questions,
                        "action_urls": [],
                        "tool_events": tool_events,
                        "created_notes": [],
                        "learned_facts": newly_learned,
                        "usage": None,
                    },
                }
            direct_to = extract_email_address(effective_rec) or extract_email_address(text)
            subject, body = build_professional_email_draft(
                topic=brief_email.get("topic", ""),
                details=text,
                recipient=direct_to,
            )
            gmail_url = build_email_draft_url(to=direct_to, subject=subject, body=body, provider="gmail")
            action_urls.append(gmail_url)
            msg = f"Opened Gmail with your polished draft.\n\nSubject: {subject}\n\n{body}"
            tool_events.append({"tool": "draft_email", "status": "ok", "detail": f"Drafted '{subject}'"})
            return HTTPStatus.OK, {
                "ok": True,
                "result": {
                    "ok": True,
                    "reply": msg,
                    "action_urls": action_urls,
                    "tool_events": tool_events,
                    "created_notes": [],
                    "learned_facts": newly_learned,
                    "usage": None,
                },
            }

        save_routine_req = parse_save_routine_command(text)
        start_macro_name = parse_start_macro_command(text)
        if start_macro_name is not None:
            msg = (
                f"Recording macro '{start_macro_name}'. Run the steps you want Quadris to remember, "
                "then say 'stop recording' to save it as a routine."
            )
            tool_events.append({"tool": "macro_record_start", "status": "ok", "detail": start_macro_name})
            return HTTPStatus.OK, {
                "ok": True,
                "result": {
                    "ok": True,
                    "reply": msg,
                    "action_urls": [],
                    "tool_events": tool_events,
                    "created_notes": [],
                    "learned_facts": newly_learned,
                    "usage": None,
                },
            }
        if is_stop_macro_command(text) or is_cancel_macro_command(text):
            macro_name = ""
            macro_steps: list[str] = []
            for item in history:
                if not isinstance(item, dict) or str(item.get("role", "")).lower() != "user":
                    continue
                content_s = str(item.get("content", "")).strip()
                maybe_start = parse_start_macro_command(content_s)
                if maybe_start is not None:
                    macro_name = maybe_start
                    macro_steps = []
                elif macro_name and not is_stop_macro_command(content_s) and not is_cancel_macro_command(content_s):
                    safe_step = sanitize_macro_step(content_s)
                    if safe_step:
                        macro_steps.append(safe_step)
            if macro_name and is_cancel_macro_command(text):
                return HTTPStatus.OK, {
                    "ok": True,
                    "result": {
                        "ok": True,
                        "reply": "Discarded macro recording.",
                        "action_urls": [],
                        "tool_events": [{"tool": "macro_record_cancel", "status": "ok", "detail": macro_name}],
                        "created_notes": [],
                        "learned_facts": newly_learned,
                        "usage": None,
                    },
                }
            if macro_name and macro_steps:
                msg = f"Saved macro '{macro_name}' ({len(macro_steps)} step(s)) as a routine. Say 'run routine {macro_name}' anytime."
                return HTTPStatus.OK, {
                    "ok": True,
                    "result": {
                        "ok": True,
                        "reply": msg,
                        "action_urls": [],
                        "tool_events": [{"tool": "macro_record_save", "status": "ok", "detail": macro_name}],
                        "created_notes": [],
                        "routine_saved": {"name": macro_name, "steps": macro_steps[:25]},
                        "learned_facts": newly_learned,
                        "usage": None,
                    },
                }
        if parse_organize_request(text) is not None:
            msg = (
                "Android restricts bulk moving files inside Downloads for privacy. "
                "Run 'organize my downloads' on the Windows Quadris desktop app to preview and organize safely."
            )
            tool_events.append({"tool": "organize_folder", "status": "blocked", "detail": msg})
            return HTTPStatus.OK, {
                "ok": True,
                "result": {
                    "ok": True,
                    "reply": msg,
                    "action_urls": [],
                    "tool_events": tool_events,
                    "created_notes": [],
                    "learned_facts": newly_learned,
                    "usage": None,
                },
            }
        if is_daily_brief_request(text):
            brief_text = build_daily_brief(
                reminders=settings_payload.get("reminders") if isinstance(settings_payload.get("reminders"), list) else [],
                routines=settings_payload.get("routines") if isinstance(settings_payload.get("routines"), list) else [],
                chats=past_chats,
                memory_facts=all_facts,
            )
            tool_events.append({"tool": "daily_brief", "status": "ok", "detail": "Compiled today's brief."})
            return HTTPStatus.OK, {
                "ok": True,
                "result": {
                    "ok": True,
                    "reply": brief_text,
                    "action_urls": [],
                    "tool_events": tool_events,
                    "created_notes": [],
                    "learned_facts": newly_learned,
                    "usage": None,
                },
            }
        explain_req = parse_explain_request(text)
        if explain_req is not None:
            if explain_req["source"] == "screen":
                screen_ctx = _sanitize_screen_context(settings_payload.get("screen_context"))
                screen_text = screen_ctx["summary_text"]
                shot_b64 = screen_ctx["screenshot_b64"]
                shot_mime = screen_ctx["screenshot_mime"]
                has_pwd = screen_ctx["has_password"]
                if not screen_text and not shot_b64:
                    if has_pwd:
                        msg = "I skipped reading this screen because a password field is visible for your privacy."
                    else:
                        msg = (
                            "I couldn't see your screen yet. On Android, complete the one-time Accessibility setup "
                            "in Menu -> Devices so I can see the screen automatically. "
                            "On Windows, run the Quadris desktop app."
                        )
                elif settings.ai_provider == "cloud":
                    prompt = build_explain_prompt(
                        screen_text,
                        source="screen",
                        language=explain_req["language"],
                        has_image=bool(shot_b64),
                    )
                    user_msg: dict[str, Any] = {"role": "user", "content": prompt}
                    if shot_b64:
                        user_msg["image_base64"] = shot_b64
                        user_msg["image_mime"] = shot_mime
                    try:
                        base_conn = create_connector(settings)
                        exp_conn = _resolve_vision_connector(base_conn, settings, bool(shot_b64))
                        exp_resp = exp_conn.chat([user_msg], [])
                        msg = str(exp_resp.text or "").strip()
                        if not msg:
                            msg = build_offline_explain_summary(screen_text, "screen")
                    except Exception:
                        if shot_b64 and screen_text:
                            try:
                                fallback_prompt = build_explain_prompt(
                                    screen_text,
                                    source="screen",
                                    language=explain_req["language"],
                                    has_image=False,
                                )
                                base_conn = create_connector(settings)
                                fb_resp = base_conn.chat([{"role": "user", "content": fallback_prompt}], [])
                                fb_text = str(fb_resp.text or "").strip()
                                msg = (
                                    f"{fb_text}\n\n(Note: Read on-screen UI text because the active Cloud model did not accept screenshots. Set QUADRIS_VISION_MODEL to a vision model for full visual image reading.)"
                                    if fb_text
                                    else build_offline_explain_summary(screen_text, "screen")
                                )
                            except Exception:
                                msg = build_offline_explain_summary(screen_text, "screen")
                        elif shot_b64:
                            msg = (
                                "I captured a screenshot, but the active Cloud model did not accept images. "
                                "Set QUADRIS_VISION_MODEL to a vision-capable model (or switch to a vision model) so I can describe screenshots."
                            )
                        else:
                            msg = build_offline_explain_summary(screen_text, "screen")
                else:
                    msg = build_offline_explain_summary(screen_text, "screen")
                if has_pwd and screen_text:
                    msg = f"{msg}\n\n(Screenshot skipped because a password field is visible on screen.)"
                tool_events.append({"tool": "see_screen", "status": "ok", "detail": "Inspected screen context."})
            else:
                clip_text = redact_sensitive_text(str(settings_payload.get("clipboard_text") or ""))
                if not clip_text:
                    msg = "Copy some text first (or click Explain Copied), then ask 'explain this'."
                elif settings.ai_provider == "cloud":
                    prompt = build_explain_prompt(clip_text, source="clipboard", language=explain_req["language"])
                    try:
                        exp_conn = create_connector(settings)
                        exp_resp = exp_conn.chat([{"role": "user", "content": prompt}], [])
                        msg = str(exp_resp.text or "").strip() or build_offline_explain_summary(clip_text, "clipboard")
                    except Exception:
                        msg = build_offline_explain_summary(clip_text, "clipboard")
                else:
                    msg = build_offline_explain_summary(clip_text, "clipboard")
                tool_events.append({"tool": "explain", "status": "ok", "detail": "Explained clipboard."})
            return HTTPStatus.OK, {
                "ok": True,
                "result": {
                    "ok": True,
                    "reply": msg,
                    "action_urls": [],
                    "tool_events": tool_events,
                    "created_notes": [],
                    "learned_facts": newly_learned,
                    "usage": None,
                },
            }
        if save_routine_req is not None:
            steps_txt = ", ".join(save_routine_req["steps"])
            msg = f"Saved routine '{save_routine_req['name']}' ({len(save_routine_req['steps'])} step(s)): {steps_txt}"
            tool_events.append({"tool": "save_routine", "status": "ok", "detail": msg})
            return HTTPStatus.OK, {
                "ok": True,
                "result": {
                    "ok": True,
                    "reply": msg,
                    "action_urls": [],
                    "tool_events": tool_events,
                    "created_notes": [],
                    "routine_saved": save_routine_req,
                    "learned_facts": newly_learned,
                    "usage": None,
                },
            }

        reminder_req = parse_reminder_command(text)
        if reminder_req is not None:
            due_short = str(reminder_req["due_at"])[:16].replace("T", " ")
            msg = f"Reminder set: '{reminder_req['title']}' at {due_short}."
            tool_events.append({"tool": "create_reminder", "status": "ok", "detail": msg})
            return HTTPStatus.OK, {
                "ok": True,
                "result": {
                    "ok": True,
                    "reply": msg,
                    "action_urls": [],
                    "tool_events": tool_events,
                    "created_notes": [],
                    "created_reminder": reminder_req,
                    "learned_facts": newly_learned,
                    "usage": None,
                },
            }

        run_routine_name = parse_run_routine_command(text)
        if run_routine_name is not None:
            known_routines = settings_payload.get("routines") if isinstance(settings_payload.get("routines"), list) else []
            found_routine = find_routine_by_name(known_routines, run_routine_name)
            if found_routine is None:
                msg = f"No saved routine matched '{run_routine_name}'."
                tool_events.append({"tool": "run_routine", "status": "error", "detail": msg})
                return HTTPStatus.OK, {
                    "ok": True,
                    "result": {
                        "ok": True,
                        "reply": msg,
                        "action_urls": [],
                        "tool_events": tool_events,
                        "created_notes": [],
                        "learned_facts": newly_learned,
                        "usage": None,
                    },
                }
            steps = list(found_routine.get("steps") or [])
            msg = f"Running routine '{found_routine['name']}' ({len(steps)} step(s))."
            tool_events.append({"tool": "run_routine", "status": "ok", "detail": msg})
            return HTTPStatus.OK, {
                "ok": True,
                "result": {
                    "ok": True,
                    "reply": msg,
                    "action_urls": [],
                    "tool_events": tool_events,
                    "created_notes": [],
                    "run_routine_steps": steps,
                    "run_routine_name": str(found_routine["name"]),
                    "learned_facts": newly_learned,
                    "usage": None,
                },
            }

        list_kind = parse_list_command(text)
        if list_kind is not None:
            msg = "Open Menu -> Routines to view and manage your saved routines and reminders."
            return HTTPStatus.OK, {
                "ok": True,
                "result": {
                    "ok": True,
                    "reply": msg,
                    "action_urls": [],
                    "tool_events": [],
                    "created_notes": [],
                    "open_modal": "routines",
                    "learned_facts": newly_learned,
                    "usage": None,
                },
            }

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
                    "learned_facts": newly_learned,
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
                    "learned_facts": newly_learned,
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
                    "learned_facts": newly_learned,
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
                    "learned_facts": newly_learned,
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
                    "learned_facts": newly_learned,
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
                raw_to = str(arguments.get("to", "")).strip()
                if raw_to and "@" not in raw_to:
                    resolved_to = resolve_recipient_from_memory(raw_to, all_facts)
                    raw_to = resolved_to or ""
                try:
                    url = build_email_draft_url(
                        to=raw_to,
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

        router_decision: RouterDecision | None = None
        used_worker_model = ""
        try:
            if settings.ai_provider == "cloud":
                router_decision, worker_key, _ = _resolve_router_and_worker(settings_payload, text)
                settings.cloud_model = router_decision.assigned_model
                connector = create_connector(
                    settings,
                    api_key_override=worker_key or None,
                    model_override=router_decision.assigned_model,
                )
                used_worker_model = router_decision.assigned_model
            else:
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
        brain._memory_facts = {
            str(item.get("key", "")): {
                "key": str(item.get("key", "")),
                "label": str(item.get("label", "")),
                "value": str(item.get("value", "")),
            }
            for item in all_facts
            if item.get("key") and item.get("value")
        }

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
                "learned_facts": newly_learned,
                "routed_model": used_worker_model,
                "router_info": router_decision.to_dict() if router_decision is not None else None,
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
