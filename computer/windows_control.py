"""Pure-stdlib Windows cursor, keyboard, scrolling, and active-window control via ctypes."""

from __future__ import annotations

from collections.abc import Callable
import ctypes
from dataclasses import dataclass
import base64
import re
import struct
import sys
import threading
import time
from typing import Any
import zlib

INPUT_MOUSE = 0
INPUT_KEYBOARD = 1

MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_WHEEL = 0x0800
WHEEL_DELTA = 120

KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004

SM_CXSCREEN = 0
SM_CYSCREEN = 1

GWL_STYLE = -16
ES_PASSWORD = 0x0020
EM_GETPASSWORDCHAR = 0x00D2
WM_GETTEXT = 0x000D
WM_GETTEXTLENGTH = 0x000E

MAX_TYPE_CHARS = 5000
DEFAULT_CHARS_PER_SECOND = 38.0
MIN_CHARS_PER_SECOND = 8.0
MAX_CHARS_PER_SECOND = 80.0
MAX_SCROLL_NOTCHES = 20

SAFE_VIRTUAL_KEYS: dict[str, int] = {
    "enter": 0x0D,
    "return": 0x0D,
    "tab": 0x09,
    "escape": 0x1B,
    "esc": 0x1B,
    "backspace": 0x08,
    "delete": 0x2E,
    "space": 0x20,
    "up": 0x26,
    "down": 0x28,
    "left": 0x25,
    "right": 0x27,
    "home": 0x24,
    "end": 0x23,
    "pageup": 0x21,
    "pagedown": 0x22,
}

SAFE_KEY_COMBOS: dict[str, tuple[int, ...]] = {
    "ctrl+a": (0x11, 0x41),
    "ctrl+c": (0x11, 0x43),
    "ctrl+v": (0x11, 0x56),
    "ctrl+x": (0x11, 0x58),
    "ctrl+z": (0x11, 0x5A),
    "ctrl+s": (0x11, 0x53),
    "ctrl+n": (0x11, 0x4E),
    "ctrl+l": (0x11, 0x4C),
    "ctrl+t": (0x11, 0x54),
    "ctrl+enter": (0x11, 0x0D),
    "alt+tab": (0x12, 0x09),
}

BLOCKED_KEY_NAMES = frozenset(
    {"win+r", "windows+r", "lwin+r", "rwin+r", "cmd", "powershell", "terminal"}
)

_SENSITIVE_LABEL_RE = re.compile(
    r"\b(?:pay|buy|purchase|checkout|place\s+order|confirm\s+order|send|delete|remove|uninstall|transfer|format|reset|factory\s+reset|wire|withdraw)\b",
    re.IGNORECASE,
)

_PASSWORD_HINT_RE = re.compile(
    r"\b(?:password|passcode|pin|one[- ]time\s+password|otp|cvv|sign\s*in\s*password)\b",
    re.IGNORECASE,
)

ULONG_PTR = ctypes.c_size_t


if sys.platform == "win32":
    import ctypes.wintypes as _wt

    class _MOUSEINPUT(ctypes.Structure):
        _fields_ = [
            ("dx", _wt.LONG),
            ("dy", _wt.LONG),
            ("mouseData", _wt.DWORD),
            ("dwFlags", _wt.DWORD),
            ("time", _wt.DWORD),
            ("dwExtraInfo", ULONG_PTR),
        ]

    class _KEYBDINPUT(ctypes.Structure):
        _fields_ = [
            ("wVk", _wt.WORD),
            ("wScan", _wt.WORD),
            ("dwFlags", _wt.DWORD),
            ("time", _wt.DWORD),
            ("dwExtraInfo", ULONG_PTR),
        ]

    class _HARDWAREINPUT(ctypes.Structure):
        _fields_ = [
            ("uMsg", _wt.DWORD),
            ("wParamL", _wt.WORD),
            ("wParamH", _wt.WORD),
        ]

    class _INPUT_UNION(ctypes.Union):
        _fields_ = [
            ("mi", _MOUSEINPUT),
            ("ki", _KEYBDINPUT),
            ("hi", _HARDWAREINPUT),
        ]

    class _INPUT(ctypes.Structure):
        _anonymous_ = ("u",)
        _fields_ = [
            ("type", _wt.DWORD),
            ("u", _INPUT_UNION),
        ]


