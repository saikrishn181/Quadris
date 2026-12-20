"""Windows system tray icon (ctypes Shell_NotifyIconW) and HKCU Run startup helper."""

from __future__ import annotations

from collections.abc import Callable
import ctypes
from pathlib import Path
import sys
import threading
from typing import Any

RUN_REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_VALUE_NAME = "Quadris"

NIM_ADD = 0x00000000
NIM_DELETE = 0x00000002
NIF_MESSAGE = 0x00000001
NIF_ICON = 0x00000002
NIF_TIP = 0x00000004

WM_DESTROY = 0x0002
WM_COMMAND = 0x0111
WM_LBUTTONUP = 0x0202
WM_RBUTTONUP = 0x0205
WM_USER = 0x0400
WM_TRAYICON = WM_USER + 20
WM_CLOSE = 0x0010

TPM_RETURNCMD = 0x0100
TPM_RIGHTBUTTON = 0x0002
IDI_APPLICATION = 32512

MENU_ID_OPEN = 1001
MENU_ID_TOGGLE_BAR = 1002
MENU_ID_EXIT = 1003


def build_startup_command(
    *,
    is_frozen: bool | None = None,
    executable: str | None = None,
    script_path: str | None = None,
) -> str:
    """Build a properly quoted Windows Run-key launch command without personal paths."""
    frozen = bool(getattr(sys, "frozen", False)) if is_frozen is None else bool(is_frozen)
    exe = str(executable or sys.executable).strip()
    if frozen:
        return f'"{exe}"'
    entry = str(Path(script_path or "main.py").resolve())
    return f'"{exe}" "{entry}"'


def is_start_with_windows_enabled() -> bool:
    """Return True when the Quadris HKCU Run startup entry is present."""
    if sys.platform != "win32":
        return False
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_REG_PATH, 0, winreg.KEY_READ) as key:
            value, _ = winreg.QueryValueEx(key, RUN_VALUE_NAME)
            return bool(str(value or "").strip())
    except OSError:
        return False


def set_start_with_windows(enabled: bool) -> dict[str, Any]:
    """Enable or remove the opt-in current-user Windows startup registry entry."""
    if sys.platform != "win32":
        return {
            "ok": False,
            "enabled": False,
            "message": "Start with Windows is available only on Windows.",
        }
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_REG_PATH, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                cmd = build_startup_command()
                winreg.SetValueEx(key, RUN_VALUE_NAME, 0, winreg.REG_SZ, cmd)
                return {"ok": True, "enabled": True, "message": "Quadris will start with Windows."}
            try:
                winreg.DeleteValue(key, RUN_VALUE_NAME)
            except FileNotFoundError:
                pass
            return {"ok": True, "enabled": False, "message": "Removed Quadris from Windows startup."}
    except OSError as exc:
        return {"ok": False, "enabled": is_start_with_windows_enabled(), "message": f"Startup update failed: {exc}"}


