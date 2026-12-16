"""Approved web search actions opening in the user's default browser."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any
from urllib.parse import urlencode
import webbrowser

BrowserOpener = Callable[[str], bool]


def build_search_url(query: str) -> str:
    """Build a URL-encoded web search URL for the given query."""
    cleaned = query.strip() if isinstance(query, str) else ""
    if not cleaned:
        raise ValueError("Search query must be a non-empty string.")
    params = urlencode({"q": cleaned})
    return f"https://www.google.com/search?{params}"


def web_search(query: str, opener: BrowserOpener | None = None) -> dict[str, Any]:
    """Open a web search query in the user's default browser."""
    try:
        url = build_search_url(query)
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}

    open_fn = opener or webbrowser.open
    try:
        opened = bool(open_fn(url))
    except Exception as exc:
        return {"ok": False, "error": f"Could not open browser for search: {exc}"}

    if not opened:
        return {
            "ok": False,
            "url": url,
            "error": "Browser could not be opened automatically on this system.",
        }

    return {
        "ok": True,
        "url": url,
        "message": f"Opened web search for '{query.strip()}'.",
    }
