"""Multi-step Windows desktop control runner with privacy-guarded vision fallback."""

from __future__ import annotations

from collections.abc import Callable
import json
import threading
from typing import Any

from computer.apps import open_application
from computer.web import open_website
from computer.windows_control import (
    capture_screen_png_base64,
    click_screen,
    is_sensitive_label,
    move_cursor_smooth,
    press_key,
    read_active_window,
    scroll_screen,
    type_text_human,
)
from config.settings import Settings
from core.ai_connector import AIConnector, ConnectorError, ToolRequest
from safety.permissions import requires_confirmation, validate_tool_request

DEFAULT_MAX_DESKTOP_STEPS = 8

DESKTOP_AGENT_TOOLS: list[dict[str, Any]] = [
    {
        "name": "open_application",
        "description": "Open an approved desktop application from settings.",
        "parameters": {"name": {"type": "string", "required": True}},
    },
    {
        "name": "open_website",
        "description": "Open a safe http/https website URL in the browser.",
        "parameters": {"url": {"type": "string", "required": True}},
    },
    {
        "name": "move_cursor",
        "description": "Smoothly move the cursor to (x, y).",
        "parameters": {
            "x": {"type": "integer", "required": True},
            "y": {"type": "integer", "required": True},
        },
    },
    {
        "name": "click_screen",
        "description": "Move the cursor and click (x, y).",
        "parameters": {
            "x": {"type": "integer", "required": True},
            "y": {"type": "integer", "required": True},
            "button": {"type": "string", "required": False},
            "double": {"type": "boolean", "required": False},
            "label": {"type": "string", "required": False},
        },
    },
    {
        "name": "type_text",
        "description": "Type text naturally char-by-char without using clipboard paste.",
        "parameters": {
            "text": {"type": "string", "required": True},
            "press_enter": {"type": "boolean", "required": False},
        },
    },
    {
        "name": "press_key",
        "description": "Press an allowlisted keyboard key or safe shortcut.",
        "parameters": {"key": {"type": "string", "required": True}},
    },
    {
        "name": "scroll_screen",
        "description": "Scroll vertically up or down.",
        "parameters": {
            "amount": {"type": "integer", "required": False},
            "direction": {"type": "string", "required": False},
        },
    },
    {
        "name": "finish_task",
        "description": "Finish once the exact user request is completed.",
        "parameters": {"summary": {"type": "string", "required": True}},
    },
]

_SYSTEM_PROMPT = (
    "You are Quadris Desktop Control for Windows. "
    "Pick exactly ONE safe tool call per step to accomplish ONLY what the user asked. "
    "Never perform extra unrequested actions. Never run shells or terminals. "
    "Use the active window controls (and optional screenshot when provided on non-password screens) "
    "to move/click precisely, type naturally, press enter when searching, and call finish_task once done."
)


def _execute_desktop_step(
    tool_req: ToolRequest,
    settings: Settings,
    cancel_event: threading.Event | None = None,
) -> dict[str, Any]:
    name = tool_req.name
    args = tool_req.arguments
    if name == "open_application":
        return open_application(str(args.get("name", "")), settings=settings)
    if name == "open_website":
        return open_website(str(args.get("url", "")))
    if name == "move_cursor":
        return move_cursor_smooth(int(args["x"]), int(args["y"]))
    if name == "click_screen":
        return click_screen(
            int(args["x"]),
            int(args["y"]),
            button=str(args.get("button", "left")),
            double=bool(args.get("double", False)),
        )
    if name == "type_text":
        return type_text_human(
            str(args["text"]),
            press_enter=bool(args.get("press_enter", False)),
            cancel_event=cancel_event,
        )
    if name == "press_key":
        return press_key(str(args["key"]))
    if name == "scroll_screen":
        return scroll_screen(
            amount=int(args.get("amount", 4)),
            direction=str(args.get("direction", "down")),
        )
    return {"ok": False, "error": f"Unsupported desktop action '{name}'."}


