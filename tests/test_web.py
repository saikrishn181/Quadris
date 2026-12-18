"""Unit tests for computer/web.py."""

from __future__ import annotations

import unittest

from computer.web import (
    build_email_draft_url,
    build_search_url,
    build_site_search_url,
    draft_email,
    normalize_website_url,
    open_website,
    resolve_mobile_app_target,
    web_search,
)


class TestWeb(unittest.TestCase):
    """Tests for URL validation, website navigation, and default browser web search."""

    def test_build_search_url(self) -> None:
        """Verify search query URL formatting and empty query rejection."""
        url = build_search_url("python 3.12 pyside6")
        self.assertEqual(url, "https://www.google.com/search?q=python+3.12+pyside6")

        with self.assertRaises(ValueError):
            build_search_url("   ")

    def test_normalize_website_url_allows_safe_sites_and_blocks_unsafe_schemes(self) -> None:
        """Verify safe URLs, domains, and shortcuts normalize while unsafe schemes are rejected."""
        self.assertEqual(normalize_website_url("youtube"), "https://www.youtube.com")
        self.assertEqual(normalize_website_url("github.com"), "https://github.com")
        self.assertEqual(
            normalize_website_url("https://docs.python.org/3/"),
            "https://docs.python.org/3/",
        )
        self.assertEqual(normalize_website_url("localhost:8090"), "http://localhost:8090")

        for unsafe in (
            "file:///etc/passwd",
            "javascript:alert(1)",
            "data:text/html,hello",
            "powershell.exe",
            "not a domain",
            "   ",
        ):
            with self.assertRaises(ValueError, msg=f"Expected rejection for {unsafe}"):
                normalize_website_url(unsafe)

    def test_open_website_calls_opener_and_handles_errors(self) -> None:
        """Verify open_website opens normalized URLs and fails safely on blocked schemes."""
        opened_urls: list[str] = []

        ok_res = open_website("github.com", opener=lambda u: opened_urls.append(u) or True)
        self.assertTrue(ok_res["ok"])
        self.assertEqual(opened_urls, ["https://github.com"])

        blocked_res = open_website("javascript:alert(1)", opener=lambda u: True)
        self.assertFalse(blocked_res["ok"])
        self.assertIn("http and https", blocked_res["error"])

        fail_res = open_website("youtube", opener=lambda u: False)
        self.assertFalse(fail_res["ok"])
        self.assertIn("Browser could not be opened", fail_res["error"])

    def test_web_search_calls_opener_and_handles_failure(self) -> None:
        """Verify web_search passes the built URL to the browser opener."""
        opened_urls: list[str] = []

        ok_res = web_search("ollama tools", opener=lambda u: opened_urls.append(u) or True)
        self.assertTrue(ok_res["ok"])
        self.assertEqual(opened_urls, ["https://www.google.com/search?q=ollama+tools"])

        fail_res = web_search("ollama tools", opener=lambda u: False)
        self.assertFalse(fail_res["ok"])
        self.assertIn("Browser could not be opened", fail_res["error"])

    def test_build_site_search_url(self) -> None:
        """Verify site-scoped search URLs for YouTube, GitHub, Wikipedia, and error cases."""
        self.assertEqual(
            build_site_search_url("youtube", "AI tutorial"),
            "https://www.youtube.com/results?search_query=AI+tutorial",
        )
        self.assertEqual(
            build_site_search_url("github", "quadris"),
            "https://github.com/search?q=quadris",
        )
        self.assertEqual(
            build_site_search_url("chrome", "compacted meaning"),
            "https://www.google.com/search?q=compacted+meaning",
        )
        self.assertEqual(
            build_site_search_url("spotify", "Kalyani song"),
            "https://open.spotify.com/search/Kalyani%20song",
        )
        with self.assertRaises(ValueError):
            build_site_search_url("youtube", "   ")
        with self.assertRaises(ValueError):
            build_site_search_url("unknownsite", "ai")

    def test_resolve_mobile_app_target(self) -> None:
        """Verify built-in and custom mobile deep-link targets validate safely."""
        self.assertEqual(resolve_mobile_app_target("Phone"), "tel:")
        self.assertEqual(resolve_mobile_app_target("whatsapp app"), "https://wa.me/")
        self.assertEqual(
            resolve_mobile_app_target("PayApp", {"PayApp": "phonepe://pay"}),
            "phonepe://pay",
        )
        self.assertIsNone(
            resolve_mobile_app_target("Evil", {"Evil": "javascript:alert(1)"})
        )

    def test_build_and_open_email_draft(self) -> None:
        """Verify Gmail and mailto draft URL builders validate and open cleanly."""
        gmail_url = build_email_draft_url(
            to="alice@example.com",
            subject="Meeting",
            body="Running 10 minutes late",
            provider="gmail",
        )
        self.assertIn("mail.google.com/mail/", gmail_url)
        self.assertIn("alice%40example.com", gmail_url)

        mailto_url = build_email_draft_url(
            to="bob@example.com",
            subject="Hello",
            body="Hi Bob",
            provider="mailto",
        )
        self.assertTrue(mailto_url.startswith("mailto:bob@example.com?"))

        opened: list[str] = []
        res = draft_email(
            to="alice@example.com",
            body="Hello",
            opener=lambda u: opened.append(u) or True,
        )
        self.assertTrue(res["ok"])
        self.assertEqual(len(opened), 1)

        bad_res = draft_email(to="bad\nemail", body="Hi", opener=lambda u: True)
        self.assertFalse(bad_res["ok"])