def is_sensitive_label(label: str) -> bool:
    """Return True if a button or UI target label implies a sensitive or destructive action."""
    return bool(_SENSITIVE_LABEL_RE.search(str(label or "")))


def is_allowed_key_name(key_name: str) -> tuple[bool, str]:
    """Validate a requested key or shortcut against the safe allowlist."""
    normalized = str(key_name or "").strip().lower().replace(" ", "")
    if not normalized:
        return False, "Key name cannot be empty."
    if normalized in BLOCKED_KEY_NAMES or "win+" in normalized or "windows+" in normalized:
        return False, f"Key shortcut '{key_name}' is blocked for safety."
    if normalized in SAFE_VIRTUAL_KEYS or normalized in SAFE_KEY_COMBOS:
        return True, normalized
    return False, f"Unsupported or disallowed key '{key_name}'."


def compute_smooth_cursor_path(
    start_x: int,
    start_y: int,
    target_x: int,
    target_y: int,
    steps: int = 24,
) -> list[tuple[int, int]]:
    """Build an ease-out pixel trajectory from start to target ending on the exact target."""
    safe_steps = max(1, min(60, int(steps)))
    points: list[tuple[int, int]] = []
    for idx in range(1, safe_steps + 1):
        t = idx / safe_steps
        eased = 1.0 - (1.0 - t) ** 3
        px = round(start_x + (target_x - start_x) * eased)
        py = round(start_y + (target_y - start_y) * eased)
        points.append((int(px), int(py)))
    points[-1] = (int(target_x), int(target_y))
    return points


def compute_char_delay_seconds(char: str, chars_per_second: float = DEFAULT_CHARS_PER_SECOND) -> float:
    """Compute a fast, natural human typing interval with short pauses after punctuation."""
    cps = max(MIN_CHARS_PER_SECOND, min(MAX_CHARS_PER_SECOND, float(chars_per_second)))
    base_delay = 1.0 / cps
    if char in {"\n", "\r"}:
        return base_delay * 3.2
    if char in {".", "!", "?"}:
        return base_delay * 2.4
    if char in {",", ";", ":"}:
        return base_delay * 1.6
    if char == " ":
        return base_delay * 0.85
    return base_delay


def _validate_point(x: int, y: int, screen_size: tuple[int, int]) -> tuple[bool, str]:
    width, height = screen_size
    if width <= 0 or height <= 0:
        return False, "Could not determine desktop screen size."
    if not (0 <= x < width and 0 <= y < height):
        return False, f"Coordinates ({x}, {y}) are outside screen bounds ({width}x{height})."
    return True, "Coordinates are within screen bounds."


