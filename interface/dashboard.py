"""PyWebView JARVIS HUD frontend bridge and window launcher for Quadris."""

from __future__ import annotations

from collections.abc import Callable
from enum import Enum
import json
import os
from pathlib import Path
import sys
import threading
import time
from typing import Any
from urllib.parse import quote
import webbrowser

from config.settings import (
    REQUIRED_DESKTOP_PERMISSIONS,
    Settings,
    SettingsError,
    all_desktop_permissions_granted,
    default_desktop_permissions,
    get_cloud_api_key,
)
from computer.file_organizer import (
    apply_folder_organization,
    parse_organize_request,
    plan_folder_organization,
)
from computer.web import build_email_draft_url, build_search_url, normalize_website_url
from computer.windows_agent import run_windows_multistep_task
from computer.windows_hotkey import WindowsHotkeyListener, describe_hotkeys
from computer.windows_tray import (
    WindowsTrayIcon,
    is_start_with_windows_enabled,
    set_start_with_windows,
)
from computer.windows_control import (
    capture_screen_png_base64,
    get_windows_control_capabilities,
    move_cursor_smooth,
    press_key as win_press_key,
    read_active_window as win_read_active_window,
    read_clipboard_text,
    show_desktop_notification,
    type_text_human,
)
from core.ai_connector import create_connector
from core.brain import Brain, BrainReply
from core.daily_brief import build_daily_brief, is_daily_brief_request
from core.explain import (
    build_explain_prompt,
    build_offline_explain_summary,
    parse_explain_request,
    redact_sensitive_text,
)
from core.macro_recorder import (
    MacroRecorder,
    is_cancel_macro_command,
    is_stop_macro_command,
    parse_start_macro_command,
    sanitize_macro_step,
)
import re
from core.email_draft import (
    build_email_composer_prompt,
    build_email_detail_questions,
    build_professional_email_draft,
    detect_brief_email_draft_request,
    extract_email_address,
    is_email_draft_cancel,
    is_email_draft_skip_details,
    parse_ai_email_draft,
)
from core.memory import resolve_recipient_from_memory
from core.routines import (
    find_routine_by_name,
    parse_list_command,
    parse_reminder_command,
    parse_run_routine_command,
    parse_save_routine_command,
)
from database.database import (
    create_chat_session,
    delete_chat_session,
    delete_conversation_history,
    delete_reminder as db_delete_reminder,
    delete_routine as db_delete_routine,
    fetch_all_conversation,
    fetch_all_memory_facts,
    list_chat_sessions,
    list_reminders as db_list_reminders,
    list_routines as db_list_routines,
    mark_reminder_done as db_mark_reminder_done,
    rename_chat_session,
    save_conversation_message,
    upsert_memory_facts,
    upsert_reminder as db_upsert_reminder,
    upsert_routine as db_upsert_routine,
)
from database.supabase_sync import (
    SupabaseSyncError,
    SupabaseSyncSecurityError,
    is_supabase_configured,
    sync_state_with_supabase,
)
from interface.settings import (
    build_settings_from_payload,
    calculate_limit_summary,
    format_allowed_apps_text,
    persist_updated_settings,
    test_model_connection,
)
from safety.action_log import ActionLog
from safety.permissions import verify_access_password
from voice.recorder import PushToTalkRecorder, RecorderError
from voice.speech_to_text import SpeechToTextEngine, TranscriptionResult
from voice.wake_word import WindowsWakeWordListener

def _resolve_web_dir() -> Path:
    """Locate frontend web assets both from source and inside a PyInstaller bundle."""
    frozen_root = getattr(sys, "_MEIPASS", None)
    if frozen_root:
        bundled = Path(frozen_root) / "interface" / "web"
        if bundled.is_dir():
            return bundled
    return Path(__file__).resolve().parent / "web"


WEB_DIR = _resolve_web_dir()
INDEX_HTML_PATH = WEB_DIR / "index.html"
FLOATING_BAR_HTML_PATH = WEB_DIR / "floating_bar.html"

FLOATING_BAR_SIZES: dict[str, tuple[int, int]] = {
    "small": (460, 96),
    "medium": (680, 112),
    "large": (900, 128),
}


class AppStatus(str, Enum):
    """Visible operational states shown in the UI top bar."""

    READY = "Ready"
    LISTENING = "Listening"
    THINKING = "Thinking"
    ERROR = "Error"


DESKTOP_PERMISSION_ITEMS: tuple[dict[str, str], ...] = (
    {
        "key": "microphone",
        "title": "Microphone & Voice",
        "description": "Allow push-to-talk and hands-free voice commands.",
        "windows_uri": "ms-settings:privacy-microphone",
    },
    {
        "key": "cursor_accessibility",
        "title": "Cursor & UI Accessibility",
        "description": "Allow visible cursor movement, clicks, and typing in apps when you ask.",
        "windows_uri": "ms-settings:easeofaccess-cursorandpointersize",
    },
    {
        "key": "screen_fallback",
        "title": "See Screen & Screenshots",
        "description": "Allow reading active screen controls and RAM-only screenshots on non-password screens.",
        "windows_uri": "ms-settings:privacy",
    },
    {
        "key": "floating_bar",
        "title": "Floating Bottom Command Bar",
        "description": "Allow an always-on-top bottom command bar across desktop windows.",
        "windows_uri": "ms-settings:display",
    },
    {
        "key": "apps_folders",
        "title": "Installed Apps & Allowed Folders",
        "description": "Allow scanning installed apps and creating files inside allowed folders.",
        "windows_uri": "ms-settings:appsfeatures",
    },
    {
        "key": "notifications",
        "title": "Reminder Alerts & Notifications",
        "description": "Allow scheduled reminder notifications and status alerts.",
        "windows_uri": "ms-settings:notifications",
    },
)

WINDOWS_SETTINGS_URIS: dict[str, str] = {
    item["key"]: item["windows_uri"] for item in DESKTOP_PERMISSION_ITEMS
}


_VOICE_INTERRUPT_RE = re.compile(
    r"^(?:(?:(?:hey|ok(?:ay)?)\s+)?(?:quadris|qadris)[,:\s]*)?"
    r"(?:stop|wait|hold\s+on|pause|quiet|stop\s+talking|be\s+quiet|shut\s+up|cancel|aagu|aapey|ruko|chup|bas)"
    r"[\s.!?]*$",
    re.IGNORECASE,
)


def is_voice_interrupt_command(text: str) -> bool:
    """Return True when the user speaks a live voice interrupt word (EN/TE/HI)."""
    return bool(_VOICE_INTERRUPT_RE.fullmatch(str(text or "").strip()))


def format_model_label(settings: Settings) -> str:
    """Build a readable model label for the UI header."""
    if settings.ai_provider == "ollama":
        model_name = settings.ollama_model or "not selected"
        return f"Model: ollama ({model_name})"
    if settings.ai_provider == "cloud":
        return f"Model: cloud ({settings.cloud_model})"
    return f"Model: {settings.ai_provider}"


def format_confirmation_text(tool_name: str, arguments: dict[str, Any]) -> str:
    """Format an exact, plain-English action summary for confirmation."""
    if tool_name == "create_folder":
        return f"Allow Quadris to create this folder?\n\nPath: {arguments.get('path', '')}"
    if tool_name == "create_note":
        return (
            f"Allow Quadris to save this note inside your allowed folder?\n\n"
            f"Title: {arguments.get('title', 'Quadris Note')}\nContent: {arguments.get('content', '')}"
        )
    if tool_name == "scan_device_programs":
        return "Allow Quadris to scan installed desktop programs and audio devices on this PC?"
    args_preview = ", ".join(f"{k}={v!r}" for k, v in arguments.items())
    return f"Allow Quadris to run '{tool_name}'?\n\nArguments: {args_preview or '(none)'}"


