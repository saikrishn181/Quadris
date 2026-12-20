"""Approval-first local file organizer strictly confined to allowed folders."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
import re
import shutil
from typing import Any

from config.settings import Settings
from safety.permissions import SHORTCUT_EXTENSIONS, resolve_safe_path

CATEGORY_EXTENSIONS: dict[str, str] = {
    ".png": "Images",
    ".jpg": "Images",
    ".jpeg": "Images",
    ".gif": "Images",
    ".webp": "Images",
    ".svg": "Images",
    ".bmp": "Images",
    ".pdf": "Documents",
    ".doc": "Documents",
    ".docx": "Documents",
    ".txt": "Documents",
    ".md": "Documents",
    ".rtf": "Documents",
    ".xls": "Documents",
    ".xlsx": "Documents",
    ".ppt": "Documents",
    ".pptx": "Documents",
    ".csv": "Documents",
    ".mp4": "Videos",
    ".mkv": "Videos",
    ".mov": "Videos",
    ".avi": "Videos",
    ".webm": "Videos",
    ".mp3": "Audio",
    ".wav": "Audio",
    ".flac": "Audio",
    ".m4a": "Audio",
    ".ogg": "Audio",
    ".aac": "Audio",
    ".zip": "Archives",
    ".rar": "Archives",
    ".7z": "Archives",
    ".tar": "Archives",
    ".gz": "Archives",
    ".exe": "Installers",
    ".msi": "Installers",
    ".apk": "Installers",
    ".dmg": "Installers",
    ".deb": "Installers",
    ".py": "Code",
    ".js": "Code",
    ".ts": "Code",
    ".html": "Code",
    ".css": "Code",
    ".json": "Code",
    ".xml": "Code",
    ".kt": "Code",
    ".java": "Code",
    ".c": "Code",
    ".cpp": "Code",
}

_ORGANIZE_RE = re.compile(
    r"^(?:(?:hey|ok(?:ay)?)\s+quadris[,:\s]*)?"
    r"(?:please\s+)?(?:organize|organise|sort|clean\s+up|tidy(?:\s+up)?)"
    r"(?:\s+(?:my|the))?\s+(?P<target>downloads|documents|desktop|folder\s+.+?)[.!?]*$",
    re.IGNORECASE,
)


def parse_organize_request(user_text: str) -> str | None:
    """Return requested folder hint (e.g. 'downloads') or None."""
    match = _ORGANIZE_RE.fullmatch(str(user_text or "").strip())
    if not match:
        return None
    raw = match.group("target").strip()
    if raw.lower().startswith("folder "):
        raw = raw[7:].strip().strip("\"'")
    return raw or None


def resolve_target_folder(folder_hint: str, settings: Settings) -> tuple[Path | None, str]:
    """Resolve a folder hint strictly inside settings.allowed_folders."""
    hint = str(folder_hint or "").strip()
    if not hint:
        return None, "Folder name cannot be empty."
    if hint.lower() in {"downloads", "documents", "desktop"}:
        candidate = Path.home() / hint.capitalize()
        resolved, reason = resolve_safe_path(candidate, settings.allowed_folders)
        if resolved is not None and resolved.is_dir():
            return resolved, reason
        for allowed in settings.allowed_folders:
            if Path(allowed).name.lower() == hint.lower():
                alt, alt_reason = resolve_safe_path(allowed, settings.allowed_folders)
                if alt is not None and alt.is_dir():
                    return alt, alt_reason
        return None, f"Folder '{hint}' is not inside your allowed folders."
    resolved, reason = resolve_safe_path(hint, settings.allowed_folders)
    if resolved is None:
        return None, reason
    if not resolved.is_dir():
        return None, f"Folder '{resolved}' does not exist."
    return resolved, reason


def plan_folder_organization(
    folder_hint: str,
    settings: Settings,
    *,
    max_files: int = 200,
) -> dict[str, Any]:
    """Inspect top-level files and build a non-destructive move plan without changing disk."""
    target_dir, reason = resolve_target_folder(folder_hint, settings)
    if target_dir is None:
        return {"ok": False, "error": reason, "moves": [], "counts": {}}

    moves: list[dict[str, str]] = []
    counts: Counter[str] = Counter()
    for entry in sorted(target_dir.iterdir(), key=lambda p: p.name.lower()):
        if len(moves) >= max_files:
            break
        if entry.name.startswith(".") or entry.is_symlink() or not entry.is_file():
            continue
        suffix = entry.suffix.lower()
        if suffix in SHORTCUT_EXTENSIONS:
            continue
        category = CATEGORY_EXTENSIONS.get(suffix)
        if not category:
            continue
        dest_dir = target_dir / category
        moves.append(
            {
                "src": str(entry),
                "dest_dir": str(dest_dir),
                "filename": entry.name,
                "category": category,
            }
        )
        counts[category] += 1

    return {
        "ok": True,
        "folder": str(target_dir),
        "moves": moves,
        "counts": dict(counts),
        "preview": format_organization_preview(str(target_dir), moves, dict(counts)),
    }


def format_organization_preview(
    folder: str,
    moves: list[dict[str, str]],
    counts: dict[str, int],
) -> str:
    """Summarize proposed subfolder moves clearly for explicit user approval."""
    if not moves:
        return f"Nothing to organize inside '{folder}'."
    breakdown = ", ".join(f"{cat}: {num}" for cat, num in sorted(counts.items()))
    return (
        f"Allow Quadris to organize {len(moves)} file(s) inside '{folder}'?\n\n"
        f"Subfolders to use: {breakdown}\n"
        "No files will be deleted or overwritten."
    )


def _unique_destination(dest_dir: Path, filename: str) -> Path:
    candidate = dest_dir / filename
    if not candidate.exists():
        return candidate
    stem = candidate.stem
    suffix = candidate.suffix
    counter = 1
    while True:
        alt = dest_dir / f"{stem}_{counter}{suffix}"
        if not alt.exists():
            return alt
        counter += 1


def apply_folder_organization(plan: dict[str, Any]) -> dict[str, Any]:
    """Execute an approved move plan without deleting or overwriting any file."""
    moves = list(plan.get("moves") or [])
    if not plan.get("ok") or not moves:
        return {"ok": False, "moved": 0, "error": "No valid move plan to execute."}
    moved = 0
    errors: list[str] = []
    for item in moves:
        src = Path(item["src"])
        dest_dir = Path(item["dest_dir"])
        if not src.is_file() or src.is_symlink():
            continue
        try:
            dest_dir.mkdir(parents=True, exist_ok=True)
            dest = _unique_destination(dest_dir, item["filename"])
            shutil.move(str(src), str(dest))
            moved += 1
        except OSError as exc:
            errors.append(f"{item['filename']}: {exc}")
    if errors and moved == 0:
        return {"ok": False, "moved": 0, "error": "; ".join(errors[:3])}
    msg = f"Organized {moved} file(s) into category subfolders."
    if errors:
        msg += f" ({len(errors)} skipped due to errors.)"
    return {"ok": True, "moved": moved, "message": msg, "errors": errors}