@dataclass
class _Win32Backend:
    """Direct Win32 ctypes input and window-inspection backend (Windows only)."""

    def _user32(self) -> Any:
        if sys.platform != "win32":
            raise RuntimeError("Windows desktop control is available only on Windows.")
        return ctypes.windll.user32

    def get_screen_size(self) -> tuple[int, int]:
        user32 = self._user32()
        return int(user32.GetSystemMetrics(SM_CXSCREEN)), int(user32.GetSystemMetrics(SM_CYSCREEN))

    def get_cursor_position(self) -> tuple[int, int]:
        user32 = self._user32()
        pt = ctypes.wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        return int(pt.x), int(pt.y)

    def set_cursor_position(self, x: int, y: int) -> None:
        self._user32().SetCursorPos(int(x), int(y))

    def mouse_click(self, button: str = "left", double: bool = False) -> None:
        user32 = self._user32()
        down_flag, up_flag = (
            (MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP)
            if button == "right"
            else (MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP)
        )
        clicks = 2 if double and button == "left" else 1
        for idx in range(clicks):
            events = (_INPUT * 2)()
            events[0].type = INPUT_MOUSE
            events[0].mi = _MOUSEINPUT(0, 0, 0, down_flag, 0, 0)
            events[1].type = INPUT_MOUSE
            events[1].mi = _MOUSEINPUT(0, 0, 0, up_flag, 0, 0)
            sent = user32.SendInput(2, ctypes.byref(events), ctypes.sizeof(_INPUT))
            if sent != 2:
                raise RuntimeError("Windows blocked the simulated mouse click (UIPI or focus lock).")
            if idx + 1 < clicks:
                time.sleep(0.06)

    def scroll(self, delta: int) -> None:
        user32 = self._user32()
        inp = _INPUT()
        inp.type = INPUT_MOUSE
        inp.mi = _MOUSEINPUT(0, 0, ctypes.c_uint32(int(delta)).value, MOUSEEVENTF_WHEEL, 0, 0)
        sent = user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(_INPUT))
        if sent != 1:
            raise RuntimeError("Windows blocked the scroll input.")

    def send_unicode_char(self, char: str) -> None:
        user32 = self._user32()
        if char == "\n":
            self.send_vk_combo((SAFE_VIRTUAL_KEYS["enter"],))
            return
        if char == "\t":
            self.send_vk_combo((SAFE_VIRTUAL_KEYS["tab"],))
            return
        if char == "\r":
            return
        encoded = char.encode("utf-16-le")
        for idx in range(0, len(encoded), 2):
            code_unit = int.from_bytes(encoded[idx : idx + 2], byteorder="little")
            events = (_INPUT * 2)()
            events[0].type = INPUT_KEYBOARD
            events[0].ki = _KEYBDINPUT(0, code_unit, KEYEVENTF_UNICODE, 0, 0)
            events[1].type = INPUT_KEYBOARD
            events[1].ki = _KEYBDINPUT(0, code_unit, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP, 0, 0)
            sent = user32.SendInput(2, ctypes.byref(events), ctypes.sizeof(_INPUT))
            if sent != 2:
                raise RuntimeError("Windows blocked keyboard typing (UIPI or focus lock).")

    def send_vk_combo(self, vk_codes: tuple[int, ...]) -> None:
        user32 = self._user32()
        total = len(vk_codes) * 2
        events = (_INPUT * total)()
        pos = 0
        for vk in vk_codes:
            events[pos].type = INPUT_KEYBOARD
            events[pos].ki = _KEYBDINPUT(vk, 0, 0, 0, 0)
            pos += 1
        for vk in reversed(vk_codes):
            events[pos].type = INPUT_KEYBOARD
            events[pos].ki = _KEYBDINPUT(vk, 0, KEYEVENTF_KEYUP, 0, 0)
            pos += 1
        sent = user32.SendInput(total, ctypes.byref(events), ctypes.sizeof(_INPUT))
        if sent != total:
            raise RuntimeError("Windows blocked the keyboard shortcut.")

    def _read_window_text(self, hwnd: Any, max_len: int = 120) -> str:
        user32 = self._user32()
        length = int(user32.GetWindowTextLengthW(hwnd))
        if length <= 0:
            msg_len = int(user32.SendMessageW(hwnd, WM_GETTEXTLENGTH, 0, 0))
            if msg_len <= 0:
                return ""
            capped = min(msg_len + 1, max_len + 1)
            buf = ctypes.create_unicode_buffer(capped)
            user32.SendMessageW(hwnd, WM_GETTEXT, capped, buf)
            return buf.value.strip()
        capped = min(length + 1, max_len + 1)
        buf = ctypes.create_unicode_buffer(capped)
        user32.GetWindowTextW(hwnd, buf, capped)
        return buf.value.strip()

    def _is_password_control(self, hwnd: Any, class_name: str, text_hint: str) -> bool:
        user32 = self._user32()
        style = int(user32.GetWindowLongW(hwnd, GWL_STYLE))
        if "edit" in class_name.lower() and (style & ES_PASSWORD):
            return True
        if "edit" in class_name.lower():
            pwd_char = int(user32.SendMessageW(hwnd, EM_GETPASSWORDCHAR, 0, 0))
            if pwd_char != 0:
                return True
        return bool(_PASSWORD_HINT_RE.search(text_hint))

    def get_active_window_context(self, max_elements: int = 60) -> dict[str, Any]:
        user32 = self._user32()
        width, height = self.get_screen_size()
        hwnd = user32.GetForegroundWindow()
        title = self._read_window_text(hwnd, max_len=160) if hwnd else ""
        cls_buf = ctypes.create_unicode_buffer(128)
        if hwnd:
            user32.GetClassNameW(hwnd, cls_buf, 128)
        rect = ctypes.wintypes.RECT()
        if hwnd:
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
        has_password = bool(_PASSWORD_HINT_RE.search(title))
        elements: list[dict[str, Any]] = []

        if hwnd:
            enum_proc_type = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.wintypes.HWND, ctypes.wintypes.LPARAM)

            def _visit(child_hwnd: Any, _lparam: Any) -> bool:
                nonlocal has_password
                if len(elements) >= max_elements:
                    return False
                if not user32.IsWindowVisible(child_hwnd):
                    return True
                c_buf = ctypes.create_unicode_buffer(128)
                user32.GetClassNameW(child_hwnd, c_buf, 128)
                c_name = c_buf.value.strip()
                c_rect = ctypes.wintypes.RECT()
                user32.GetWindowRect(child_hwnd, ctypes.byref(c_rect))
                if c_rect.right <= c_rect.left or c_rect.bottom <= c_rect.top:
                    return True
                is_pwd = self._is_password_control(child_hwnd, c_name, "")
                if is_pwd:
                    has_password = True
                    label = "[password field]"
                else:
                    label = self._read_window_text(child_hwnd, max_len=80)
                    if label and _PASSWORD_HINT_RE.search(label):
                        has_password = True
                elements.append(
                    {
                        "className": c_name,
                        "label": label,
                        "cx": int((c_rect.left + c_rect.right) // 2),
                        "cy": int((c_rect.top + c_rect.bottom) // 2),
                        "bounds": [int(c_rect.left), int(c_rect.top), int(c_rect.right), int(c_rect.bottom)],
                    }
                )
                return True

            user32.EnumChildWindows(hwnd, enum_proc_type(_visit), 0)

        return {
            "ok": True,
            "platform": "win32",
            "title": title,
            "className": cls_buf.value.strip(),
            "screenWidth": width,
            "screenHeight": height,
            "windowBounds": [int(rect.left), int(rect.top), int(rect.right), int(rect.bottom)],
            "hasPassword": has_password,
            "elements": elements,
        }


_DEFAULT_BACKEND = _Win32Backend()


def get_windows_control_capabilities() -> dict[str, Any]:
    """Return safe availability information for Windows cursor and keyboard control."""
    is_win = sys.platform == "win32"
    if not is_win:
        return {
            "ok": True,
            "available": False,
            "platform": sys.platform,
            "screenWidth": 0,
            "screenHeight": 0,
            "cursorX": 0,
            "cursorY": 0,
            "message": "Windows cursor control activates when running Quadris on Windows.",
        }
    try:
        width, height = _DEFAULT_BACKEND.get_screen_size()
        cx, cy = _DEFAULT_BACKEND.get_cursor_position()
    except Exception as exc:
        return {
            "ok": False,
            "available": False,
            "platform": "win32",
            "message": f"Could not query Windows cursor status: {exc}",
        }
    return {
        "ok": True,
        "available": True,
        "platform": "win32",
        "screenWidth": width,
        "screenHeight": height,
        "cursorX": cx,
        "cursorY": cy,
        "message": f"Windows cursor control ready ({width}x{height}).",
    }


def move_cursor_smooth(
    x: int,
    y: int,
    duration_ms: int = 240,
    steps: int = 24,
    *,
    backend: Any | None = None,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> dict[str, Any]:
    """Smoothly glide the desktop cursor to validated screen coordinates (x, y)."""
    active = backend or _DEFAULT_BACKEND
    try:
        screen_size = active.get_screen_size()
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
    ok, reason = _validate_point(int(x), int(y), screen_size)
    if not ok:
        return {"ok": False, "error": reason}
    start_x, start_y = active.get_cursor_position()
    path = compute_smooth_cursor_path(start_x, start_y, int(x), int(y), steps=steps)
    delay = max(0.0, (float(duration_ms) / 1000.0) / len(path))
    for px, py in path:
        active.set_cursor_position(px, py)
        if delay > 0:
            sleep_fn(delay)
    return {
        "ok": True,
        "x": int(x),
        "y": int(y),
        "steps": len(path),
        "message": f"Moved cursor to ({int(x)}, {int(y)}).",
    }


def click_screen(
    x: int,
    y: int,
    button: str = "left",
    double: bool = False,
    *,
    backend: Any | None = None,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> dict[str, Any]:
    """Smoothly move the cursor to (x, y) and perform a validated left/right/double click."""
    clean_button = str(button or "left").strip().lower()
    if clean_button not in {"left", "right"}:
        return {"ok": False, "error": "Button must be 'left' or 'right'."}
    active = backend or _DEFAULT_BACKEND
    moved = move_cursor_smooth(x, y, backend=active, sleep_fn=sleep_fn)
    if not moved.get("ok"):
        return moved
    try:
        active.mouse_click(button=clean_button, double=bool(double))
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
    kind = "Double-clicked" if double and clean_button == "left" else f"{clean_button.capitalize()}-clicked"
    return {
        "ok": True,
        "x": int(x),
        "y": int(y),
        "button": clean_button,
        "double": bool(double),
        "message": f"{kind} at ({int(x)}, {int(y)}).",
    }


def scroll_screen(
    amount: int = 4,
    direction: str = "down",
    *,
    backend: Any | None = None,
) -> dict[str, Any]:
    """Scroll vertically by a bounded number of mouse-wheel notches."""
    clean_dir = str(direction or "down").strip().lower()
    if clean_dir not in {"up", "down"}:
        return {"ok": False, "error": "Scroll direction must be 'up' or 'down'."}
    notches = max(1, min(MAX_SCROLL_NOTCHES, abs(int(amount))))
    delta = WHEEL_DELTA * notches if clean_dir == "up" else -WHEEL_DELTA * notches
    active = backend or _DEFAULT_BACKEND
    try:
        active.scroll(delta)
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
    return {
        "ok": True,
        "direction": clean_dir,
        "amount": notches,
        "message": f"Scrolled {clean_dir} ({notches} notch(es)).",
    }


def type_text_human(
    text: str,
    press_enter: bool = False,
    chars_per_second: float = DEFAULT_CHARS_PER_SECOND,
    *,
    backend: Any | None = None,
    sleep_fn: Callable[[float], None] = time.sleep,
    cancel_event: threading.Event | None = None,
) -> dict[str, Any]:
    """Type Unicode text character-by-character at a fast, natural human pace without clipboard paste."""
    if not isinstance(text, str) or not text:
        return {"ok": False, "error": "Text to type cannot be empty."}
    if len(text) > MAX_TYPE_CHARS:
        return {"ok": False, "error": f"Text exceeds the {MAX_TYPE_CHARS}-character safety limit."}
    active = backend or _DEFAULT_BACKEND
    typed = 0
    try:
        for ch in text:
            if cancel_event is not None and cancel_event.is_set():
                return {
                    "ok": False,
                    "cancelled": True,
                    "typed_chars": typed,
                    "error": f"Typing stopped after {typed} character(s).",
                }
            active.send_unicode_char(ch)
            typed += 1
            delay = compute_char_delay_seconds(ch, chars_per_second=chars_per_second)
            if delay > 0:
                sleep_fn(delay)
        if press_enter and (cancel_event is None or not cancel_event.is_set()):
            active.send_vk_combo((SAFE_VIRTUAL_KEYS["enter"],))
    except Exception as exc:
        return {"ok": False, "typed_chars": typed, "error": str(exc)}
    return {
        "ok": True,
        "typed_chars": typed,
        "pressed_enter": bool(press_enter),
        "message": f"Typed {typed} character(s) naturally." + (" Pressed Enter." if press_enter else ""),
    }


def press_key(key_name: str, *, backend: Any | None = None) -> dict[str, Any]:
    """Press a single allowlisted keyboard key or safe shortcut."""
    ok, normalized_or_reason = is_allowed_key_name(key_name)
    if not ok:
        return {"ok": False, "error": normalized_or_reason}
    active = backend or _DEFAULT_BACKEND
    vk_codes = (
        (SAFE_VIRTUAL_KEYS[normalized_or_reason],)
        if normalized_or_reason in SAFE_VIRTUAL_KEYS
        else SAFE_KEY_COMBOS[normalized_or_reason]
    )
    try:
        active.send_vk_combo(vk_codes)
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
    return {"ok": True, "key": normalized_or_reason, "message": f"Pressed {normalized_or_reason}."}


def read_active_window(max_elements: int = 60, *, backend: Any | None = None) -> dict[str, Any]:
    """Inspect the active Windows window title, bounds, safe controls, and password status."""
    active = backend or _DEFAULT_BACKEND
    try:
        ctx = active.get_active_window_context(max_elements=max_elements)
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
    title = str(ctx.get("title", "")).strip() or "Untitled Window"
    elems = ctx.get("elements") or []
    has_pwd = bool(ctx.get("hasPassword"))
    ctx["message"] = (
        f"Active window: '{title}' ({len(elems)} controls"
        + (", password field detected" if has_pwd else "")
        + ")."
    )
    return ctx


def _png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)


def encode_rgb_png(rgb_bytes: bytes, width: int, height: int) -> bytes:
    """Encode packed 24-bit RGB bytes into a valid PNG using only the Python stdlib."""
    if width <= 0 or height <= 0:
        raise ValueError("Image dimensions must be positive.")
    expected_len = width * height * 3
    if len(rgb_bytes) != expected_len:
        raise ValueError(f"Expected {expected_len} RGB bytes, got {len(rgb_bytes)}.")
    row_stride = width * 3
    scanlines = bytearray()
    for y in range(height):
        scanlines.append(0)
        start = y * row_stride
        scanlines.extend(rgb_bytes[start : start + row_stride])
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    idat = zlib.compress(bytes(scanlines), level=6)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", idat)
        + _png_chunk(b"IEND", b"")
    )


def _downsample_bgra_to_rgb(
    bgra_bytes: bytes,
    src_w: int,
    src_h: int,
    max_width: int = 640,
) -> tuple[bytes, int, int]:
    """Nearest-neighbor downsample top-down BGRA pixels to compact RGB bytes."""
    if src_w <= 0 or src_h <= 0:
        return b"", 0, 0
    scale = min(1.0, float(max_width) / float(src_w))
    dst_w = max(1, int(round(src_w * scale)))
    dst_h = max(1, int(round(src_h * scale)))
    out = bytearray(dst_w * dst_h * 3)
    pos = 0
    for dy in range(dst_h):
        sy = min(src_h - 1, int(dy * src_h / dst_h))
        row_offset = sy * src_w * 4
        for dx in range(dst_w):
            sx = min(src_w - 1, int(dx * src_w / dst_w))
            src_idx = row_offset + sx * 4
            out[pos] = bgra_bytes[src_idx + 2]
            out[pos + 1] = bgra_bytes[src_idx + 1]
            out[pos + 2] = bgra_bytes[src_idx]
            pos += 3
    return bytes(out), dst_w, dst_h


def capture_screen_png_base64(
    max_width: int = 640,
    max_b64_chars: int = 340_000,
    *,
    has_password: bool = False,
) -> str | None:
    """Capture a RAM-only desktop PNG base64 screenshot, blocked on password screens."""
    if has_password or sys.platform != "win32":
        return None
    user32 = ctypes.windll.user32
    gdi32 = ctypes.windll.gdi32
    width = int(user32.GetSystemMetrics(SM_CXSCREEN))
    height = int(user32.GetSystemMetrics(SM_CYSCREEN))
    if width <= 0 or height <= 0:
        return None

    screen_dc = user32.GetDC(0)
    if not screen_dc:
        return None
    mem_dc = 0
    bitmap = 0
    old_obj = 0
    try:
        mem_dc = gdi32.CreateCompatibleDC(screen_dc)
        if not mem_dc:
            return None
        bitmap = gdi32.CreateCompatibleBitmap(screen_dc, width, height)
        if not bitmap:
            return None
        old_obj = gdi32.SelectObject(mem_dc, bitmap)
        if not gdi32.BitBlt(mem_dc, 0, 0, width, height, screen_dc, 0, 0, 0x00CC0020):
            return None

        class _BITMAPINFOHEADER(ctypes.Structure):
            _fields_ = [
                ("biSize", ctypes.wintypes.DWORD),
                ("biWidth", ctypes.wintypes.LONG),
                ("biHeight", ctypes.wintypes.LONG),
                ("biPlanes", ctypes.wintypes.WORD),
                ("biBitCount", ctypes.wintypes.WORD),
                ("biCompression", ctypes.wintypes.DWORD),
                ("biSizeImage", ctypes.wintypes.DWORD),
                ("biXPelsPerMeter", ctypes.wintypes.LONG),
                ("biYPelsPerMeter", ctypes.wintypes.LONG),
                ("biClrUsed", ctypes.wintypes.DWORD),
                ("biClrImportant", ctypes.wintypes.DWORD),
            ]

        bmi = _BITMAPINFOHEADER()
        bmi.biSize = ctypes.sizeof(_BITMAPINFOHEADER)
        bmi.biWidth = width
        bmi.biHeight = -height
        bmi.biPlanes = 1
        bmi.biBitCount = 32
        bmi.biCompression = 0
        raw_buf = ctypes.create_string_buffer(width * height * 4)
        rows = gdi32.GetDIBits(mem_dc, bitmap, 0, height, raw_buf, ctypes.byref(bmi), 0)
        if rows == 0:
            return None

        for target_w in (max_width, 480, 360):
            rgb_bytes, dst_w, dst_h = _downsample_bgra_to_rgb(raw_buf.raw, width, height, max_width=target_w)
            png_bytes = encode_rgb_png(rgb_bytes, dst_w, dst_h)
            encoded = base64.b64encode(png_bytes).decode("ascii")
            if len(encoded) <= max_b64_chars:
                return encoded
        return None
    except Exception:
        return None
    finally:
        if mem_dc and old_obj:
            gdi32.SelectObject(mem_dc, old_obj)
        if bitmap:
            gdi32.DeleteObject(bitmap)
        if mem_dc:
            gdi32.DeleteDC(mem_dc)
        user32.ReleaseDC(0, screen_dc)


def show_desktop_notification(title: str, body: str) -> dict[str, Any]:
    """Trigger a lightweight Windows chime/toast notification without PowerShell."""
    clean_title = str(title or "Quadris").strip()[:63]
    clean_body = str(body or "").strip()[:255]
    if not clean_body:
        return {"ok": False, "message": "Notification body cannot be empty."}
    if sys.platform != "win32":
        return {"ok": True, "native": False, "message": f"{clean_title}: {clean_body}"}
    try:
        ctypes.windll.user32.MessageBeep(0x40)
    except Exception:
        pass
    try:
        class _NOTIFYICONDATAW(ctypes.Structure):
            _fields_ = [
                ("cbSize", ctypes.wintypes.DWORD),
                ("hWnd", ctypes.wintypes.HWND),
                ("uID", ctypes.wintypes.UINT),
                ("uFlags", ctypes.wintypes.UINT),
                ("uCallbackMessage", ctypes.wintypes.UINT),
                ("hIcon", ctypes.wintypes.HANDLE),
                ("szTip", ctypes.wintypes.WCHAR * 128),
                ("dwState", ctypes.wintypes.DWORD),
                ("dwStateMask", ctypes.wintypes.DWORD),
                ("szInfo", ctypes.wintypes.WCHAR * 256),
                ("uTimeoutOrVersion", ctypes.wintypes.UINT),
                ("szInfoTitle", ctypes.wintypes.WCHAR * 64),
                ("dwInfoFlags", ctypes.wintypes.DWORD),
            ]

        nid = _NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(_NOTIFYICONDATAW)
        nid.hWnd = ctypes.windll.user32.GetForegroundWindow()
        nid.uID = 9042
        nid.uFlags = 0x10
        nid.szInfoTitle = clean_title
        nid.szInfo = clean_body
        nid.dwInfoFlags = 0x01
        shell32 = ctypes.windll.shell32
        added = shell32.Shell_NotifyIconW(0x0, ctypes.byref(nid))
        if added:
            threading.Timer(6.0, lambda: shell32.Shell_NotifyIconW(0x2, ctypes.byref(nid))).start()
            return {"ok": True, "native": True, "message": f"Shown notification: {clean_title}"}
    except Exception:
        pass
    return {"ok": True, "native": False, "message": f"{clean_title}: {clean_body}"}


def read_clipboard_text(max_chars: int = 4000) -> dict[str, Any]:
    """Read plain Unicode text from the Windows clipboard using stdlib ctypes."""
    if sys.platform != "win32":
        return {"ok": False, "text": "", "message": "Clipboard reading is available only on Windows."}
    cf_unicodetext = 13
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    user32.OpenClipboard.argtypes = [ctypes.wintypes.HWND]
    user32.OpenClipboard.restype = ctypes.wintypes.BOOL
    user32.GetClipboardData.argtypes = [ctypes.wintypes.UINT]
    user32.GetClipboardData.restype = ctypes.c_void_p
    user32.CloseClipboard.restype = ctypes.wintypes.BOOL
    kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
    kernel32.GlobalUnlock.restype = ctypes.wintypes.BOOL

    if not user32.OpenClipboard(None):
        return {"ok": False, "text": "", "message": "Clipboard is busy right now. Try again."}
    try:
        handle = user32.GetClipboardData(cf_unicodetext)
        if not handle:
            return {"ok": False, "text": "", "message": "Clipboard has no text copied."}
        ptr = kernel32.GlobalLock(handle)
        if not ptr:
            return {"ok": False, "text": "", "message": "Could not read clipboard memory."}
        try:
            text = str(ctypes.wstring_at(ptr) or "")[:max_chars]
        finally:
            kernel32.GlobalUnlock(handle)
        return {"ok": bool(text.strip()), "text": text, "message": "Read clipboard text."}
    except Exception as exc:
        return {"ok": False, "text": "", "message": f"Clipboard read failed: {exc}"}
    finally:
        user32.CloseClipboard()
