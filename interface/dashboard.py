"""PyWebView JARVIS HUD frontend bridge and window launcher for Quadris."""

from __future__ import annotations

from collections.abc import Callable
from enum import Enum
import json
import os
from pathlib import Path
import re
import threading
import time
from typing import Any

from config.settings import Settings, SettingsError, get_cloud_api_key
from computer.web import build_search_url, normalize_website_url
from core.ai_connector import create_connector
from core.brain import Brain, BrainReply
from interface.settings import (
    build_settings_from_payload,
    format_allowed_apps_text,
    persist_updated_settings,
    test_model_connection,
)
from safety.action_log import ActionLog
from safety.permissions import verify_access_password
from voice.recorder import PushToTalkRecorder, RecorderError
from voice.speech_to_text import SpeechToTextEngine, TranscriptionResult
from voice.text_to_speech import SpeechSpeaker
from vision.webcam import WebcamController, WebcamError

WEB_DIR = Path(__file__).resolve().parent / "web"
INDEX_HTML_PATH = WEB_DIR / "index.html"


class AppStatus(str, Enum):
    """Visible operational states shown in the UI top bar."""

    READY = "Ready"
    LISTENING = "Listening"
    THINKING = "Thinking"
    SPEAKING = "Speaking"
    ERROR = "Error"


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
    if tool_name == "describe_webcam_expression":
        return (
            "Allow Quadris to open your webcam to describe visible expressions only?\n\n"
            "Nothing is recorded or saved."
        )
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
        speaker: SpeechSpeaker | None = None,
        webcam: WebcamController | None = None,
        config_path: Path | None = None,
        db_path: Path | None = None,
        emit_event: Callable[[dict[str, Any]], None] | None = None,
        connector_factory: Callable[[Settings], Any] | None = None,
    ) -> None:
        """Initialize the thread-safe UI bridge."""
        self._settings = settings
        self._brain = brain
        self._action_log = action_log
        self._recorder = recorder or PushToTalkRecorder()
        self._stt_engine = stt_engine or SpeechToTextEngine(model_size=settings.stt_model_size)
        self._speaker = speaker or SpeechSpeaker(
            speed=settings.voice_speed,
            muted=settings.voice_muted,
        )
        self._webcam = webcam or WebcamController(
            model_path=Path(settings.face_landmarker_model_path)
        )
        self._config_path = config_path
        self._db_path = db_path
        self._emit_override = emit_event
        self._connector_factory = connector_factory or create_connector

        self._window: Any | None = None
        self._browser_tts = False
        self._lock = threading.Lock()
        self._unlocked = bool(settings.device_authorized)
        self._busy = False
        self._status = AppStatus.READY
        self._request_counter = 0
        self._cancelled_requests: set[int] = set()
        self._stt_cancel_event = threading.Event()
        self._camera_preview_stop = threading.Event()
        self._confirm_counter = 0
        self._pending_confirms: dict[int, tuple[threading.Event, dict[str, bool]]] = {}

    @property
    def is_unlocked(self) -> bool:
        """Return True when the device has passed the access password check."""
        with self._lock:
            return self._unlocked

    def _require_unlocked(self) -> dict[str, Any] | None:
        """Return an error payload if the app is currently locked."""
        if not self.is_unlocked:
            return {"ok": False, "error": "Locked. Enter the access password first."}
        return None

    def set_window(self, window: Any) -> None:
        """Attach the pywebview Window instance for pushing UI events."""
        self._window = window

    def set_emit_override(self, emit_fn: Callable[[dict[str, Any]], None] | None) -> None:
        """Attach or replace an external event callback (used by local web server mode)."""
        self._emit_override = emit_fn

    def set_browser_tts(self, enabled: bool) -> None:
        """Route spoken replies and browser URL openings to the active web browser (--web mode)."""
        flag = bool(enabled)
        self._browser_tts = flag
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

        return self._brain._execute_default_handler(tool_name, arguments)

    def _emit(self, payload: dict[str, Any]) -> None:
        """Push a JSON event to the frontend JS handler or test observer."""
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
        return {
            "unlocked": unlocked,
            "model_label": format_model_label(self._settings),
            "cloud_active": self._settings.ai_provider == "cloud",
            "status": self._status.value,
            "save_history_enabled": self._settings.save_history_enabled,
            "camera_active": self._webcam.is_active if unlocked else False,
            "action_log": self._action_log.recent(limit=50) if unlocked else [],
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

        lowered = re.sub(r"[.!?]+$", "", cleaned.lower()).strip()
        if lowered in {
            "open camera",
            "turn on camera",
            "turn on the camera",
            "show camera",
            "show my face",
            "start camera",
            "camera on",
            "open webcam",
        }:
            if self._webcam.is_active:
                self._emit({"type": "camera", "active": True, "mode": "frames"})
                self._emit(
                    {
                        "type": "chat_message",
                        "sender": "Quadris",
                        "text": "Camera preview is already on.",
                        "is_error": False,
                    }
                )
                return {"ok": True, "camera_active": True}
            return self.toggle_camera()

        if lowered in {
            "close camera",
            "turn off camera",
            "turn off the camera",
            "stop camera",
            "camera off",
            "hide camera",
        }:
            if not self._webcam.is_active:
                self._emit({"type": "camera", "active": False})
                self._emit(
                    {
                        "type": "chat_message",
                        "sender": "Quadris",
                        "text": "Camera is already off.",
                        "is_error": False,
                    }
                )
                return {"ok": True, "camera_active": False}
            return self.toggle_camera()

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

    def _run_brain_turn(self, request_id: int, user_text: str) -> None:
        """Run Brain.ask off the UI thread and push reply + action log back to JS."""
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
        self._speak_in_background(request_id, reply.text)

    def _speak_in_background(self, request_id: int, text: str) -> None:
        """Speak assistant reply asynchronously via pyttsx3 or browser SpeechSynthesis."""
        if not self._settings.voice_enabled or self._settings.voice_muted:
            self._set_status(AppStatus.READY)
            return

        if self._browser_tts:
            self._emit(
                {
                    "type": "browser_speak",
                    "text": text,
                    "speed": self._settings.voice_speed,
                }
            )
            self._set_status(AppStatus.READY)
            return

        self._set_status(AppStatus.SPEAKING)
        self._speaker.speak_async(
            text,
            speed=self._settings.voice_speed,
            muted=self._settings.voice_muted,
            on_done=lambda: self._on_tts_done(request_id),
            on_error=lambda err: self._on_tts_error(request_id, err),
        )

    def _on_tts_done(self, request_id: int) -> None:
        """Return status to Ready once speech finishes."""
        with self._lock:
            busy = self._busy
        if not busy and not self._recorder.is_recording:
            self._set_status(AppStatus.READY)

    def _on_tts_error(self, request_id: int, error_text: str) -> None:
        """Report spoken reply error in plain words."""
        self._emit(
            {
                "type": "chat_message",
                "sender": "Quadris",
                "text": error_text,
                "is_error": True,
            }
        )
        self._set_status(AppStatus.ERROR)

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
        """Stop recording and auto-send transcription after 2s trailing silence."""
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

    def toggle_camera(self) -> dict[str, Any]:
        """Turn webcam off immediately if on, or ask permission before turning it on."""
        locked = self._require_unlocked()
        if locked is not None:
            return locked

        if self._webcam.is_active:
            self._camera_preview_stop.set()
            self._webcam.stop()
            self._action_log.record("webcam_off", {}, True, "ok", "Turned camera off.")
            self._emit({"type": "camera", "active": False})
            self._emit({"type": "action_log", "entries": self._action_log.recent(limit=50)})
            return {"ok": True, "camera_active": False}

        threading.Thread(target=self._start_camera_with_permission, daemon=True).start()
        return {"ok": True, "pending_permission": True}

    def analyze_camera_expression(self) -> dict[str, Any]:
        """Inspect one visible frame while the permitted webcam preview is already active."""
        locked = self._require_unlocked()
        if locked is not None:
            return locked
        if not self._webcam.is_active:
            return {"ok": False, "error": "Camera is off."}
        try:
            obs = self._webcam.describe_current_expression()
        except WebcamError as exc:
            return {"ok": False, "error": str(exc)}
        self._action_log.record("describe_webcam_expression", {}, True, "ok", obs.description)
        self._emit({"type": "camera_cue", "text": obs.description})
        self._emit({"type": "action_log", "entries": self._action_log.recent(limit=50)})
        self._emit(
            {
                "type": "chat_message",
                "sender": "Quadris",
                "text": obs.description,
                "is_error": False,
            }
        )
        return {"ok": True, "description": obs.description}

    def _camera_preview_loop(self) -> None:
        """Push lightweight RAM-only JPEG preview frames while webcam is active."""
        while not self._camera_preview_stop.is_set() and self._webcam.is_active:
            try:
                data_url = self._webcam.read_preview_jpeg_base64()
            except Exception:
                break
            self._emit({"type": "camera_frame", "data_url": data_url})
            time.sleep(0.12)

    def _start_camera_with_permission(self) -> None:
        """Ask user permission (default No), open webcam in RAM, and describe visible cues."""
        approved = self._ask_confirmation_summary(
            format_confirmation_text("describe_webcam_expression", {})
        )
        if not approved:
            self._action_log.record(
                "describe_webcam_expression", {}, False, "cancelled", "Camera permission denied."
            )
            self._emit({"type": "camera", "active": False})
            self._emit({"type": "action_log", "entries": self._action_log.recent(limit=50)})
            self._emit(
                {
                    "type": "chat_message",
                    "sender": "Quadris",
                    "text": "Camera stayed off.",
                    "is_error": False,
                }
            )
            return

        try:
            self._webcam.start()
        except WebcamError as exc:
            self._camera_preview_stop.set()
            self._webcam.stop()
            self._action_log.record("describe_webcam_expression", {}, True, "error", str(exc))
            self._emit({"type": "camera", "active": False})
            self._emit({"type": "action_log", "entries": self._action_log.recent(limit=50)})
            self._emit(
                {
                    "type": "chat_message",
                    "sender": "Quadris",
                    "text": str(exc),
                    "is_error": True,
                }
            )
            self._set_status(AppStatus.ERROR)
            return

        self._camera_preview_stop.clear()
        self._emit({"type": "camera", "active": True, "mode": "frames"})
        threading.Thread(target=self._camera_preview_loop, daemon=True).start()

        try:
            obs = self._webcam.describe_current_expression()
            cue_text = obs.description
            status = "ok"
        except WebcamError as exc:
            cue_text = f"Live preview active (expression check unavailable: {exc})"
            status = "ok"

        self._action_log.record("describe_webcam_expression", {}, True, status, cue_text)
        self._emit({"type": "camera_cue", "text": cue_text})
        self._emit({"type": "action_log", "entries": self._action_log.recent(limit=50)})
        self._emit(
            {
                "type": "chat_message",
                "sender": "Quadris",
                "text": cue_text,
                "is_error": False,
            }
        )

    def stop_all(self) -> dict[str, Any]:
        """Cancel speech, active recording, active webcam, pending confirmations, and turns."""
        with self._lock:
            if self._request_counter > 0:
                self._cancelled_requests.add(self._request_counter)
            pending = list(self._pending_confirms.values())
            self._pending_confirms.clear()
            self._busy = False

        self._stt_cancel_event.set()
        self._camera_preview_stop.set()
        self._speaker.stop()
        if self._recorder.is_recording:
            self._recorder.cancel()
        if self._webcam.is_active:
            self._webcam.stop()

        for wait_event, box in pending:
            box["approved"] = False
            wait_event.set()

        self._emit({"type": "recording", "active": False})
        self._emit({"type": "camera", "active": False})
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

    def get_settings(self) -> dict[str, Any]:
        """Return settings shaped for the Settings form (never returning API secrets)."""
        locked = self._require_unlocked()
        if locked is not None:
            return locked

        data = self._settings.to_dict()
        data["allowed_apps_text"] = format_allowed_apps_text(self._settings.allowed_apps)
        data["cloud_key_configured"] = bool(get_cloud_api_key())
        return data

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
        self._speaker.set_speed(updated.voice_speed)
        self._speaker.set_muted(updated.voice_muted)
        self._emit(
            {
                "type": "state",
                "model_label": format_model_label(updated),
                "cloud_active": updated.ai_provider == "cloud",
                "save_history_enabled": updated.save_history_enabled,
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

    window = webview.create_window(
        "Quadris",
        url=str(INDEX_HTML_PATH),
        js_api=bridge,
        width=1120,
        height=740,
        min_size=(820, 560),
        background_color="#040811",
    )
    bridge.set_window(window)
    window.events.closing += lambda: bridge.stop_all()
    webview.start(http_server=True)
    return 0
