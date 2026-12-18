from __future__ import annotations

from http import HTTPStatus
from http.server import BaseHTTPRequestHandler
import json
import os
import urllib.error
import urllib.request

DEFAULT_GITHUB_REPO = "saikrishn181/Quadris"
DEFAULT_APK_ASSET_NAME = "Quadris-latest.apk"


def _github_repo() -> str:
    raw = str(os.environ.get("QUADRIS_GITHUB_REPO", "")).strip()
    return raw if "/" in raw else DEFAULT_GITHUB_REPO


def fallback_apk_download_url(repo: str | None = None) -> str:
    """Return the direct GitHub latest-release APK asset URL."""
    target_repo = repo or _github_repo()
    return f"https://github.com/{target_repo}/releases/latest/download/{DEFAULT_APK_ASSET_NAME}"


def _fetch_release_apk_url(api_url: str, timeout: float = 5.0) -> str | None:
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

    apk_urls: list[str] = []
    for asset in assets:
        if not isinstance(asset, dict):
            continue
        name = str(asset.get("name", "")).strip()
        dl_url = str(asset.get("browser_download_url", "")).strip()
        if name.lower().endswith(".apk") and dl_url.startswith("https://"):
            if name == DEFAULT_APK_ASSET_NAME:
                return dl_url
            apk_urls.append(dl_url)
    return apk_urls[0] if apk_urls else None


def resolve_latest_apk_download_url(repo: str | None = None, timeout: float = 5.0) -> str:
    """Look up the newest APK release asset on GitHub with safe fallback."""
    target_repo = repo or _github_repo()
    for endpoint in (
        f"https://api.github.com/repos/{target_repo}/releases/latest",
        f"https://api.github.com/repos/{target_repo}/releases/tags/latest",
    ):
        found = _fetch_release_apk_url(endpoint, timeout=timeout)
        if found:
            return found
    return fallback_apk_download_url(target_repo)


class handler(BaseHTTPRequestHandler):
    """Vercel serverless endpoint redirecting directly to the newest GitHub APK."""

    def do_HEAD(self) -> None:
        dl_url = resolve_latest_apk_download_url()
        self.send_response(HTTPStatus.FOUND)
        self.send_header("Location", dl_url)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self) -> None:
        dl_url = resolve_latest_apk_download_url()
        self.send_response(HTTPStatus.FOUND)
        self.send_header("Location", dl_url)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", "0")
        self.end_headers()
