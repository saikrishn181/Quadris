"""Approved filesystem operations: search_files (max 20) and create_folder."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from config.settings import Settings
from safety.permissions import SHORTCUT_EXTENSIONS, resolve_safe_path

MAX_SEARCH_RESULTS = 20


def find_files(
    query: str,
    root_dir: Path,
    max_results: int = MAX_SEARCH_RESULTS,
) -> list[str]:
    """Search inside root_dir for non-symlink, non-shortcut files matching query."""
    cleaned_query = query.strip().lower()
    if not cleaned_query or not root_dir.exists() or not root_dir.is_dir():
        return []

    matches: list[str] = []
    for current_root, dir_names, file_names in os.walk(root_dir, followlinks=False):
        current_path = Path(current_root)
        dir_names[:] = sorted(
            name for name in dir_names if not (current_path / name).is_symlink()
        )
        for file_name in sorted(file_names):
            candidate = current_path / file_name
            if candidate.is_symlink() or candidate.suffix.lower() in SHORTCUT_EXTENSIONS:
                continue
            if cleaned_query in file_name.lower():
                matches.append(str(candidate))
                if len(matches) >= max_results:
                    return matches
    return matches


def search_files(
    query: str,
    allowed_folders: list[str] | list[Path],
    max_results: int = MAX_SEARCH_RESULTS,
) -> dict[str, Any]:
    """Search for files matching query across allowed folders (capped at 20 results)."""
    if not isinstance(query, str) or not query.strip():
        return {"ok": False, "error": "Search query must be a non-empty string."}
    if max_results <= 0:
        return {"ok": False, "error": "max_results must be positive."}

    capped_limit = min(max_results, MAX_SEARCH_RESULTS)
    matches: list[str] = []

    for folder_entry in allowed_folders:
        resolved_root, _ = resolve_safe_path(folder_entry, allowed_folders)
        if resolved_root is None or not resolved_root.exists():
            continue
        remaining = capped_limit - len(matches)
        if remaining <= 0:
            break
        matches.extend(find_files(query, resolved_root, max_results=remaining))

    if not matches:
        return {
            "ok": True,
            "matches": [],
            "count": 0,
            "message": f"No files found matching '{query.strip()}'.",
        }

    preview = "\n".join(matches)
    return {
        "ok": True,
        "matches": matches,
        "count": len(matches),
        "message": f"Found {len(matches)} file(s):\n{preview}",
    }


def create_folder(
    folder_path: str | Path,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Create a folder strictly inside allowed_folders."""
    active_settings = settings or Settings()
    resolved, reason = resolve_safe_path(folder_path, active_settings.allowed_folders)
    if resolved is None:
        return {"ok": False, "error": reason}

    if resolved.exists():
        if resolved.is_dir():
            return {
                "ok": True,
                "path": str(resolved),
                "created": False,
                "message": f"Folder already exists: {resolved}",
            }
        return {
            "ok": False,
            "error": f"A file already exists at '{resolved}'.",
        }

    try:
        resolved.mkdir(parents=True, exist_ok=False)
    except OSError as exc:
        return {"ok": False, "error": f"Could not create folder '{resolved}': {exc}"}

    return {
        "ok": True,
        "path": str(resolved),
        "created": True,
        "message": f"Created folder: {resolved}",
    }


def create_note(
    title: str,
    content: str,
    open_in_app: bool = True,
    settings: Settings | None = None,
    launcher: Any | None = None,
) -> dict[str, Any]:
    """Save a UTF-8 .txt note inside allowed_folders and optionally open it in Notepad."""
    import re
    import subprocess
    from computer.apps import _find_installed_executable, resolve_app_executable

    clean_title = title.strip() if isinstance(title, str) else ""
    clean_content = content.strip() if isinstance(content, str) else ""
    if not clean_title or not clean_content:
        return {"ok": False, "error": "Note title and content must be non-empty."}

    active_settings = settings or Settings()
    if not active_settings.allowed_folders:
        return {"ok": False, "error": "No allowed folders configured for saving notes."}

    safe_slug = re.sub(r"[^A-Za-z0-9._-]+", "_", clean_title).strip("._") or "quadris_note"
    if not safe_slug.lower().endswith(".txt"):
        safe_slug = f"{safe_slug}.txt"

    base_folder = Path(active_settings.allowed_folders[0]).expanduser()
    resolved, reason = resolve_safe_path(base_folder / safe_slug, active_settings.allowed_folders)
    if resolved is None:
        return {"ok": False, "error": reason}

    try:
        resolved.parent.mkdir(parents=True, exist_ok=True)
        resolved.write_text(f"{clean_title}\n\n{clean_content}\n", encoding="utf-8")
    except OSError as exc:
        return {"ok": False, "error": f"Could not save note '{resolved}': {exc}"}

    opened_with = ""
    if open_in_app:
        notepad_exe = resolve_app_executable("Notepad", active_settings.allowed_apps)
        exe_path = _find_installed_executable(notepad_exe) if notepad_exe else None
        if exe_path:
            launch_fn = launcher or (lambda cmd: subprocess.Popen(cmd, shell=False))
            try:
                launch_fn([exe_path, str(resolved)])
                opened_with = "Notepad"
            except OSError:
                opened_with = ""

    suffix = f" and opened in {opened_with}" if opened_with else ""
    return {
        "ok": True,
        "path": str(resolved),
        "title": clean_title,
        "content": clean_content,
        "opened_with": opened_with,
        "message": f"Saved note to {resolved}{suffix}.",
    }
