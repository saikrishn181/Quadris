"""Scans installed desktop programs and audio hardware devices without shell execution."""

from __future__ import annotations

import importlib
import os
from pathlib import Path
import platform
import sys
from typing import Any


def _scan_windows_registry_programs() -> list[dict[str, str]]:
    """Read installed Windows application names from HKLM/HKCU Uninstall keys."""
    try:
        winreg = importlib.import_module("winreg")
    except ImportError:
        return []

    uninstall_subkey = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
    wow64_subkey = r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"
    targets = [
        (winreg.HKEY_LOCAL_MACHINE, uninstall_subkey),
        (winreg.HKEY_LOCAL_MACHINE, wow64_subkey),
        (winreg.HKEY_CURRENT_USER, uninstall_subkey),
    ]

    found: dict[str, dict[str, str]] = {}
    for root_key, subkey_path in targets:
        try:
            with winreg.OpenKey(root_key, subkey_path) as parent_key:
                subkey_count = winreg.QueryInfoKey(parent_key)[0]
                for idx in range(subkey_count):
                    try:
                        child_name = winreg.EnumKey(parent_key, idx)
                        with winreg.OpenKey(parent_key, child_name) as item_key:
                            display_name, _ = winreg.QueryValueEx(item_key, "DisplayName")
                    except OSError:
                        continue
                    clean_name = str(display_name).strip()
                    if not clean_name:
                        continue
                    location = ""
                    try:
                        raw_loc, _ = winreg.QueryValueEx(item_key, "InstallLocation")
                        location = str(raw_loc).strip()
                    except OSError:
                        pass
                    key = clean_name.lower()
                    if key not in found:
                        found[key] = {
                            "name": clean_name,
                            "location": location,
                            "source": "windows_registry",
                        }
        except OSError:
            continue

    return list(found.values())


def _scan_start_menu_shortcuts(search_roots: list[Path] | None = None) -> list[dict[str, str]]:
    """Collect Windows Start Menu application shortcut names (.lnk)."""
    roots = search_roots
    if roots is None:
        roots = []
        program_data = os.environ.get("ProgramData")
        app_data = os.environ.get("APPDATA")
        if program_data:
            roots.append(Path(program_data) / "Microsoft" / "Windows" / "Start Menu" / "Programs")
        if app_data:
            roots.append(Path(app_data) / "Microsoft" / "Windows" / "Start Menu" / "Programs")

    found: dict[str, dict[str, str]] = {}
    for root in roots:
        if not root.is_dir():
            continue
        for shortcut in root.rglob("*.lnk"):
            name = shortcut.stem.strip()
            if not name:
                continue
            key = name.lower()
            if key not in found:
                found[key] = {
                    "name": name,
                    "location": str(shortcut),
                    "source": "start_menu",
                }
    return list(found.values())


def _scan_posix_desktop_entries(search_roots: list[Path] | None = None) -> list[dict[str, str]]:
    """Read application names from standard .desktop files on Linux/POSIX systems."""
    roots = search_roots or [
        Path("/usr/share/applications"),
        Path("/usr/local/share/applications"),
        Path.home() / ".local" / "share" / "applications",
    ]
    found: dict[str, dict[str, str]] = {}
    for root in roots:
        if not root.is_dir():
            continue
        for entry in sorted(root.glob("*.desktop")):
            try:
                lines = entry.read_text(encoding="utf-8", errors="ignore").splitlines()
            except OSError:
                continue
            name = ""
            exec_cmd = ""
            in_desktop_entry = False
            for raw_line in lines:
                line = raw_line.strip()
                if line.startswith("["):
                    in_desktop_entry = line == "[Desktop Entry]"
                    continue
                if not in_desktop_entry or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                if k.strip() == "Name" and not name:
                    name = v.strip()
                elif k.strip() == "Exec" and not exec_cmd:
                    exec_cmd = v.strip()
            if name and name.lower() not in found:
                found[name.lower()] = {
                    "name": name,
                    "location": exec_cmd or str(entry),
                    "source": "desktop_entry",
                }
    return list(found.values())


def scan_installed_programs(
    shortcut_roots: list[Path] | None = None,
    desktop_roots: list[Path] | None = None,
) -> list[dict[str, str]]:
    """Scan installed programs safely for the active OS without invoking a shell."""
    merged: dict[str, dict[str, str]] = {}
    if sys.platform == "win32":
        items = _scan_windows_registry_programs() + _scan_start_menu_shortcuts(shortcut_roots)
    else:
        items = _scan_posix_desktop_entries(desktop_roots)
        if shortcut_roots:
            items.extend(_scan_start_menu_shortcuts(shortcut_roots))

    for item in items:
        key = item["name"].strip().lower()
        if key and key not in merged:
            merged[key] = item

    return sorted(merged.values(), key=lambda entry: entry["name"].lower())


def scan_connected_devices() -> dict[str, Any]:
    """Inspect OS hardware details and audio input/output devices in memory."""
    audio_inputs: list[str] = []
    audio_outputs: list[str] = []
    try:
        sd = importlib.import_module("sounddevice")
        devices = sd.query_devices()
        for dev in devices:
            name = str(dev.get("name", "")).strip()
            if not name:
                continue
            if int(dev.get("max_input_channels", 0)) > 0 and name not in audio_inputs:
                audio_inputs.append(name)
            if int(dev.get("max_output_channels", 0)) > 0 and name not in audio_outputs:
                audio_outputs.append(name)
    except Exception:
        pass

    return {
        "os": platform.system(),
        "release": platform.release(),
        "machine": platform.machine(),
        "cpu_count": os.cpu_count() or 0,
        "audio_inputs": audio_inputs,
        "audio_outputs": audio_outputs,
    }


def scan_device_summary(
    shortcut_roots: list[Path] | None = None,
    desktop_roots: list[Path] | None = None,
) -> dict[str, Any]:
    """Return installed programs count, names, and hardware summary for this device."""
    programs = scan_installed_programs(
        shortcut_roots=shortcut_roots,
        desktop_roots=desktop_roots,
    )
    devices = scan_connected_devices()
    program_names = [item["name"] for item in programs]
    sample_names = ", ".join(program_names[:20])
    extra_note = f" (and {len(program_names) - 20} more)" if len(program_names) > 20 else ""

    if program_names:
        prog_line = f"These are the total {len(program_names)} installed programs detected on your device: {sample_names}{extra_note}."
    else:
        prog_line = "No installed desktop programs matched standard application folders on this system."

    hw_line = (
        f"System: {devices['os']} {devices['release']} ({devices['machine']}), "
        f"Microphones: {len(devices['audio_inputs'])}, Speakers: {len(devices['audio_outputs'])}."
    )
    return {
        "ok": True,
        "program_count": len(program_names),
        "programs": programs,
        "devices": devices,
        "message": f"{prog_line}\n{hw_line}",
    }