def run_windows_multistep_task(
    goal: str,
    connector: AIConnector,
    settings: Settings,
    *,
    max_steps: int = DEFAULT_MAX_DESKTOP_STEPS,
    confirm_fn: Callable[[str, dict[str, Any]], bool] | None = None,
    cancel_event: threading.Event | None = None,
    screen_reader: Callable[[], dict[str, Any]] = read_active_window,
    screenshot_fn: Callable[..., str | None] = capture_screen_png_base64,
    step_executor: Callable[[ToolRequest, Settings, threading.Event | None], dict[str, Any]] = _execute_desktop_step,
    on_progress: Callable[[list[dict[str, str]]], None] | None = None,
) -> dict[str, Any]:
    """Execute a bounded multi-step Windows desktop workflow with privacy-guarded vision fallback."""
    clean_goal = str(goal or "").strip()
    if not clean_goal:
        return {"ok": False, "summary": "Goal cannot be empty.", "steps": []}

    history: list[dict[str, str]] = []
    step_records: list[dict[str, str]] = []
    prev_failed = False

    for step_idx in range(1, max(1, min(12, int(max_steps))) + 1):
        if cancel_event is not None and cancel_event.is_set():
            return {"ok": False, "cancelled": True, "summary": "Task stopped.", "steps": step_records}

        screen = screen_reader()
        has_password = bool(screen.get("hasPassword"))
        elements = list(screen.get("elements") or [])
        need_vision = (not has_password) and (len(elements) < 6 or prev_failed)
        screenshot_b64 = screenshot_fn(has_password=has_password) if need_vision else None

        user_payload = json.dumps(
            {
                "goal": clean_goal,
                "step": step_idx,
                "screen": {
                    "title": screen.get("title", ""),
                    "screenWidth": screen.get("screenWidth", 0),
                    "screenHeight": screen.get("screenHeight", 0),
                    "hasPassword": has_password,
                    "elements": elements[:40],
                },
                "history": history[-6:],
            },
            ensure_ascii=False,
        )
        user_msg: dict[str, Any] = {"role": "user", "content": user_payload}
        if screenshot_b64 and not has_password:
            user_msg["image_base64"] = screenshot_b64
            user_msg["image_mime"] = "image/png"

        messages: list[dict[str, Any]] = [
            {"role": "system", "content": _SYSTEM_PROMPT},
            user_msg,
        ]
        try:
            response = connector.chat(messages, DESKTOP_AGENT_TOOLS)
        except ConnectorError:
            if "image_base64" not in user_msg:
                summary = "Model error while planning desktop step."
                step_records.append({"label": f"Step {step_idx}: Plan", "status": "error", "detail": summary})
                return {"ok": False, "summary": summary, "steps": step_records}
            text_only_msg = {"role": "user", "content": user_payload}
            try:
                response = connector.chat(
                    [{"role": "system", "content": _SYSTEM_PROMPT}, text_only_msg],
                    DESKTOP_AGENT_TOOLS,
                )
            except Exception as exc:
                summary = f"Desktop step planning failed after text fallback: {exc}"
                step_records.append({"label": f"Step {step_idx}: Plan", "status": "error", "detail": summary})
                return {"ok": False, "summary": summary, "steps": step_records}
        except Exception as exc:
            summary = f"Desktop step planning failed: {exc}"
            step_records.append({"label": f"Step {step_idx}: Plan", "status": "error", "detail": summary})
            return {"ok": False, "summary": summary, "steps": step_records}

        if response.tool_request is None:
            summary = str(response.text or "Task finished.").strip()
            step_records.append({"label": f"Step {step_idx}: Reply", "status": "done", "detail": summary})
            if on_progress is not None:
                on_progress(list(step_records))
            return {"ok": True, "summary": summary, "steps": step_records}

        tool_req = response.tool_request
        if tool_req.name == "finish_task":
            summary = str(tool_req.arguments.get("summary", "Completed requested task.")).strip()
            step_records.append({"label": f"Step {step_idx}: Done", "status": "done", "detail": summary})
            if on_progress is not None:
                on_progress(list(step_records))
            return {"ok": True, "summary": summary, "steps": step_records}

        is_valid, reason = validate_tool_request(tool_req.name, tool_req.arguments, settings)
        if not is_valid:
            step_records.append({"label": f"Step {step_idx}: Blocked {tool_req.name}", "status": "error", "detail": reason})
            return {"ok": False, "summary": reason, "steps": step_records}

        needs_confirm = requires_confirmation(tool_req.name, tool_req.arguments) or (
            tool_req.name == "click_screen" and is_sensitive_label(str(tool_req.arguments.get("label", "")))
        )
        if needs_confirm:
            approved = bool(confirm_fn and confirm_fn(tool_req.name, tool_req.arguments))
            if not approved:
                cancel_msg = f"Cancelled sensitive desktop action '{tool_req.name}'."
                step_records.append({"label": f"Step {step_idx}: Cancelled {tool_req.name}", "status": "cancelled", "detail": cancel_msg})
                return {"ok": False, "cancelled": True, "summary": cancel_msg, "steps": step_records}

        result = step_executor(tool_req, settings, cancel_event)
        ok = bool(result.get("ok"))
        detail = str(result.get("message") or result.get("error") or ("Done" if ok else "Failed"))
        step_records.append(
            {
                "label": f"Step {step_idx}: {tool_req.name}",
                "status": "done" if ok else "error",
                "detail": detail,
            }
        )
        history.append({"action": tool_req.name, "ok": "true" if ok else "false", "detail": detail})
        prev_failed = not ok
        if on_progress is not None:
            on_progress(list(step_records))

    summary = f"Reached maximum of {max_steps} desktop steps."
    return {"ok": True, "summary": summary, "steps": step_records}
