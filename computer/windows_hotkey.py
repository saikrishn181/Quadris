"""Global Windows hotkey listener using pure stdlib ctypes RegisterHotKey."""

from __future__ import annotations

from collections.abc import Callable
import ctypes
import sys
import threading
from typing import Any

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_NOREPEAT = 0x4000

WM_HOTKEY = 0x0312
WM_QUIT = 0x0012

HOTKEY_ID_TOGGLE_BAR = 1
HOTKEY_ID_TOGGLE_MIC = 2

VK_Q = 0x51
VK_SPACE = 0x20

DEFAULT_HOTKEYS: tuple[tuple[int, int, int, str], ...] = (
    (HOTKEY_ID_TOGGLE_BAR, MOD_ALT | MOD_NOREPEAT, VK_Q, "Alt+Q"),
    (HOTKEY_ID_TOGGLE_MIC, MOD_CONTROL | MOD_SHIFT | MOD_NOREPEAT, VK_SPACE, "Ctrl+Shift+Space"),
)


def describe_hotkeys() -> list[dict[str, Any]]:
    """Return human-readable shortcut descriptions for the Settings UI."""
    return [
        {"id": HOTKEY_ID_TOGGLE_BAR, "shortcut": "Alt+Q", "action": "Toggle Floating Bottom Bar"},
        {"id": HOTKEY_ID_TOGGLE_MIC, "shortcut": "Ctrl+Shift+Space", "action": "Toggle Voice Mic"},
    ]


class WindowsHotkeyListener:
    """Thread-safe system-wide Windows hotkey listener with clean shutdown."""

    def __init__(
        self,
        on_toggle_bar: Callable[[], Any],
        on_toggle_mic: Callable[[], Any],
    ) -> None:
        self._callbacks: dict[int, Callable[[], Any]] = {
            HOTKEY_ID_TOGGLE_BAR: on_toggle_bar,
            HOTKEY_ID_TOGGLE_MIC: on_toggle_mic,
        }
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._thread_id: int | None = None
        self._registered: list[str] = []

    @property
    def is_running(self) -> bool:
        """Return True when the hotkey listener thread is active."""
        with self._lock:
            return self._thread is not None and self._thread.is_alive()

    @property
    def registered_shortcuts(self) -> list[str]:
        """Return shortcuts successfully registered with Windows."""
        with self._lock:
            return list(self._registered)

    def dispatch_hotkey(self, hotkey_id: int) -> bool:
        """Invoke the callback bound to a registered hotkey identifier."""
        callback = self._callbacks.get(int(hotkey_id))
        if callback is None:
            return False
        threading.Thread(target=self._safe_call, args=(callback,), daemon=True).start()
        return True

    @staticmethod
    def _safe_call(callback: Callable[[], Any]) -> None:
        try:
            callback()
        except Exception:
            pass

    def start(self) -> tuple[bool, str]:
        """Start the Win32 hotkey message loop on Windows (safe no-op elsewhere)."""
        if sys.platform != "win32":
            return False, "Global hotkeys are available only on Windows."
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return True, "Global hotkeys already active."
            self._thread = threading.Thread(target=self._run_win32_loop, daemon=True)
            self._thread.start()
        return True, "Global hotkeys active (Alt+Q: Bottom Bar, Ctrl+Shift+Space: Mic)."

    def stop(self) -> None:
        """Stop the Win32 message loop and unregister all hotkeys."""
        with self._lock:
            thread = self._thread
            tid = self._thread_id
            self._thread = None
            self._thread_id = None
            self._registered = []
        if sys.platform == "win32" and tid is not None:
            try:
                ctypes.windll.user32.PostThreadMessageW(int(tid), WM_QUIT, 0, 0)
            except Exception:
                pass
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=0.5)

    def _run_win32_loop(self) -> None:
        import ctypes.wintypes as wt

        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        tid = int(kernel32.GetCurrentThreadId())
        with self._lock:
            self._thread_id = tid

        registered_ids: list[int] = []
        registered_names: list[str] = []
        for hk_id, mods, vk, label in DEFAULT_HOTKEYS:
            if user32.RegisterHotKey(None, hk_id, mods, vk):
                registered_ids.append(hk_id)
                registered_names.append(label)

        with self._lock:
            self._registered = registered_names

        if not registered_ids:
            return

        msg = wt.MSG()
        try:
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == WM_HOTKEY:
                    self.dispatch_hotkey(int(msg.wParam))
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
        finally:
            for hk_id in registered_ids:
                try:
                    user32.UnregisterHotKey(None, hk_id)
                except Exception:
                    pass
