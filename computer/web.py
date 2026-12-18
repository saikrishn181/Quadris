"""Approved web search and website navigation actions in the default browser."""

from __future__ import annotations

from collections.abc import Callable
import re
from typing import Any
from urllib.parse import quote, urlencode, urlparse
import webbrowser

BrowserOpener = Callable[[str], bool]

_COMMON_WEBSITES: dict[str, str] = {
    "google": "https://www.google.com",
    "youtube": "https://www.youtube.com",
    "github": "https://github.com",
    "gmail": "https://mail.google.com",
    "wikipedia": "https://www.wikipedia.org",
    "chatgpt": "https://chat.openai.com",
    "whatsapp": "https://web.whatsapp.com",
    "reddit": "https://www.reddit.com",
    "linkedin": "https://www.linkedin.com",
    "stackoverflow": "https://stackoverflow.com",
    "stack overflow": "https://stackoverflow.com",
    "x": "https://x.com",
    "twitter": "https://x.com",
    "maps": "https://maps.google.com",
    "google maps": "https://maps.google.com",
    "drive": "https://drive.google.com",
    "google drive": "https://drive.google.com",
    "docs": "https://docs.google.com",
    "google docs": "https://docs.google.com",
    "amazon": "https://www.amazon.in",
    "netflix": "https://www.netflix.com",
    "spotify": "https://open.spotify.com",
    "instagram": "https://www.instagram.com",
    "telegram": "https://t.me/",
}

_MOBILE_APP_SHORTCUTS: dict[str, str] = {
    "phone": "tel:",
    "dialer": "tel:",
    "call": "tel:",
    "messages": "sms:",
    "sms": "sms:",
    "mail": "mailto:",
    "email": "mailto:",
    "whatsapp": "https://wa.me/",
    "youtube": "https://www.youtube.com",
    "instagram": "https://www.instagram.com",
    "spotify": "https://open.spotify.com",
    "gmail": "https://mail.google.com",
    "maps": "https://maps.google.com",
    "google maps": "https://maps.google.com",
    "telegram": "https://t.me/",
    "reddit": "https://www.reddit.com",
    "linkedin": "https://www.linkedin.com",
    "github": "https://github.com",
    "amazon": "https://www.amazon.in",
    "netflix": "https://www.netflix.com",
    "x": "https://x.com",
    "twitter": "https://x.com",
    "google": "https://www.google.com",
    "drive": "https://drive.google.com",
    "docs": "https://docs.google.com",
    "chatgpt": "https://chat.openai.com",
}

ALLOWED_MOBILE_SCHEMES = frozenset(
    {
        "http",
        "https",
        "tel",
        "sms",
        "mailto",
        "whatsapp",
        "tg",
        "spotify",
        "instagram",
        "youtube",
        "twitter",
        "uber",
        "phonepe",
        "paytmmp",
    }
)

_NON_WEBSITE_EXTENSIONS = frozenset(
    {
        "exe",
        "bat",
        "cmd",
        "ps1",
        "msi",
        "vbs",
        "lnk",
        "url",
        "scr",
        "dll",
        "sys",
        "py",
        "txt",
        "sh",
    }
)


def resolve_website_shortcut(name: str) -> str | None:
    """Return a canonical https URL if name matches a built-in website shortcut."""
    if not isinstance(name, str):
        return None
    cleaned = name.strip().strip("\"'").lower()
    if not cleaned:
        return None
    return _COMMON_WEBSITES.get(cleaned)


def resolve_mobile_app_target(
    name: str,
    custom_apps: dict[str, str] | None = None,
) -> str | None:
    """Resolve a built-in or user-registered mobile app name to an approved URL or deep-link scheme."""
    if not isinstance(name, str):
        return None
    cleaned = re.sub(r"\s+app$", "", name.strip().strip("\"'"), flags=re.IGNORECASE).strip()
    if not cleaned:
        return None
    lowered = cleaned.lower()

    if isinstance(custom_apps, dict):
        for app_name, raw_target in custom_apps.items():
            if str(app_name).strip().lower() == lowered:
                target = str(raw_target).strip()
                scheme = target.split(":", 1)[0].lower() if ":" in target else ""
                if scheme in ALLOWED_MOBILE_SCHEMES and not any(ch.isspace() for ch in target):
                    return target
                try:
                    return normalize_website_url(target)
                except ValueError:
                    return None

    return _MOBILE_APP_SHORTCUTS.get(lowered)