class QuadrisBridge:
    """Python js_api bridge connecting the HTML/CSS/JS UI to Brain, Voice, Safety, and SQLite."""

    def __init__(
        self,
        settings: Settings,
        brain: Brain,
        action_log: ActionLog,
        recorder: PushToTalkRecorder | None = None,
        stt_engine: SpeechToTextEngine | None = None,
        config_path: Path | None = None,
        db_path: Path | None = None,
        emit_event: Callable[[dict[str, Any]], None] | None = None,
        connector_factory: Callable[[Settings], Any] | None = None,
        require_desktop_permissions: bool = False,
    ) -> None:
        """Initialize the thread-safe UI bridge."""
        self._settings = settings
        self._brain = brain
        self._action_log = action_log
        self._recorder = recorder or PushToTalkRecorder()
        self._stt_engine = stt_engine or SpeechToTextEngine(
            model_size=settings.stt_model_size,
            language_mode=settings.speech_language,
        )
        self._config_path = config_path
        self._db_path = db_path
        self._emit_override = emit_event
        self._connector_factory = connector_factory or create_connector

        self._window: Any | None = None
        self._floating_bar_window: Any | None = None
        self._floating_bar_visible = False
        self._floating_bar_size: tuple[int, int] = FLOATING_BAR_SIZES["medium"]
        self._web_mode = False
        self._lock = threading.Lock()
        self._unlocked = bool(settings.device_authorized)
        self._require_desktop_permissions = bool(require_desktop_permissions)
        self._busy = False
        self._status = AppStatus.READY
        self._request_counter = 0
        self._cancelled_requests: set[int] = set()
        self._stt_cancel_event = threading.Event()
        self._typing_cancel_event = threading.Event()
        self._windows_task_cancel_event = threading.Event()
        self._windows_wake_listener: WindowsWakeWordListener | None = None
        self._windows_hotkey_listener: WindowsHotkeyListener | None = None
        self._windows_tray_icon: WindowsTrayIcon | None = None
        self._macro_recorder = MacroRecorder()
        self._pending_email_draft: dict[str, str] | None = None
        self._confirm_counter = 0
        self._pending_confirms: dict[int, tuple[threading.Event, dict[str, bool]]] = {}

        if self._db_path is not None and self._brain.active_session_id is None:
            sessions = list_chat_sessions(self._db_path)
            if sessions:
                self._brain.set_active_session(sessions[0]["id"])
            else:
                created = create_chat_session(self._db_path, title="New Chat")
                self._brain.set_active_session(created["id"])

    @property
    def is_unlocked(self) -> bool:
        """Return True when the device has passed the access password check."""
        with self._lock:
            return self._unlocked

    @property
    def are_desktop_permissions_accepted(self) -> bool:
        """Return True when all required Windows permissions are explicitly granted."""
        return bool(
            self._settings.desktop_permissions_accepted
            and all_desktop_permissions_granted(self._settings.desktop_permissions)
        )

    def _require_unlocked(self) -> dict[str, Any] | None:
        """Return an error payload if the app is locked or awaiting Windows permissions."""
        if self._require_desktop_permissions and not self.are_desktop_permissions_accepted:
            return {"ok": False, "error": "Accept all required Windows permissions first."}
        if not self.is_unlocked:
            return {"ok": False, "error": "Locked. Enter the access password first."}
        return None

    def get_desktop_permissions_status(self) -> dict[str, Any]:
        """Return safe Windows permission acceptance state and checklist metadata."""
        perms = dict(self._settings.desktop_permissions)
        missing = [key for key in REQUIRED_DESKTOP_PERMISSIONS if not perms.get(key, False)]
        items = [
            {
                "key": item["key"],
                "title": item["title"],
                "description": item["description"],
                "granted": bool(perms.get(item["key"], False)),
            }
            for item in DESKTOP_PERMISSION_ITEMS
        ]
        return {
            "ok": True,
            "required": self._require_desktop_permissions,
            "accepted": self.are_desktop_permissions_accepted,
            "permissions": perms,
            "missing": missing,
            "items": items,
        }

    def accept_desktop_permissions(self, granted_map: dict[str, Any]) -> dict[str, Any]:
        """Persist Windows onboarding permission consent only after every item is approved."""
        if not isinstance(granted_map, dict):
            return {"ok": False, "error": "Permission choices must be provided as an object."}

        updated_perms = default_desktop_permissions()
        missing: list[str] = []
        for key in REQUIRED_DESKTOP_PERMISSIONS:
            is_granted = granted_map.get(key) is True
            updated_perms[key] = is_granted
            if not is_granted:
                missing.append(key)

        if missing:
            self._settings.desktop_permissions = updated_perms
            self._settings.desktop_permissions_accepted = False
            persist_updated_settings(self._settings, self._config_path, self._db_path)
            return {
                "ok": False,
                "error": "All required Windows permissions must be accepted before continuing.",
                "missing": missing,
                "accepted": False,
            }

        self._settings.desktop_permissions = updated_perms
        self._settings.desktop_permissions_accepted = True
        persist_updated_settings(self._settings, self._config_path, self._db_path)
        status = self.get_desktop_permissions_status()
        self._emit({"type": "desktop_permissions", **status})
        return status

    def open_windows_permission_settings(self, permission_key: str) -> dict[str, Any]:
        """Open an allowlisted Windows Settings page for a permission without using a shell."""
        clean_key = str(permission_key or "").strip().lower()
        uri = WINDOWS_SETTINGS_URIS.get(clean_key)
        if not uri:
            return {"ok": False, "message": "Unknown Windows permission settings page."}
        if sys.platform != "win32" or not hasattr(os, "startfile"):
            return {
                "ok": False,
                "message": f"Windows Settings shortcut ({uri}) is available only on Windows.",
            }
        try:
            os.startfile(uri)
        except OSError as exc:
            return {"ok": False, "message": f"Could not open Windows Settings: {exc}"}
        return {"ok": True, "message": "Opened Windows Settings."}

    def set_window(self, window: Any) -> None:
        """Attach the pywebview Window instance for pushing UI events."""
        self._window = window

    def set_floating_bar_window(self, bar_window: Any) -> None:
        """Attach the secondary always-on-top floating bottom command bar window."""
        self._floating_bar_window = bar_window

    def _screen_bounds(self) -> tuple[int, int]:
        caps = get_windows_control_capabilities()
        width = int(caps.get("screenWidth") or 1280)
        height = int(caps.get("screenHeight") or 720)
        return max(480, width), max(360, height)

    def _compute_bar_position(self, preset: str, width: int, height: int) -> tuple[int, int]:
        screen_w, screen_h = self._screen_bounds()
        clean = str(preset or "bottom").strip().lower()
        if clean == "top":
            return max(12, (screen_w - width) // 2), 18
        if clean == "left":
            return 16, max(18, (screen_h - height) // 2)
        if clean == "right":
            return max(16, screen_w - width - 16), max(18, (screen_h - height) // 2)
        return max(12, (screen_w - width) // 2), max(18, screen_h - height - 56)

    def start_floating_bar(self) -> dict[str, Any]:
        """Show the always-on-top Windows floating bottom command bar."""
        locked = self._require_unlocked()
        if locked is not None:
            return {"ok": False, "message": str(locked["error"])}
        bar = self._floating_bar_window
        if bar is None:
            return {"ok": False, "message": "Floating bar is available inside the Windows desktop app."}
        width, height = self._floating_bar_size
        pos_x, pos_y = self._compute_bar_position("bottom", width, height)
        try:
            if hasattr(bar, "resize"):
                bar.resize(width, height)
            if hasattr(bar, "move"):
                bar.move(pos_x, pos_y)
            if hasattr(bar, "show"):
                bar.show()
            self._floating_bar_visible = True
        except Exception as exc:
            return {"ok": False, "message": f"Could not show floating bar: {exc}"}
        return {"ok": True, "visible": True, "message": "Floating bottom bar enabled."}

    def toggle_floating_bar(self) -> dict[str, Any]:
        """Show or hide the Windows floating bottom command bar."""
        if self._floating_bar_visible:
            return self.stop_floating_bar()
        return self.start_floating_bar()

    def start_windows_hotkeys(self) -> dict[str, Any]:
        """Start system-wide Windows hotkeys (Alt+Q: Bottom Bar, Ctrl+Shift+Space: Mic)."""
        if self._windows_hotkey_listener is None:
            self._windows_hotkey_listener = WindowsHotkeyListener(
                on_toggle_bar=self._handle_hotkey_toggle_bar,
                on_toggle_mic=self._handle_hotkey_toggle_mic,
            )
        ok, message = self._windows_hotkey_listener.start()
        return {"ok": ok, "message": message, "hotkeys": describe_hotkeys()}

    def stop_windows_hotkeys(self) -> None:
        """Stop system-wide Windows hotkeys cleanly."""
        if self._windows_hotkey_listener is not None:
            self._windows_hotkey_listener.stop()
            self._windows_hotkey_listener = None

    def _handle_hotkey_toggle_bar(self) -> None:
        if self._require_unlocked() is None:
            self.toggle_floating_bar()

    def _handle_hotkey_toggle_mic(self) -> None:
        if self._require_unlocked() is None:
            self.toggle_microphone()

    def stop_floating_bar(self) -> dict[str, Any]:
        """Hide the Windows floating bottom command bar without closing the app."""
        bar = self._floating_bar_window
        self._floating_bar_visible = False
        if bar is None:
            return {"ok": False, "visible": False, "message": "Floating bar is not active."}
        try:
            if hasattr(bar, "hide"):
                bar.hide()
        except Exception as exc:
            return {"ok": False, "visible": False, "message": f"Could not hide floating bar: {exc}"}
        return {"ok": True, "visible": False, "message": "Floating bottom bar hidden."}

    def resize_floating_bar(self, preset_or_width: str | int, height: int | None = None) -> dict[str, Any]:
        """Resize the floating bottom command bar using a preset ('small', 'medium', 'large') or bounds."""
        bar = self._floating_bar_window
        if isinstance(preset_or_width, str) and preset_or_width.strip().lower() in FLOATING_BAR_SIZES:
            target_w, target_h = FLOATING_BAR_SIZES[preset_or_width.strip().lower()]
        else:
            try:
                raw_w = int(preset_or_width)
                raw_h = int(height if height is not None else self._floating_bar_size[1])
            except (TypeError, ValueError):
                return {"ok": False, "message": "Invalid floating bar size."}
            target_w = max(360, min(1280, raw_w))
            target_h = max(88, min(260, raw_h))
        self._floating_bar_size = (target_w, target_h)
        if bar is None:
            return {"ok": False, "message": "Floating bar is not available."}
        try:
            if hasattr(bar, "resize"):
                bar.resize(target_w, target_h)
        except Exception as exc:
            return {"ok": False, "message": f"Could not resize floating bar: {exc}"}
        return {"ok": True, "width": target_w, "height": target_h}

    def move_floating_bar(self, position_preset: str) -> dict[str, Any]:
        """Snap the floating bottom command bar to bottom, top, left, or right screen edge."""
        bar = self._floating_bar_window
        if bar is None:
            return {"ok": False, "message": "Floating bar is not available."}
        width, height = self._floating_bar_size
        pos_x, pos_y = self._compute_bar_position(position_preset, width, height)
        try:
            if hasattr(bar, "move"):
                bar.move(pos_x, pos_y)
        except Exception as exc:
            return {"ok": False, "message": f"Could not move floating bar: {exc}"}
        return {"ok": True, "x": pos_x, "y": pos_y, "position": str(position_preset).strip().lower()}

    def show_main_window(self) -> dict[str, Any]:
        """Bring the main Quadris desktop window back into view."""
        if self._window is None:
            return {"ok": False, "message": "Main window is not attached."}
        try:
            if hasattr(self._window, "show"):
                self._window.show()
            if hasattr(self._window, "restore"):
                self._window.restore()
        except Exception as exc:
            return {"ok": False, "message": f"Could not restore main window: {exc}"}
        return {"ok": True}

    def hide_main_window(self) -> dict[str, Any]:
        """Hide the main Quadris window neatly to the Windows system tray."""
        if self._window is None:
            return {"ok": False, "message": "Main window is not attached."}
        try:
            if hasattr(self._window, "hide"):
                self._window.hide()
        except Exception as exc:
            return {"ok": False, "message": f"Could not hide main window: {exc}"}
        return {"ok": True, "message": "Quadris minimized to tray (use Alt+Q or tray icon to reopen)."}

    def get_windows_startup_status(self) -> dict[str, Any]:
        """Return whether Quadris is configured to start automatically with Windows."""
        return {"ok": True, "enabled": is_start_with_windows_enabled()}

    def set_windows_startup(self, enabled: bool) -> dict[str, Any]:
        """Toggle the opt-in HKCU Run registry entry for starting Quadris with Windows."""
        locked = self._require_unlocked()
        if locked is not None:
            return {"ok": False, "enabled": is_start_with_windows_enabled(), "message": str(locked["error"])}
        return set_start_with_windows(bool(enabled))

    def start_windows_tray(self) -> dict[str, Any]:
        """Start the Windows notification-area system tray icon."""
        if self._windows_tray_icon is None:
            self._windows_tray_icon = WindowsTrayIcon(
                on_open_app=self.show_main_window,
                on_toggle_bar=self._handle_hotkey_toggle_bar,
                on_exit_app=self._exit_from_tray,
            )
        ok, message = self._windows_tray_icon.start()
        return {"ok": ok, "message": message}

    def stop_windows_tray(self) -> None:
        """Remove the Windows system tray icon cleanly."""
        if self._windows_tray_icon is not None:
            self._windows_tray_icon.stop()
            self._windows_tray_icon = None

    def _exit_from_tray(self) -> None:
        self.stop_windows_hotkeys()
        self.stop_windows_tray()
        self.stop_all()
        try:
            if self._floating_bar_window is not None:
                self._floating_bar_window.destroy()
            if self._window is not None:
                self._window.destroy()
        except Exception:
            pass

    def set_emit_override(self, emit_fn: Callable[[dict[str, Any]], None] | None) -> None:
        """Attach or replace an external event callback (used by local web server mode)."""
        self._emit_override = emit_fn

    def set_web_mode(self, enabled: bool) -> None:
        """Route browser URL openings to the active web browser (--web mode)."""
        flag = bool(enabled)
        self._web_mode = flag
        if flag and self._brain._tool_executor == self._brain._execute_default_handler:
            self._brain._tool_executor = self._execute_web_browser_tool
        elif not flag and self._brain._tool_executor == self._execute_web_browser_tool:
            self._brain._tool_executor = self._brain._execute_default_handler

    def _execute_web_browser_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Forward open_website/web_search to the connected browser tab in --web mode."""
        if tool_name == "open_website":
            try:
                url = normalize_website_url(str(arguments.get("url", "")))
            except ValueError as exc:
                return {"ok": False, "error": str(exc)}
            self._emit({"type": "open_url", "url": url})
            return {"ok": True, "url": url, "message": f"Opened website {url} in your browser."}

        if tool_name == "web_search":
            try:
                url = build_search_url(str(arguments.get("query", "")))
            except ValueError as exc:
                return {"ok": False, "error": str(exc)}
            self._emit({"type": "open_url", "url": url})
            return {
                "ok": True,
                "url": url,
                "message": f"Opened web search for '{str(arguments.get('query', '')).strip()}' in your browser.",
            }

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
            self._emit({"type": "open_url", "url": url})
            return {"ok": True, "url": url, "message": "Opened email draft in your browser."}

        result = self._brain._execute_default_handler(tool_name, arguments)
        if tool_name == "create_note" and result.get("ok"):
            self._emit(
                {
                    "type": "note_created",
                    "title": str(result.get("title", "Quadris Note")),
                    "content": str(result.get("content", "")),
                }
            )
        return result

    def _emit_to_floating_bar(self, payload: dict[str, Any]) -> None:
        bar = self._floating_bar_window
        if bar is None:
            return
        try:
            script = f"window.quadrisBarOnEvent && window.quadrisBarOnEvent({json.dumps(payload)});"
            if hasattr(bar, "run_js"):
                bar.run_js(script)
            else:
                bar.evaluate_js(script)
        except Exception:
            pass

    def _emit(self, payload: dict[str, Any]) -> None:
        """Push a JSON event to the frontend JS handler, floating bar, or test observer."""
        self._emit_to_floating_bar(payload)
        if self._emit_override is not None:
            self._emit_override(payload)
            return
        if self._window is None:
            return
        try:
            script = f"window.quadrisOnEvent({json.dumps(payload)});"
            if hasattr(self._window, "run_js"):
                self._window.run_js(script)
            else:
                self._window.evaluate_js(script)
        except Exception:
            pass

    def _set_status(self, status: AppStatus) -> None:
        """Update and broadcast operational status."""
        self._status = status
        self._emit({"type": "status", "status": status.value})

    def _set_busy(self, busy: bool) -> None:
        """Update and broadcast busy state (controls Send button)."""
        with self._lock:
            self._busy = bool(busy)
        self._emit({"type": "busy", "busy": bool(busy)})

    def get_initial_state(self) -> dict[str, Any]:
        """Return initial UI state once frontend initializes."""
        unlocked = self.is_unlocked
        perm_status = self.get_desktop_permissions_status()
        access_ready = unlocked and (not perm_status["required"] or perm_status["accepted"])
        return {
            "unlocked": unlocked,
            "desktop_permissions_required": perm_status["required"],
            "desktop_permissions_accepted": perm_status["accepted"],
            "desktop_permissions": perm_status["permissions"],
            "desktop_permission_items": perm_status["items"],
            "model_label": format_model_label(self._settings),
            "cloud_active": self._settings.ai_provider == "cloud",
            "status": self._status.value,
            "save_history_enabled": self._settings.save_history_enabled,
            "speech_language": self._settings.speech_language,
            "action_log": self._action_log.recent(limit=50) if access_ready else [],
            "active_session_id": self._brain.active_session_id if access_ready else None,
            "active_messages": self._brain.get_saved_history() if access_ready else [],
        }

    def unlock_app(self, password: str) -> dict[str, Any]:
        """Verify first-launch password and unlock the interface and tools."""
        if not verify_access_password(password):
            return {"ok": False, "message": "Incorrect access password."}

        with self._lock:
            self._unlocked = True
        self._settings.device_authorized = True
        persist_updated_settings(self._settings, self._config_path, self._db_path)
        self._emit({"type": "auth", "unlocked": True})
        self._emit({"type": "action_log", "entries": self._action_log.recent(limit=50)})
        return {"ok": True, "unlocked": True}

    def lock_app(self) -> dict[str, Any]:
        """Lock the assistant back behind the password gate."""
        self.stop_all()
        with self._lock:
            self._unlocked = False
        self._settings.device_authorized = False
        persist_updated_settings(self._settings, self._config_path, self._db_path)
        self._emit({"type": "auth", "unlocked": False})
        return {"ok": True, "unlocked": False}

    def request_user_confirmation(self, tool_name: str, arguments: dict[str, Any]) -> bool:
        """Ask the frontend confirmation sheet and wait for user approval (default No)."""
        return self._ask_confirmation_summary(format_confirmation_text(tool_name, arguments))

    def _ask_confirmation_summary(self, summary: str) -> bool:
        """Block the worker thread until the user resolves the confirmation modal."""
        wait_event = threading.Event()
        box: dict[str, bool] = {"approved": False}
        with self._lock:
            self._confirm_counter += 1
            confirm_id = self._confirm_counter
            self._pending_confirms[confirm_id] = (wait_event, box)

        self._emit({"type": "confirm_request", "confirm_id": confirm_id, "summary": summary})
        wait_event.wait()
        return box["approved"]

    def resolve_confirmation(self, confirm_id: int, approved: bool) -> dict[str, Any]:
        """Called by JS when the user clicks Yes or No on the confirmation sheet."""
        with self._lock:
            pair = self._pending_confirms.pop(int(confirm_id), None)
        if pair is None:
            return {"ok": False}
        wait_event, box = pair
        box["approved"] = bool(approved)
        wait_event.set()
        return {"ok": True}

    def send_message(self, user_text: str) -> dict[str, Any]:
        """Accept a non-empty chat message and run Brain.ask on a background thread."""
        locked = self._require_unlocked()
        if locked is not None:
            return locked

        cleaned = user_text.strip() if isinstance(user_text, str) else ""
        if not cleaned:
            return {"ok": False, "error": ""}

        with self._lock:
            if self._busy:
                return {"ok": False, "error": "Quadris is still finishing the previous request."}
            self._busy = True
            self._request_counter += 1
            req_id = self._request_counter

        self._emit({"type": "busy", "busy": True})
        self._set_status(AppStatus.THINKING)

        thread = threading.Thread(
            target=self._run_brain_turn,
            args=(req_id, cleaned),
            daemon=True,
        )
        thread.start()
        return {"ok": True, "request_id": req_id}

    def _handle_routine_or_reminder_chat(self, user_text: str) -> bool:
        """Intercept save/run/list routine and reminder chat commands cleanly."""
        save_req = parse_save_routine_command(user_text)
        if save_req is not None:
            saved = self.save_routine(save_req["name"], save_req["steps"])
            if saved.get("ok"):
                steps_txt = ", ".join(save_req["steps"])
                reply_txt = f"Saved routine '{save_req['name']}' ({len(save_req['steps'])} step(s)): {steps_txt}"
                self._emit({"type": "routines_updated", "routines": self.list_routines()})
                self._emit({"type": "chat_message", "sender": "Quadris", "text": reply_txt, "is_error": False})
                self._set_busy(False)
                self._set_status(AppStatus.READY)
                return True

        rem_req = parse_reminder_command(user_text)
        if rem_req is not None:
            added = self.add_reminder(rem_req["title"], rem_req["due_at"])
            if added.get("ok"):
                due_short = str(rem_req["due_at"])[:16].replace("T", " ")
                reply_txt = f"Reminder set: '{rem_req['title']}' at {due_short}."
                self._emit({"type": "reminders_updated", "reminders": self.list_reminders()})
                self._emit({"type": "chat_message", "sender": "Quadris", "text": reply_txt, "is_error": False})
                self._set_busy(False)
                self._set_status(AppStatus.READY)
                return True

        list_kind = parse_list_command(user_text)
        if list_kind == "routines":
            items = self.list_routines()
            if not items:
                reply_txt = "No saved routines yet. Say: 'save routine morning: open youtube; open gmail'."
            else:
                lines = [f"- {r['name']}: {' -> '.join(r.get('steps') or [])}" for r in items]
                reply_txt = "Saved routines:\n" + "\n".join(lines)
            self._emit({"type": "chat_message", "sender": "Quadris", "text": reply_txt, "is_error": False})
            self._set_busy(False)
            self._set_status(AppStatus.READY)
            return True

        if list_kind == "reminders":
            items = [r for r in self.list_reminders() if not r.get("done")]
            if not items:
                reply_txt = "No active reminders. Say: 'remind me in 10 minutes to drink water'."
            else:
                lines = [f"- {r['title']} ({str(r.get('due_at', ''))[:16].replace('T', ' ')})" for r in items]
                reply_txt = "Active reminders:\n" + "\n".join(lines)
            self._emit({"type": "chat_message", "sender": "Quadris", "text": reply_txt, "is_error": False})
            self._set_busy(False)
            self._set_status(AppStatus.READY)
            return True

        run_name = parse_run_routine_command(user_text)
        if run_name is not None:
            routine = find_routine_by_name(self.list_routines(), run_name)
            if routine is None:
                self._emit(
                    {
                        "type": "chat_message",
                        "sender": "Quadris",
                        "text": f"No saved routine matched '{run_name}'.",
                        "is_error": True,
                    }
                )
                self._set_busy(False)
                self._set_status(AppStatus.ERROR)
                return True
            steps = list(routine.get("steps") or [])
            summary_lines: list[str] = []
            step_records: list[dict[str, str]] = []
            for idx, step_cmd in enumerate(steps, 1):
                res = self._brain.ask(step_cmd)
                summary_lines.append(f"{idx}. {step_cmd} -> {res.text}")
                step_records.append(
                    {"label": f"Step {idx}: {step_cmd}", "status": "done" if res.ok else "error", "detail": res.text}
                )
            self._emit({"type": "task_steps", "goal": f"Run routine: {routine['name']}", "steps": step_records})
            self._emit({"type": "action_log", "entries": self._action_log.recent(limit=50)})
            self._emit(
                {
                    "type": "chat_message",
                    "sender": "Quadris",
                    "text": f"Ran routine '{routine['name']}':\n" + "\n".join(summary_lines),
                    "is_error": False,
                }
            )
            self._set_busy(False)
            self._set_status(AppStatus.READY)
            return True

        return False

    def get_windows_control_status(self) -> dict[str, Any]:
        """Return safe Windows cursor and screen-control availability details."""
        return get_windows_control_capabilities()

    def show_notification(self, title: str, body: str) -> dict[str, Any]:
        """Show a native Windows balloon/chime notification (or safe UI fallback)."""
        result = show_desktop_notification(title, body)
        if not result.get("native"):
            self._emit({"type": "notification", "title": str(title or "Quadris"), "body": str(body or "")})
        return result

    def set_windows_wake_word(self, enabled: bool) -> dict[str, Any]:
        """Start or stop the native RMS-gated 'Quadris' / 'Qadris' wake-word listener."""
        if not enabled:
            if self._windows_wake_listener is not None:
                self._windows_wake_listener.stop()
                self._windows_wake_listener = None
            return {"ok": True, "wakeEnabled": False, "message": "Wake word disabled."}

        locked = self._require_unlocked()
        if locked is not None:
            return {"ok": False, "wakeEnabled": False, "error": str(locked["error"])}

        if self._windows_wake_listener is None:
            self._windows_wake_listener = WindowsWakeWordListener(
                stt_engine=self._stt_engine,
                on_wake=self._on_windows_wake_detected,
                on_error=lambda msg: self._emit(
                    {"type": "chat_message", "sender": "Quadris", "text": msg, "is_error": True}
                ),
            )
        ok, message = self._windows_wake_listener.start()
        return {"ok": ok, "wakeEnabled": ok, "message": message}

    def _on_windows_wake_detected(self, inline_command: str) -> None:
        self._emit({"type": "wake_word", "command": inline_command})
        if inline_command:
            self.send_message(inline_command)
        elif not self._recorder.is_recording:
            self.toggle_microphone()

    def run_windows_task(self, goal: str) -> dict[str, Any]:
        """Execute a bounded multi-step Windows desktop workflow with privacy-guarded vision fallback."""
        locked = self._require_unlocked()
        if locked is not None:
            return {"ok": False, "error": str(locked["error"])}
        clean_goal = str(goal or "").strip()
        if not clean_goal:
            return {"ok": False, "error": "Task goal cannot be empty."}
        self._windows_task_cancel_event.clear()

        def _worker() -> None:
            self._set_busy(True)
            self._set_status(AppStatus.THINKING)
            result = run_windows_multistep_task(
                goal=clean_goal,
                connector=self._brain._connector,
                settings=self._settings,
                confirm_fn=self.request_user_confirmation,
                cancel_event=self._windows_task_cancel_event,
                on_progress=lambda steps: self._emit({"type": "task_steps", "goal": clean_goal, "steps": steps}),
            )
            self._emit({"type": "task_steps", "goal": clean_goal, "steps": result.get("steps") or []})
            self._emit(
                {
                    "type": "chat_message",
                    "sender": "Quadris",
                    "text": str(result.get("summary") or "Task finished."),
                    "is_error": not bool(result.get("ok")),
                }
            )
            self._set_busy(False)
            self._set_status(AppStatus.READY if result.get("ok") else AppStatus.ERROR)

        threading.Thread(target=_worker, daemon=True).start()
        return {"ok": True, "started": True}

    def run_windows_cursor_test(self) -> dict[str, Any]:
        """Smoothly glide the Windows cursor in a small diamond and return to start."""
        locked = self._require_unlocked()
        if locked is not None:
            return {"ok": False, "message": str(locked["error"])}
        caps = get_windows_control_capabilities()
        if not caps.get("available"):
            return {"ok": False, "message": str(caps.get("message") or "Available only on Windows.")}
        width = int(caps.get("screenWidth") or 0)
        height = int(caps.get("screenHeight") or 0)
        cx = int(caps.get("cursorX") or width // 2)
        cy = int(caps.get("cursorY") or height // 2)
        span = 60
        points = [
            (min(max(10, cx + span), max(10, width - 10)), cy),
            (cx, min(max(10, cy + span), max(10, height - 10))),
            (max(10, cx - span), cy),
            (cx, cy),
        ]
        for px, py in points:
            res = move_cursor_smooth(px, py, duration_ms=170, steps=16)
            if not res.get("ok"):
                return {"ok": False, "message": str(res.get("error") or "Cursor move failed.")}
        return {"ok": True, "message": f"Cursor test complete ({width}x{height})."}

    def _compose_polished_email(
        self,
        topic: str,
        details: str,
        recipient: str,
    ) -> tuple[str, str]:
        """Compose a polished human-style email using the active AI model or clean local template."""
        fallback_subject, fallback_body = build_professional_email_draft(
            topic=topic,
            details=details,
            recipient=recipient,
        )
        if self._settings.ai_provider == "mock":
            return fallback_subject, fallback_body
        prompt = build_email_composer_prompt(topic=topic, details=details, recipient=recipient)
        try:
            response = self._brain._connector.chat(
                [
                    {
                        "role": "system",
                        "content": "You write crisp, natural, professional emails without copying prompts verbatim.",
                    },
                    {"role": "user", "content": prompt},
                ],
                [],
            )
            ai_text = str(getattr(response, "text", "") or "").strip()
            if ai_text:
                subject, body = parse_ai_email_draft(ai_text, fallback_subject)
                if body:
                    return subject, body
        except Exception:
            pass
        return fallback_subject, fallback_body

    def _handle_interactive_email_draft(self, request_id: int, user_text: str) -> bool:
        """Ask for details on brief Gmail draft requests, then open Gmail and type naturally."""
        pending = self._pending_email_draft
        if pending is None:
            brief = detect_brief_email_draft_request(user_text)
            if brief is None:
                return False
            self._pending_email_draft = brief
            questions = build_email_detail_questions(brief.get("topic", ""), brief.get("recipient", ""))
            self._emit(
                {
                    "type": "task_steps",
                    "goal": user_text,
                    "steps": [
                        {"label": "Step 1: Ask for email details", "status": "done", "detail": "Waiting for user details before opening Gmail."}
                    ],
                }
            )
            self._emit({"type": "chat_message", "sender": "Quadris", "text": questions, "is_error": False})
            self._set_busy(False)
            self._set_status(AppStatus.READY)
            return True

        if is_email_draft_cancel(user_text):
            self._pending_email_draft = None
            self._emit({"type": "chat_message", "sender": "Quadris", "text": "Cancelled the Gmail draft.", "is_error": False})
            self._set_busy(False)
            self._set_status(AppStatus.READY)
            return True

        self._pending_email_draft = None
        topic = pending.get("topic", "")
        raw_recipient = pending.get("recipient", "")
        extracted_email = extract_email_address(user_text)
        recipient = extracted_email or raw_recipient
        if recipient and "@" not in recipient:
            resolved = resolve_recipient_from_memory(recipient, self._brain.get_memory_facts())
            if resolved:
                recipient = resolved
        if recipient and "@" not in recipient:
            recipient = ""

        details = "" if is_email_draft_skip_details(user_text) else user_text
        subject, body = self._compose_polished_email(topic=topic, details=details, recipient=recipient)
        steps: list[dict[str, str]] = [
            {"label": "Step 1: Compose polished email", "status": "done", "detail": f"Subject: {subject}"},
        ]

        if sys.platform == "win32" and not getattr(self, "_web_mode", False):
            compose_url = "https://mail.google.com/mail/?view=cm&fs=1"
            if recipient:
                compose_url += f"&to={quote(recipient)}"
            try:
                webbrowser.open(compose_url)
                steps.append({"label": "Step 2: Open Gmail Compose", "status": "done", "detail": compose_url})
            except Exception as exc:
                steps.append({"label": "Step 2: Open Gmail Compose", "status": "error", "detail": str(exc)})
            self._typing_cancel_event.clear()
            waited = 0.0
            while waited < 2.6 and not self._typing_cancel_event.is_set():
                time.sleep(0.1)
                waited += 0.1
            ctx = win_read_active_window(max_elements=10)
            if not ctx.get("hasPassword") and not self._typing_cancel_event.is_set():
                sub_res = type_text_human(subject, cancel_event=self._typing_cancel_event)
                tab_res = win_press_key("tab") if sub_res.get("ok") else {"ok": False}
                body_res = (
                    type_text_human(body, cancel_event=self._typing_cancel_event)
                    if tab_res.get("ok")
                    else {"ok": False, "error": "Typing stopped before body."}
                )
                typed_ok = bool(sub_res.get("ok") and body_res.get("ok"))
                steps.append(
                    {
                        "label": "Step 3: Type subject & body naturally",
                        "status": "done" if typed_ok else "error",
                        "detail": str(body_res.get("message") or body_res.get("error") or ""),
                    }
                )
                note_line = (
                    "Opened Gmail and typed the draft naturally (no clipboard paste)."
                    if typed_ok
                    else "Opened Gmail Compose. If the cursor was not inside the compose box, copy the draft below."
                )
            else:
                note_line = "Opened Gmail Compose. Typing paused for safety; review the draft below."
        else:
            gmail_url = build_email_draft_url(to=recipient, subject=subject, body=body, provider="gmail")
            if getattr(self, "_web_mode", False):
                self._emit({"type": "open_url", "url": gmail_url})
            else:
                try:
                    webbrowser.open(gmail_url)
                except Exception:
                    pass
            steps.append({"label": "Step 2: Open Gmail draft", "status": "done", "detail": gmail_url})
            note_line = "Opened Gmail with the polished draft (live char-by-char typing runs on Windows)."

        self._action_log.record("draft_email", {"to": recipient, "subject": subject}, True, "ok", note_line)
        self._emit({"type": "action_log", "entries": self._action_log.recent(limit=50)})
        self._emit({"type": "task_steps", "goal": f"Draft Gmail: {topic or subject}", "steps": steps})
        if request_id not in self._cancelled_requests:
            draft_preview = f"{note_line}\n\nSubject: {subject}\n\n{body}"
            self._emit({"type": "chat_message", "sender": "Quadris", "text": draft_preview, "is_error": False})
        self._set_busy(False)
        self._set_status(AppStatus.READY)
        return True

    def explain_current_context(self, source: str = "clipboard", language: str = "auto") -> dict[str, Any]:
        """Explain copied clipboard text or non-password active screen context concisely."""
        locked = self._require_unlocked()
        if locked is not None:
            return {"ok": False, "error": str(locked["error"]), "explanation": ""}
        clean_source = "screen" if str(source or "").strip().lower() == "screen" else "clipboard"
        content_text = ""
        shot_b64: str | None = None
        if clean_source == "clipboard":
            clip = read_clipboard_text()
            if not clip.get("ok"):
                return {"ok": False, "explanation": str(clip.get("message") or "Clipboard is empty.")}
            content_text = redact_sensitive_text(str(clip.get("text") or ""))
        else:
            screen = win_read_active_window(max_elements=40)
            if not screen.get("ok"):
                return {"ok": False, "explanation": str(screen.get("error") or "Could not read screen.")}
            has_pwd = bool(screen.get("hasPassword"))
            elems = [str(e.get("label", "")).strip() for e in (screen.get("elements") or []) if str(e.get("label", "")).strip()]
            raw_screen = f"Window: {screen.get('title', 'Untitled')}\nControls: {', '.join(elems[:25])}"
            content_text = redact_sensitive_text(raw_screen)
            if not has_pwd:
                shot_b64 = capture_screen_png_base64(has_password=False)

        if self._settings.ai_provider == "mock":
            summary = build_offline_explain_summary(content_text, source=clean_source)
            return {"ok": True, "explanation": summary, "source": clean_source}

        prompt = build_explain_prompt(
            content_text,
            source=clean_source,
            language=language,
            has_image=bool(shot_b64),
        )
        user_msg: dict[str, Any] = {"role": "user", "content": prompt}
        if shot_b64:
            user_msg["image_base64"] = shot_b64
            user_msg["image_mime"] = "image/png"
        target_connector = self._brain._connector
        vision_override = os.environ.get("QUADRIS_VISION_MODEL", "").strip()
        if shot_b64 and vision_override and self._settings.ai_provider == "cloud":
            try:
                vision_settings = Settings(
                    ai_provider="cloud",
                    cloud_model=vision_override,
                    history_limit=self._settings.history_limit,
                    save_history_enabled=False,
                    device_authorized=True,
                )
                target_connector = self._connector_factory(vision_settings)
            except Exception:
                target_connector = self._brain._connector
        try:
            resp = target_connector.chat([user_msg], [])
            text_out = str(getattr(resp, "text", "") or "").strip()
            if text_out:
                return {"ok": True, "explanation": text_out, "source": clean_source}
        except Exception:
            if shot_b64:
                try:
                    fb_prompt = build_explain_prompt(
                        content_text,
                        source=clean_source,
                        language=language,
                        has_image=False,
                    )
                    resp = self._brain._connector.chat([{"role": "user", "content": fb_prompt}], [])
                    text_out = str(getattr(resp, "text", "") or "").strip()
                    if text_out:
                        note = (
                            "\n\n(Note: Read window UI text because the active Cloud model did not accept screenshots. "
                            "Set QUADRIS_VISION_MODEL to a vision model for full visual image reading.)"
                        )
                        return {"ok": True, "explanation": text_out + note, "source": clean_source}
                except Exception:
                    pass
        return {
            "ok": True,
            "explanation": build_offline_explain_summary(content_text, source=clean_source),
            "source": clean_source,
        }

    def preview_organize_folder(self, folder_hint: str = "downloads") -> dict[str, Any]:
        """Return a safe non-destructive file organization preview for an allowed folder."""
        locked = self._require_unlocked()
        if locked is not None:
            return {"ok": False, "error": str(locked["error"]), "moves": [], "counts": {}}
        return plan_folder_organization(folder_hint, self._settings)

    def _handle_organize_folder_command(self, user_text: str) -> bool:
        """Preview file grouping and ask explicit Allow/Cancel confirmation before moving files."""
        folder_hint = parse_organize_request(user_text)
        if folder_hint is None:
            return False
        plan = plan_folder_organization(folder_hint, self._settings)
        if not plan.get("ok"):
            msg = str(plan.get("error") or "Could not inspect folder.")
            self._emit({"type": "chat_message", "sender": "Quadris", "text": msg, "is_error": True})
            self._set_busy(False)
            self._set_status(AppStatus.ERROR)
            return True
        if not plan.get("moves"):
            self._emit({"type": "chat_message", "sender": "Quadris", "text": str(plan["preview"]), "is_error": False})
            self._set_busy(False)
            self._set_status(AppStatus.READY)
            return True

        approved = self._ask_confirmation_summary(str(plan["preview"]))
        if not approved:
            msg = f"Cancelled organizing '{plan['folder']}'. No files were moved."
            self._action_log.record("organize_folder", {"folder": plan["folder"]}, False, "cancelled", msg)
            self._emit({"type": "action_log", "entries": self._action_log.recent(limit=50)})
            self._emit({"type": "chat_message", "sender": "Quadris", "text": msg, "is_error": False})
            self._set_busy(False)
            self._set_status(AppStatus.READY)
            return True

        res = apply_folder_organization(plan)
        ok = bool(res.get("ok"))
        detail = str(res.get("message") or res.get("error") or "Done.")
        self._action_log.record("organize_folder", {"folder": plan["folder"]}, True, "ok" if ok else "error", detail)
        self._emit({"type": "action_log", "entries": self._action_log.recent(limit=50)})
        self._emit(
            {
                "type": "task_steps",
                "goal": user_text,
                "steps": [
                    {"label": "Step 1: Preview file groups", "status": "done", "detail": f"{len(plan['moves'])} file(s) matched"},
                    {"label": "Step 2: User approved moves", "status": "done", "detail": "Confirmed"},
                    {"label": "Step 3: Move into subfolders", "status": "done" if ok else "error", "detail": detail},
                ],
            }
        )
        self._emit({"type": "chat_message", "sender": "Quadris", "text": detail, "is_error": not ok})
        self._set_busy(False)
        self._set_status(AppStatus.READY if ok else AppStatus.ERROR)
        return True

    def get_macro_recording_status(self) -> dict[str, Any]:
        """Return active teach-by-demonstration macro recording state."""
        return {"ok": True, **self._macro_recorder.status()}

    def _handle_macro_recording_command(self, user_text: str) -> bool:
        """Start, stop, or cancel macro recording and capture steps while active."""
        start_name = parse_start_macro_command(user_text)
        if start_name is not None:
            self._macro_recorder.start(start_name)
            msg = (
                f"Recording macro '{start_name}'. Run the steps you want Quadris to remember, "
                "then say 'stop recording' to save it as a routine."
            )
            self._emit({"type": "chat_message", "sender": "Quadris", "text": msg, "is_error": False})
            self._set_busy(False)
            self._set_status(AppStatus.READY)
            return True

        if self._macro_recorder.is_recording and is_cancel_macro_command(user_text):
            self._macro_recorder.cancel()
            self._emit({"type": "chat_message", "sender": "Quadris", "text": "Discarded macro recording.", "is_error": False})
            self._set_busy(False)
            self._set_status(AppStatus.READY)
            return True

        if self._macro_recorder.is_recording and is_stop_macro_command(user_text):
            stopped = self._macro_recorder.stop()
            name = str(stopped.get("name", ""))
            steps = list(stopped.get("steps") or [])
            if not steps:
                msg = f"Stopped recording '{name}', but no steps were recorded."
                self._emit({"type": "chat_message", "sender": "Quadris", "text": msg, "is_error": True})
            else:
                saved = self.save_routine(name, steps)
                if saved.get("ok"):
                    self._emit({"type": "routines_updated", "routines": self.list_routines()})
                    msg = f"Saved macro '{name}' ({len(steps)} step(s)) as a routine. Say 'run routine {name}' anytime."
                    self._emit({"type": "chat_message", "sender": "Quadris", "text": msg, "is_error": False})
                else:
                    msg = str(saved.get("error") or "Could not save macro routine.")
                    self._emit({"type": "chat_message", "sender": "Quadris", "text": msg, "is_error": True})
            self._set_busy(False)
            self._set_status(AppStatus.READY)
            return True

        if self._macro_recorder.is_recording:
            self._macro_recorder.record_step(user_text)
        return False

    def get_daily_brief(self) -> dict[str, Any]:
        """Build today's brief from local reminders, routines, chats, and memory facts."""
        locked = self._require_unlocked()
        if locked is not None:
            return {"ok": False, "error": str(locked["error"]), "brief": ""}
        brief = build_daily_brief(
            reminders=self.list_reminders(),
            routines=self.list_routines(),
            chats=self.list_chats(),
            memory_facts=self.get_memories(),
        )
        return {"ok": True, "brief": brief}

    def _run_brain_turn(self, request_id: int, user_text: str) -> None:
        """Run Brain.ask off the UI thread and push reply + action log back to JS."""
        if self._handle_macro_recording_command(user_text):
            return
        if self._handle_organize_folder_command(user_text):
            return
        if is_daily_brief_request(user_text):
            brief_res = self.get_daily_brief()
            text_out = str(brief_res.get("brief") or brief_res.get("error") or "No brief available.")
            self._emit({"type": "task_steps", "goal": user_text, "steps": [{"label": "Step 1: Compile today's brief", "status": "done", "detail": "Checked reminders, routines, chats, and memory."}]})
            self._emit({"type": "chat_message", "sender": "Quadris", "text": text_out, "is_error": not bool(brief_res.get("ok"))})
            self._set_busy(False)
            self._set_status(AppStatus.READY)
            return
        explain_req = parse_explain_request(user_text)
        if explain_req is not None:
            exp_res = self.explain_current_context(explain_req["source"], explain_req["language"])
            msg_out = str(exp_res.get("explanation") or exp_res.get("error") or "Could not explain.")
            self._emit({"type": "task_steps", "goal": user_text, "steps": [{"label": f"Step 1: Explain {explain_req['source']}", "status": "done" if exp_res.get("ok") else "error", "detail": "Redacted secrets before analysis."}]})
            self._emit({"type": "chat_message", "sender": "Quadris", "text": msg_out, "is_error": not bool(exp_res.get("ok"))})
            self._set_busy(False)
            self._set_status(AppStatus.READY)
            return
        if self._handle_routine_or_reminder_chat(user_text):
            return
        if self._handle_interactive_email_draft(request_id, user_text):
            return
        try:
            reply: BrainReply = self._brain.ask(user_text)
        except Exception as exc:
            self._set_busy(False)
            self._emit({"type": "action_log", "entries": self._action_log.recent(limit=50)})
            if request_id not in self._cancelled_requests:
                self._emit(
                    {
                        "type": "chat_message",
                        "sender": "Quadris",
                        "text": f"Something went wrong: {exc}",
                        "is_error": True,
                    }
                )
                self._set_status(AppStatus.ERROR)
            return

        self._emit({"type": "action_log", "entries": self._action_log.recent(limit=50)})
        executed_steps: list[dict[str, str]] = []
        for idx, rec in enumerate(reply.tool_results, 1):
            arg_str = ", ".join(f"{k}={v}" for k, v in rec.arguments.items())
            step_title = f"Step {idx}: {rec.tool_name}({arg_str})" if arg_str else f"Step {idx}: {rec.tool_name}"
            step_status = "done" if rec.ok else ("cancelled" if not rec.approved else "error")
            executed_steps.append(
                {"label": step_title, "status": step_status, "detail": rec.output}
            )
        if not executed_steps:
            executed_steps.append(
                {
                    "label": "Step 1: Generate reply",
                    "status": "done" if reply.ok else "error",
                    "detail": reply.text,
                }
            )
        self._emit({"type": "task_steps", "goal": user_text, "steps": executed_steps})
        if request_id in self._cancelled_requests:
            self._set_busy(False)
            self._set_status(AppStatus.READY)
            return

        self._set_busy(False)
        if not reply.ok:
            self._emit(
                {
                    "type": "chat_message",
                    "sender": "Quadris",
                    "text": reply.text,
                    "is_error": True,
                }
            )
            self._set_status(AppStatus.ERROR)
            return

        self._emit(
            {
                "type": "chat_message",
                "sender": "Quadris",
                "text": reply.text,
                "is_error": False,
            }
        )
        self._set_status(AppStatus.READY)

    def toggle_microphone(self) -> dict[str, Any]:
        """Start push-to-talk recording if off, or stop and transcribe in background if on."""
        locked = self._require_unlocked()
        if locked is not None:
            return locked

        if not self._recorder.is_recording:
            if hasattr(self._recorder, "set_on_auto_stop"):
                self._recorder.set_on_auto_stop(self._handle_recorder_auto_stop)
            try:
                self._recorder.start()
            except RecorderError as exc:
                self._emit({"type": "recording", "active": False})
                self._emit(
                    {
                        "type": "chat_message",
                        "sender": "Quadris",
                        "text": str(exc),
                        "is_error": True,
                    }
                )
                self._set_status(AppStatus.ERROR)
                return {"ok": False, "recording": False, "error": str(exc)}

            self._emit({"type": "recording", "active": True})
            self._set_status(AppStatus.LISTENING)
            return {"ok": True, "recording": True}

        return self._finish_microphone_capture()

    def _handle_recorder_auto_stop(self) -> None:
        """Stop recording and auto-send transcription after 5s trailing silence."""
        if self._recorder.is_recording:
            self._finish_microphone_capture()

    def _finish_microphone_capture(self) -> dict[str, Any]:
        """Stop recording and transcribe captured RAM audio asynchronously."""
        if hasattr(self._recorder, "set_on_auto_stop"):
            self._recorder.set_on_auto_stop(None)
        self._emit({"type": "recording", "active": False})
        audio_array = self._recorder.stop_array()
        self._stt_cancel_event.clear()
        with self._lock:
            self._request_counter += 1
            req_id = self._request_counter

        self._set_status(AppStatus.THINKING)
        self._stt_engine.transcribe_async(
            audio_array,
            on_result=lambda res: self._on_stt_result(req_id, res),
            on_error=lambda err: self._on_stt_error(req_id, err),
            cancel_event=self._stt_cancel_event,
        )
        return {"ok": True, "recording": False, "request_id": req_id}

    def _on_stt_result(self, request_id: int, result: TranscriptionResult) -> None:
        """Send transcribed text into the input box and auto-submit on completion."""
        if request_id in self._cancelled_requests:
            self._set_status(AppStatus.READY)
            return
        if not result.ok:
            self._emit(
                {
                    "type": "chat_message",
                    "sender": "Quadris",
                    "text": result.reason,
                    "is_error": True,
                }
            )
            self._set_status(AppStatus.ERROR)
            return

        if is_voice_interrupt_command(result.text):
            self._emit({"type": "voice_interrupt", "text": result.text})
            self.stop_all()
            return
        self._emit({"type": "stt_text", "text": result.text, "auto_send": True})
        self._set_status(AppStatus.READY)

    def _on_stt_error(self, request_id: int, error_text: str) -> None:
        """Surface speech transcription errors in plain words."""
        if request_id in self._cancelled_requests:
            self._set_status(AppStatus.READY)
            return
        self._emit(
            {
                "type": "chat_message",
                "sender": "Quadris",
                "text": error_text,
                "is_error": True,
            }
        )
        self._set_status(AppStatus.ERROR)

    def stop_all(self) -> dict[str, Any]:
        """Cancel active recording, pending confirmations, and turns."""
        with self._lock:
            if self._request_counter > 0:
                self._cancelled_requests.add(self._request_counter)
            pending = list(self._pending_confirms.values())
            self._pending_confirms.clear()
            self._busy = False

        self._stt_cancel_event.set()
        self._typing_cancel_event.set()
        self._windows_task_cancel_event.set()
        if self._windows_wake_listener is not None:
            self._windows_wake_listener.stop()
            self._windows_wake_listener = None
        if self._recorder.is_recording:
            self._recorder.cancel()

        for wait_event, box in pending:
            box["approved"] = False
            wait_event.set()

        self._emit({"type": "recording", "active": False})
        self._emit({"type": "confirm_close"})
        self._emit({"type": "busy", "busy": False})
        self._set_status(AppStatus.READY)
        return {"ok": True}

    def set_save_history(self, enabled: bool) -> dict[str, Any]:
        """Toggle whether conversation history is saved to SQLite."""
        locked = self._require_unlocked()
        if locked is not None:
            return locked

        flag = bool(enabled)
        self._settings.save_history_enabled = flag
        self._brain.set_save_history_enabled(flag)
        persist_updated_settings(self._settings, self._config_path, self._db_path)
        self._emit(
            {
                "type": "state",
                "model_label": format_model_label(self._settings),
                "save_history_enabled": flag,
            }
        )
        return {"ok": True, "save_history_enabled": flag}

    def get_saved_history(self) -> list[dict[str, Any]]:
        """Return saved conversation history entries for viewing."""
        if not self.is_unlocked:
            return []
        return self._brain.get_saved_history()

    def list_chats(self) -> list[dict[str, Any]]:
        """List saved multi-chat sessions for the History browser."""
        if not self.is_unlocked or self._db_path is None:
            return []
        return list_chat_sessions(self._db_path)

    def create_new_chat(self, title: str = "New Chat") -> dict[str, Any]:
        """Create and switch to a brand-new empty chat session while retaining old chats & memory."""
        locked = self._require_unlocked()
        if locked is not None:
            return locked
        if self._db_path is None:
            self._brain.clear_history()
            return {"ok": True, "session_id": None, "title": title, "messages": []}
        created = create_chat_session(self._db_path, title=title)
        self._brain.set_active_session(created["id"])
        return {"ok": True, "session_id": created["id"], "title": created["title"], "messages": []}

    def switch_chat(self, session_id: str) -> dict[str, Any]:
        """Load an existing saved chat session so the user and model can continue it."""
        locked = self._require_unlocked()
        if locked is not None:
            return locked
        if self._db_path is None:
            return {"ok": False, "error": "No database configured."}
        sessions = list_chat_sessions(self._db_path)
        target = next((s for s in sessions if s["id"] == session_id), None)
        if target is None:
            return {"ok": False, "error": "Chat session not found."}
        self._brain.set_active_session(session_id)
        msgs = fetch_all_conversation(self._db_path, session_id=session_id)
        return {"ok": True, "session_id": session_id, "title": target["title"], "messages": msgs}

    def rename_chat(self, session_id: str, new_title: str) -> dict[str, Any]:
        """Rename a saved chat session."""
        locked = self._require_unlocked()
        if locked is not None:
            return locked
        if self._db_path is None:
            return {"ok": False, "error": "No database configured."}
        ok = rename_chat_session(self._db_path, session_id, new_title)
        return {"ok": ok, "error": "" if ok else "Could not rename chat."}

    def delete_chat(self, session_id: str) -> dict[str, Any]:
        """Delete a single chat session while keeping cross-chat memory & other chats."""
        locked = self._require_unlocked()
        if locked is not None:
            return locked
        if self._db_path is None:
            return {"ok": False, "error": "No database configured."}
        deleted = delete_chat_session(self._db_path, session_id)
        if not deleted:
            return {"ok": False, "error": "Chat session not found."}
        if self._brain.active_session_id == session_id:
            remaining = list_chat_sessions(self._db_path)
            if remaining:
                next_id = remaining[0]["id"]
                self._brain.set_active_session(next_id)
                msgs = fetch_all_conversation(self._db_path, session_id=next_id)
                return {"ok": True, "active_session_id": next_id, "messages": msgs}
            fresh = create_chat_session(self._db_path, title="New Chat")
            self._brain.set_active_session(fresh["id"])
            return {"ok": True, "active_session_id": fresh["id"], "messages": []}
        return {"ok": True, "active_session_id": self._brain.active_session_id, "messages": None}

    def get_memories(self) -> list[dict[str, Any]]:
        """Return all persisted cross-chat memory facts and contacts."""
        if not self.is_unlocked:
            return []
        return self._brain.get_memory_facts()

    def delete_memory(self, fact_key: str) -> dict[str, Any]:
        """Delete one saved memory fact."""
        locked = self._require_unlocked()
        if locked is not None:
            return locked
        ok = self._brain.delete_memory_fact(fact_key)
        return {"ok": ok}

    def rewind_chat_from_message(self, user_msg_index: int) -> dict[str, Any]:
        """Truncate the active chat from user_msg_index onward so an edited prompt can resend."""
        locked = self._require_unlocked()
        if locked is not None:
            return locked
        try:
            idx = int(user_msg_index)
        except (TypeError, ValueError):
            return {"ok": False, "error": "Invalid message index."}
        self._brain.rewind_to_user_message(idx)
        return {"ok": True, "messages": self._brain.get_saved_history()}

    def request_delete_history(self) -> dict[str, Any]:
        """Confirm with the user (default No) before deleting saved conversation history."""
        locked = self._require_unlocked()
        if locked is not None:
            return locked

        threading.Thread(target=self._delete_history_worker, daemon=True).start()
        return {"ok": True}

    def _delete_history_worker(self) -> None:
        """Ask confirmation and clear saved history if approved."""
        approved = self._ask_confirmation_summary("Delete all saved conversation history?")
        if not approved:
            return
        removed = self._brain.clear_saved_history()
        self._emit(
            {
                "type": "chat_message",
                "sender": "Quadris",
                "text": f"Deleted {removed} saved history message(s).",
                "is_error": False,
            }
        )

    def _build_usage_limits(self) -> dict[str, Any]:
        """Compute current Cloud API and Chat History usage counts and remaining percentages."""
        history_summary = calculate_limit_summary(
            len(self._brain.history),
            self._settings.history_limit,
        )
        raw_cloud = self._brain.cloud_usage_stats
        rate_limit = raw_cloud.get("rate_limit")
        rate_remaining = raw_cloud.get("rate_remaining")
        if rate_limit and rate_remaining is not None and int(rate_limit) > 0:
            cloud_limit = int(rate_limit)
            cloud_used = max(0, cloud_limit - max(0, int(rate_remaining)))
            source = "provider_headers"
        else:
            cloud_limit = self._settings.cloud_request_limit
            cloud_used = int(raw_cloud.get("requests_used") or 0)
            source = "local_budget"
        cloud_summary = calculate_limit_summary(cloud_used, cloud_limit)
        cloud_summary["total_units"] = int(raw_cloud.get("total_units") or 0)
        cloud_summary["source"] = source
        return {
            "cloud": cloud_summary,
            "history": history_summary,
        }

    def get_settings(self) -> dict[str, Any]:
        """Return settings shaped for the Settings form (never returning API secrets)."""
        locked = self._require_unlocked()
        if locked is not None:
            return locked

        data = self._settings.to_dict()
        data["allowed_apps_text"] = format_allowed_apps_text(self._settings.allowed_apps)
        data["cloud_key_configured"] = bool(get_cloud_api_key())
        data["supabase_configured"] = is_supabase_configured()
        data["usage_limits"] = self._build_usage_limits()
        data["desktop_permissions_required"] = self._require_desktop_permissions
        data["desktop_permissions_accepted"] = self.are_desktop_permissions_accepted
        data["desktop_permission_items"] = self.get_desktop_permissions_status()["items"]
        return data

    def list_routines(self) -> list[dict[str, Any]]:
        """Return saved quick routines from SQLite."""
        if not self.is_unlocked or self._db_path is None:
            return []
        return db_list_routines(self._db_path)

    def save_routine(self, name: str, steps: list[str] | str) -> dict[str, Any]:
        """Save or update a named quick routine."""
        locked = self._require_unlocked()
        if locked is not None:
            return locked
        if self._db_path is None:
            return {"ok": False, "error": "No database configured."}
        clean_name = str(name or "").strip()
        if isinstance(steps, str):
            raw_parts = [p.strip() for p in steps.replace(";", "\n").splitlines() if p.strip()]
        else:
            raw_parts = [str(p).strip() for p in (steps or []) if str(p).strip()]
        if not clean_name or not raw_parts:
            return {"ok": False, "error": "Routine name and at least one step are required."}
        slug = "".join(ch if ch.isalnum() else "_" for ch in clean_name.lower()).strip("_")[:48] or "routine"
        saved = db_upsert_routine(self._db_path, {"id": slug, "name": clean_name, "steps": raw_parts[:12]})
        return {"ok": True, "routine": saved, "routines": db_list_routines(self._db_path)}

    def delete_routine(self, routine_id: str) -> dict[str, Any]:
        """Delete a saved routine."""
        locked = self._require_unlocked()
        if locked is not None:
            return locked
        if self._db_path is None:
            return {"ok": False, "error": "No database configured."}
        ok = db_delete_routine(self._db_path, str(routine_id))
        return {"ok": ok, "routines": db_list_routines(self._db_path)}

    def list_reminders(self) -> list[dict[str, Any]]:
        """Return saved reminders from SQLite."""
        if not self.is_unlocked or self._db_path is None:
            return []
        return db_list_reminders(self._db_path)

    def add_reminder(self, title: str, due_at: str) -> dict[str, Any]:
        """Create a scheduled reminder in SQLite."""
        locked = self._require_unlocked()
        if locked is not None:
            return locked
        if self._db_path is None:
            return {"ok": False, "error": "No database configured."}
        import uuid as _uuid

        clean_title = str(title or "").strip()
        clean_due = str(due_at or "").strip()
        if not clean_title or not clean_due:
            return {"ok": False, "error": "Reminder title and due time are required."}
        saved = db_upsert_reminder(
            self._db_path,
            {"id": f"rem_{_uuid.uuid4().hex[:10]}", "title": clean_title[:160], "due_at": clean_due, "done": False},
        )
        return {"ok": True, "reminder": saved, "reminders": db_list_reminders(self._db_path)}

    def complete_reminder(self, reminder_id: str, done: bool = True) -> dict[str, Any]:
        """Toggle completion status on a reminder."""
        locked = self._require_unlocked()
        if locked is not None:
            return locked
        if self._db_path is None:
            return {"ok": False, "error": "No database configured."}
        ok = db_mark_reminder_done(self._db_path, str(reminder_id), bool(done))
        return {"ok": ok, "reminders": db_list_reminders(self._db_path)}

    def delete_reminder(self, reminder_id: str) -> dict[str, Any]:
        """Delete a reminder."""
        locked = self._require_unlocked()
        if locked is not None:
            return locked
        if self._db_path is None:
            return {"ok": False, "error": "No database configured."}
        ok = db_delete_reminder(self._db_path, str(reminder_id))
        return {"ok": ok, "reminders": db_list_reminders(self._db_path)}

    def sync_with_cloud(self, creds: dict[str, Any] | None = None) -> dict[str, Any]:
        """Synchronize local SQLite chat sessions, memory, routines, and reminders with Supabase."""
        locked = self._require_unlocked()
        if locked is not None:
            return locked

        raw_creds = creds if isinstance(creds, dict) else {}
        local_sessions: list[dict[str, Any]] = []
        local_facts: list[dict[str, Any]] = []
        local_routines: list[dict[str, Any]] = list(raw_creds.get("routines") or [])
        local_reminders: list[dict[str, Any]] = list(raw_creds.get("reminders") or [])
        if self._db_path is not None:
            for s in list_chat_sessions(self._db_path):
                msgs = fetch_all_conversation(self._db_path, session_id=s["id"])
                local_sessions.append(
                    {
                        "id": s["id"],
                        "title": s["title"],
                        "created_at": s["created_at"],
                        "updated_at": s["updated_at"],
                        "messages": [
                            {
                                "role": m["role"],
                                "content": m["content"],
                                "timestamp": m.get("timestamp", ""),
                            }
                            for m in msgs
                        ],
                    }
                )
            local_facts = fetch_all_memory_facts(self._db_path)
            local_routines = db_list_routines(self._db_path) + local_routines
            local_reminders = db_list_reminders(self._db_path) + local_reminders

        try:
            synced = sync_state_with_supabase(
                {
                    "sessions": local_sessions,
                    "memory_facts": local_facts,
                    "routines": local_routines,
                    "reminders": local_reminders,
                },
                url_override=str(raw_creds.get("supabase_url") or "").strip() or None,
                key_override=str(raw_creds.get("supabase_key") or "").strip() or None,
                sync_id_override=str(raw_creds.get("supabase_sync_id") or "").strip() or None,
            )
        except (SupabaseSyncError, SupabaseSyncSecurityError) as exc:
            return {"ok": False, "error": str(exc)}

        if self._db_path is not None:
            if synced["memory_facts"]:
                upsert_memory_facts(
                    self._db_path,
                    [
                        {
                            "key": str(f["key"]),
                            "label": str(f.get("label") or f["key"]),
                            "value": str(f["value"]),
                        }
                        for f in synced["memory_facts"]
                    ],
                )
            for rt in synced.get("routines") or []:
                db_upsert_routine(self._db_path, rt)
            for rem in synced.get("reminders") or []:
                db_upsert_reminder(self._db_path, rem)
            existing_map = {s["id"]: len(s["messages"]) for s in local_sessions}
            for sess in synced["sessions"]:
                sid = str(sess["id"])
                msgs = sess.get("messages") or []
                if sid not in existing_map or len(msgs) > existing_map[sid]:
                    create_chat_session(self._db_path, title=str(sess.get("title") or "New Chat"), session_id=sid)
                    rename_chat_session(self._db_path, sid, str(sess.get("title") or "New Chat"))
                    delete_conversation_history(self._db_path, session_id=sid)
                    for m in msgs:
                        save_conversation_message(
                            self._db_path,
                            role=str(m["role"]),
                            content=str(m["content"]),
                            timestamp=str(m.get("timestamp") or "") or None,
                            session_id=sid,
                        )
            if self._brain.active_session_id:
                self._brain.set_active_session(self._brain.active_session_id)

        return {"ok": True, **synced}

    def reset_cloud_usage(self) -> dict[str, Any]:
        """Reset tracked Cloud API request counters and return refreshed limit stats."""
        locked = self._require_unlocked()
        if locked is not None:
            return locked
        self._brain.reset_cloud_usage()
        return {"ok": True, "usage_limits": self._build_usage_limits()}

    def _apply_session_cloud_overrides(self, payload: dict[str, Any]) -> None:
        """Apply optional session-only API key in runtime os.environ without writing to disk."""
        session_key = payload.get("session_api_key")
        if isinstance(session_key, str) and session_key.strip():
            os.environ["QUADRIS_CLOUD_API_KEY"] = session_key.strip()

    def test_connection(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Validate draft settings and test the configured model connector."""
        locked = self._require_unlocked()
        if locked is not None:
            return {"ok": False, "message": str(locked["error"])}

        self._apply_session_cloud_overrides(payload)
        try:
            draft = build_settings_from_payload(self._settings, payload)
        except SettingsError as exc:
            return {"ok": False, "message": str(exc)}
        ok, message = test_model_connection(draft)
        return {"ok": ok, "message": message}

    def save_settings_form(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Validate, save, and apply updated settings live (secrets stay env/RAM-only)."""
        locked = self._require_unlocked()
        if locked is not None:
            return {"ok": False, "message": str(locked["error"])}

        self._apply_session_cloud_overrides(payload)
        try:
            updated = build_settings_from_payload(self._settings, payload)
            connector = self._connector_factory(updated)
        except (SettingsError, Exception) as exc:
            return {"ok": False, "message": str(exc)}

        persist_updated_settings(updated, self._config_path, self._db_path)
        self._settings = updated
        self._brain._settings = updated
        self._brain._connector = connector
        self._stt_engine.set_language_mode(updated.speech_language)
        self._stt_engine.set_model_size(updated.stt_model_size)
        self._emit(
            {
                "type": "state",
                "model_label": format_model_label(updated),
                "cloud_active": updated.ai_provider == "cloud",
                "save_history_enabled": updated.save_history_enabled,
                "speech_language": updated.speech_language,
                "stt_model_size": updated.stt_model_size,
            }
        )
        if updated.ai_provider == "cloud":
            self._emit(
                {
                    "type": "chat_message",
                    "sender": "Quadris",
                    "text": (
                        f"Cloud AI enabled ({updated.cloud_model}). "
                        "Note: non-local prompts and recent chat leave your laptop over HTTPS."
                    ),
                    "is_error": False,
                }
            )
        return {"ok": True}


def launch_dashboard(bridge: QuadrisBridge) -> int:
    """Create the native pywebview desktop window rendering the glossy HTML/CSS/JS UI."""
    try:
        import webview
    except ImportError as exc:
        raise RuntimeError(
            "pywebview is not installed. Run 'pip install -r requirements.txt' inside .venv."
        ) from exc

    caps = get_windows_control_capabilities()
    screen_w = max(480, int(caps.get("screenWidth") or 1280))
    screen_h = max(360, int(caps.get("screenHeight") or 720))
    bar_w, bar_h = FLOATING_BAR_SIZES["medium"]
    bar_x = max(12, (screen_w - bar_w) // 2)
    bar_y = max(18, screen_h - bar_h - 56)

    window = webview.create_window(
        "Quadris",
        url=str(INDEX_HTML_PATH),
        js_api=bridge,
        width=1120,
        height=740,
        min_size=(820, 560),
        background_color="#ffffff",
    )
    bar_window = webview.create_window(
        "Quadris Bar",
        url=str(FLOATING_BAR_HTML_PATH),
        js_api=bridge,
        width=bar_w,
        height=bar_h,
        x=bar_x,
        y=bar_y,
        min_size=(360, 88),
        frameless=True,
        easy_drag=False,
        on_top=True,
        hidden=True,
        resizable=True,
        background_color="#ffffff",
    )
    bridge.set_window(window)
    bridge.set_floating_bar_window(bar_window)
    bridge.start_windows_hotkeys()
    bridge.start_windows_tray()

    def _on_main_closing() -> None:
        bridge.stop_windows_hotkeys()
        bridge.stop_windows_tray()
        bridge.stop_all()
        try:
            bar_window.destroy()
        except Exception:
            pass

    window.events.closing += _on_main_closing
    webview.start(http_server=True)
    return 0
