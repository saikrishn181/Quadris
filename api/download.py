from __future__ import annotations

from http import HTTPStatus
from http.server import BaseHTTPRequestHandler
import json
import os
import urllib.error
import urllib.parse
import urllib.request

DEFAULT_GITHUB_REPO = "saikrishn181/Quadris"
DEFAULT_APK_ASSET_NAME = "Quadris-latest.apk"
DEFAULT_EXE_ASSET_NAME = "Quadris-latest.exe"

TARGET_ASSETS: dict[str, tuple[str, str]] = {
    "android": (".apk", DEFAULT_APK_ASSET_NAME),
    "windows": (".exe", DEFAULT_EXE_ASSET_NAME),
}


def _github_repo() -> str:
    raw = str(os.environ.get("QUADRIS_GITHUB_REPO", "")).strip()
    return raw if "/" in raw else DEFAULT_GITHUB_REPO


def normalize_download_target(raw_target: str | None) -> str:
    """Normalize a download query target to 'android' or 'windows'."""
    value = str(raw_target or "").strip().lower()
    if value in {"windows", "win", "win32", "win64", "exe", "desktop", "pc"}:
        return "windows"
    return "android"


def parse_download_target_from_path(request_path: str) -> str:
    """Extract download target ('android' or 'windows') from request query parameters."""
    parsed = urllib.parse.urlparse(request_path or "")
    params = urllib.parse.parse_qs(parsed.query)
    for key in ("target", "platform", "os"):
        values = params.get(key)
        if values and values[0].strip():
            return normalize_download_target(values[0])
    return "android"


def fallback_download_url(target: str = "android", repo: str | None = None) -> str:
    """Return the direct GitHub latest-release asset URL for Android or Windows."""
    normalized = normalize_download_target(target)
    _, asset_name = TARGET_ASSETS[normalized]
    target_repo = repo or _github_repo()
    return f"https://github.com/{target_repo}/releases/latest/download/{asset_name}"


def fallback_apk_download_url(repo: str | None = None) -> str:
    """Return the direct GitHub latest-release APK asset URL."""
    return fallback_download_url(target="android", repo=repo)


def _fetch_release_asset_url(
    api_url: str,
    extension: str,
    preferred_name: str,
    timeout: float = 5.0,
) -> str | None:
    req = urllib.request.Request(
        api_url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "Quadris-Download/1.0",
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status != HTTPStatus.OK:
                return None
            payload = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, json.JSONDecodeError, ValueError):
        return None

    if not isinstance(payload, dict):
        return None
    assets = payload.get("assets")
    if not isinstance(assets, list):
        return None

    matches: list[str] = []
    for asset in assets:
        if not isinstance(asset, dict):
            continue
        name = str(asset.get("name", "")).strip()
        dl_url = str(asset.get("browser_download_url", "")).strip()
        if name.lower().endswith(extension) and dl_url.startswith("https://"):
            if name == preferred_name:
                return dl_url
            matches.append(dl_url)
    return matches[0] if matches else None


def resolve_latest_download_url(
    target: str = "android",
    repo: str | None = None,
    timeout: float = 5.0,
) -> str:
    """Look up the newest release asset for Android or Windows on GitHub with safe fallback."""
    normalized = normalize_download_target(target)
    extension, preferred_name = TARGET_ASSETS[normalized]
    target_repo = repo or _github_repo()
    for endpoint in (
        f"https://api.github.com/repos/{target_repo}/releases/latest",
        f"https://api.github.com/repos/{target_repo}/releases/tags/latest",
    ):
        found = _fetch_release_asset_url(
            endpoint,
            extension=extension,
            preferred_name=preferred_name,
            timeout=timeout,
        )
        if found:
            return found
    return fallback_download_url(target=normalized, repo=target_repo)


def resolve_latest_apk_download_url(repo: str | None = None, timeout: float = 5.0) -> str:
    """Look up the newest APK release asset on GitHub with safe fallback."""
    return resolve_latest_download_url(target="android", repo=repo, timeout=timeout)


class handler(BaseHTTPRequestHandler):
    """Vercel serverless endpoint redirecting directly to the newest GitHub APK or EXE."""

    def _send_redirect(self) -> None:
        target = parse_download_target_from_path(self.path)
        dl_url = resolve_latest_download_url(target=target)
        self.send_response(HTTPStatus.FOUND)
        self.send_header("Location", dl_url)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_HEAD(self) -> None:
        self._send_redirect()

    def do_GET(self) -> None:
        self._send_redirect()