def normalize_website_url(target: str) -> str:
    """Normalize and validate an http/https website URL, domain, or shortcut name."""
    if not isinstance(target, str):
        raise ValueError("Website URL or name must be a non-empty string.")

    cleaned = target.strip().strip("\"'")
    if not cleaned:
        raise ValueError("Website URL or name must be a non-empty string.")

    shortcut = resolve_website_shortcut(cleaned)
    if shortcut is not None:
        return shortcut

    if any(ch.isspace() or ord(ch) < 32 for ch in cleaned):
        raise ValueError("Website URL cannot contain spaces or control characters.")

    if "://" in cleaned:
        scheme = cleaned.split("://", 1)[0].lower()
        if scheme not in {"http", "https"}:
            raise ValueError(
                f"Blocked unsupported URL scheme '{scheme}'. Only http and https are allowed."
            )
        candidate = cleaned
    elif ":" in cleaned:
        prefix, rest = cleaned.split(":", 1)
        if not re.fullmatch(r"\d{1,5}(?:[/?#].*)?", rest) or (
            "." not in prefix and prefix.lower() not in {"localhost", "127.0.0.1"}
        ):
            raise ValueError(
                f"Blocked unsupported URL scheme '{prefix.lower()}'. Only http and https are allowed."
            )
        scheme_prefix = "http" if prefix.lower() in {"localhost", "127.0.0.1"} else "https"
        candidate = f"{scheme_prefix}://{cleaned}"
    else:
        host_part = cleaned.split("/", 1)[0]
        if host_part.lower() not in {"localhost", "127.0.0.1"} and "." not in host_part:
            raise ValueError(f"'{cleaned}' is not a known website or valid domain.")
        scheme_prefix = "http" if host_part.lower() in {"localhost", "127.0.0.1"} else "https"
        candidate = f"{scheme_prefix}://{cleaned}"

    parsed = urlparse(candidate)
    hostname = (parsed.hostname or "").lower()
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.netloc
        or not hostname
        or hostname.startswith(".")
        or hostname.endswith(".")
        or ".." in hostname
    ):
        raise ValueError(f"Invalid website URL '{target}'.")

    labels = hostname.split(".")
    if any(not label for label in labels):
        raise ValueError(f"Invalid website hostname in '{target}'.")

    if "://" not in cleaned and hostname not in {"localhost", "127.0.0.1"}:
        tld = labels[-1]
        if tld in _NON_WEBSITE_EXTENSIONS or not re.fullmatch(r"[a-z]{2,24}", tld):
            raise ValueError(f"'{target}' does not look like a valid website domain.")

    return candidate


def build_search_url(query: str) -> str:
    """Build a URL-encoded web search URL for the given query."""
    cleaned = query.strip() if isinstance(query, str) else ""
    if not cleaned:
        raise ValueError("Search query must be a non-empty string.")
    params = urlencode({"q": cleaned})
    return f"https://www.google.com/search?{params}"


_SITE_SEARCH_ENDPOINTS: dict[str, tuple[str, str]] = {
    "youtube": ("https://www.youtube.com/results", "search_query"),
    "google": ("https://www.google.com/search", "q"),
    "chrome": ("https://www.google.com/search", "q"),
    "github": ("https://github.com/search", "q"),
    "wikipedia": ("https://en.wikipedia.org/w/index.php", "search"),
    "reddit": ("https://www.reddit.com/search/", "q"),
    "amazon": ("https://www.amazon.in/s", "k"),
}