class WindowsTrayIcon:
    """Background system tray icon offering Open Quadris, Toggle Bottom Bar, and Exit."""

    def __init__(
        self,
        on_open_app: Callable[[], Any],
        on_toggle_bar: Callable[[], Any],
        on_exit_app: Callable[[], Any],
        tooltip: str = "Quadris Assistant",
    ) -> None:
        self._on_open_app = on_open_app
        self._on_toggle_bar = on_toggle_bar
        self._on_exit_app = on_exit_app
        self._tooltip = str(tooltip or "Quadris")[:127]
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._hwnd: int | None = None
        self._wnd_proc_cb: Any = None

    @property
    def is_running(self) -> bool:
        """Return True while the system tray thread is alive."""
        with self._lock:
            return self._thread is not None and self._thread.is_alive()

    def dispatch_command(self, menu_id: int) -> bool:
        """Execute the handler mapped to a tray context menu item ID."""
        mapping: dict[int, Callable[[], Any]] = {
            MENU_ID_OPEN: self._on_open_app,
            MENU_ID_TOGGLE_BAR: self._on_toggle_bar,
            MENU_ID_EXIT: self._on_exit_app,
        }
        callback = mapping.get(int(menu_id))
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
        """Start the Win32 notification-area tray icon on Windows."""
        if sys.platform != "win32":
            return False, "System tray icon is available only on Windows."
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return True, "System tray icon already active."
            self._thread = threading.Thread(target=self._run_win32_tray, daemon=True)
            self._thread.start()
        return True, "Quadris system tray icon enabled."

    def stop(self) -> None:
        """Close the tray message window and remove the icon cleanly."""
        with self._lock:
            hwnd = self._hwnd
            thread = self._thread
            self._hwnd = None
            self._thread = None
        if sys.platform == "win32" and hwnd:
            try:
                ctypes.windll.user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
            except Exception:
                pass
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=0.5)

    def _run_win32_tray(self) -> None:
        import ctypes.wintypes as wt

        lresult_t = ctypes.c_ssize_t
        wparam_t = ctypes.c_size_t
        lparam_t = ctypes.c_ssize_t
        wndproc_t = ctypes.WINFUNCTYPE(lresult_t, wt.HWND, wt.UINT, wparam_t, lparam_t)

        class _WNDCLASSEXW(ctypes.Structure):
            _fields_ = [
                ("cbSize", wt.UINT),
                ("style", wt.UINT),
                ("lpfnWndProc", wndproc_t),
                ("cbClsExtra", ctypes.c_int),
                ("cbWndExtra", ctypes.c_int),
                ("hInstance", wt.HINSTANCE),
                ("hIcon", wt.HICON),
                ("hCursor", wt.HANDLE),
                ("hbrBackground", wt.HBRUSH),
                ("lpszMenuName", wt.LPCWSTR),
                ("lpszClassName", wt.LPCWSTR),
                ("hIconSm", wt.HICON),
            ]

        class _NOTIFYICONDATAW(ctypes.Structure):
            _fields_ = [
                ("cbSize", wt.DWORD),
                ("hWnd", wt.HWND),
                ("uID", wt.UINT),
                ("uFlags", wt.UINT),
                ("uCallbackMessage", wt.UINT),
                ("hIcon", wt.HICON),
                ("szTip", wt.WCHAR * 128),
                ("dwState", wt.DWORD),
                ("dwStateMask", wt.DWORD),
                ("szInfo", wt.WCHAR * 256),
                ("uTimeoutOrVersion", wt.UINT),
                ("szInfoTitle", wt.WCHAR * 64),
                ("dwInfoFlags", wt.DWORD),
                ("guidItem", ctypes.c_byte * 16),
                ("hBalloonIcon", wt.HICON),
            ]

        user32 = ctypes.WinDLL("user32", use_last_error=True)
        shell32 = ctypes.WinDLL("shell32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

        user32.DefWindowProcW.argtypes = [wt.HWND, wt.UINT, wparam_t, lparam_t]
        user32.DefWindowProcW.restype = lresult_t
        shell32.Shell_NotifyIconW.argtypes = [wt.DWORD, ctypes.POINTER(_NOTIFYICONDATAW)]
        shell32.Shell_NotifyIconW.restype = wt.BOOL
        user32.CreatePopupMenu.restype = wt.HMENU
        user32.AppendMenuW.argtypes = [wt.HMENU, wt.UINT, wparam_t, wt.LPCWSTR]
        user32.AppendMenuW.restype = wt.BOOL
        user32.TrackPopupMenu.argtypes = [
            wt.HMENU, wt.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.HWND, ctypes.c_void_p
        ]
        user32.TrackPopupMenu.restype = wt.BOOL
        user32.DestroyMenu.argtypes = [wt.HMENU]
        user32.DestroyWindow.argtypes = [wt.HWND]

        def _show_menu(hwnd: Any) -> None:
            user32.SetForegroundWindow(hwnd)
            menu = user32.CreatePopupMenu()
            user32.AppendMenuW(menu, 0, MENU_ID_OPEN, "Open Quadris")
            user32.AppendMenuW(menu, 0, MENU_ID_TOGGLE_BAR, "Toggle Bottom Bar")
            user32.AppendMenuW(menu, 0, MENU_ID_EXIT, "Exit Quadris")
            pt = wt.POINT()
            user32.GetCursorPos(ctypes.byref(pt))
            cmd = int(
                user32.TrackPopupMenu(
                    menu, TPM_RETURNCMD | TPM_RIGHTBUTTON, pt.x, pt.y, 0, hwnd, None
                )
            )
            user32.DestroyMenu(menu)
            if cmd > 0:
                self.dispatch_command(cmd)

        def _wnd_proc(hwnd: Any, msg: int, wparam: int, lparam: int) -> int:
            if msg == WM_TRAYICON:
                if lparam == WM_LBUTTONUP:
                    self.dispatch_command(MENU_ID_OPEN)
                    return 0
                if lparam == WM_RBUTTONUP:
                    _show_menu(hwnd)
                    return 0
            elif msg == WM_COMMAND:
                self.dispatch_command(int(wparam) & 0xFFFF)
                return 0
            elif msg == WM_CLOSE:
                user32.DestroyWindow(hwnd)
                return 0
            elif msg == WM_DESTROY:
                user32.PostQuitMessage(0)
                return 0
            return int(user32.DefWindowProcW(hwnd, msg, wparam, lparam))

        self._wnd_proc_cb = wndproc_t(_wnd_proc)
        h_instance = kernel32.GetModuleHandleW(None)
        class_name = "QuadrisTrayWindowClass"
        wc = _WNDCLASSEXW()
        wc.cbSize = ctypes.sizeof(_WNDCLASSEXW)
        wc.lpfnWndProc = self._wnd_proc_cb
        wc.hInstance = h_instance
        wc.lpszClassName = class_name
        user32.RegisterClassExW(ctypes.byref(wc))

        hwnd = user32.CreateWindowExW(
            0, class_name, "Quadris Tray", 0, 0, 0, 0, 0, None, None, h_instance, None
        )
        if not hwnd:
            return
        with self._lock:
            self._hwnd = int(hwnd)

        hicon = user32.LoadIconW(None, ctypes.cast(IDI_APPLICATION, wt.LPCWSTR))
        nid = _NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(_NOTIFYICONDATAW)
        nid.hWnd = hwnd
        nid.uID = 1
        nid.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
        nid.uCallbackMessage = WM_TRAYICON
        nid.hIcon = hicon
        nid.szTip = self._tooltip
        shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid))

        msg = wt.MSG()
        try:
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
        finally:
            shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(nid))