def build_site_search_url(site: str, query: str) -> str:
    """Build a validated https search URL for a supported website shortcut."""
    cleaned_site = site.strip().lower() if isinstance(site, str) else ""
    cleaned_query = query.strip() if isinstance(query, str) else ""
    if not cleaned_query:
        raise ValueError("Search query must be a non-empty string.")
    if cleaned_site == "spotify":
        return f"https://open.spotify.com/search/{quote(cleaned_query, safe='')}"
    target = _SITE_SEARCH_ENDPOINTS.get(cleaned_site)
    if target is None:
        raise ValueError(f"Unsupported site search '{site}'.")
    base_url, param_name = target
    return f"{base_url}?{urlencode({param_name: cleaned_query})}"


def _open_in_browser(
    url: str,
    opener: BrowserOpener | None,
    error_prefix: str,
    success_message: str,
) -> dict[str, Any]:
    """Open a validated URL using the default browser or injected opener."""
    open_fn = opener or webbrowser.open
    try:
        opened = bool(open_fn(url))
    except Exception as exc:
        return {"ok": False, "error": f"{error_prefix}: {exc}"}

    if not opened:
        return {
            "ok": False,
            "url": url,
            "error": "Browser could not be opened automatically on this system.",
        }

    return {
        "ok": True,
        "url": url,
        "message": success_message,
    }


def open_website(url: str, opener: BrowserOpener | None = None) -> dict[str, Any]:
    """Open an approved http/https website in the user's default browser."""
    try:
        normalized_url = normalize_website_url(url)
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}

    return _open_in_browser(
        url=normalized_url,
        opener=opener,
        error_prefix="Could not open browser for website",
        success_message=f"Opened website {normalized_url}.",
    )


def build_email_draft_url(
    to: str = "",
    subject: str = "",
    body: str = "",
    provider: str = "gmail",
) -> str:
    """Build a safe Gmail compose or mailto draft URL without sending the message."""
    clean_to = to.strip() if isinstance(to, str) else ""
    clean_subject = subject.strip() if isinstance(subject, str) else ""
    clean_body = body.strip() if isinstance(body, str) else ""
    if not clean_body and not clean_subject:
        raise ValueError("Email draft requires at least a body or subject.")
    if any(ord(ch) < 32 for ch in clean_to) or any(ch.isspace() for ch in clean_to.replace(",", "")):
        raise ValueError("Recipient email contains invalid characters.")

    chosen = (provider or "gmail").strip().lower()
    if chosen == "mailto":
        params: dict[str, str] = {}
        if clean_subject:
            params["subject"] = clean_subject
        if clean_body:
            params["body"] = clean_body
        query = urlencode(params)
        return f"mailto:{clean_to}?{query}" if query else f"mailto:{clean_to}"

    if chosen != "gmail":
        raise ValueError(f"Unsupported email provider '{provider}'. Use 'gmail' or 'mailto'.")

    gmail_params: dict[str, str] = {"view": "cm", "fs": "1"}
    if clean_to:
        gmail_params["to"] = clean_to
    if clean_subject:
        gmail_params["su"] = clean_subject
    if clean_body:
        gmail_params["body"] = clean_body
    return f"https://mail.google.com/mail/?{urlencode(gmail_params)}"


def draft_email(
    to: str = "",
    subject: str = "",
    body: str = "",
    provider: str = "gmail",
    opener: BrowserOpener | None = None,
) -> dict[str, Any]:
    """Open a pre-filled email draft in Gmail or default mail app without sending it."""
    try:
        url = build_email_draft_url(to=to, subject=subject, body=body, provider=provider)
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}

    target_note = f" to {to.strip()}" if to.strip() else ""
    return _open_in_browser(
        url=url,
        opener=opener,
        error_prefix="Could not open email draft",
        success_message=f"Opened email draft{target_note} in {provider}.",
    )


def web_search(query: str, opener: BrowserOpener | None = None) -> dict[str, Any]:
    """Open a web search query in the user's default browser."""
    try:
        url = build_search_url(query)
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}

    return _open_in_browser(
        url=url,
        opener=opener,
        error_prefix="Could not open browser for search",
        success_message=f"Opened web search for '{query.strip()}'.",
    )
