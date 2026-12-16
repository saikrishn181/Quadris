"""Unit tests for computer/web.py."""

from __future__ import annotations

import unittest

from computer.web import build_search_url, web_search


class TestWeb(unittest.TestCase):
    """Tests for URL encoding and default browser web search."""

    def test_build_search_url(self) -> None:
        """Verify search query URL formatting and empty query rejection."""
        url = build_search_url("python 3.12 pyside6")
        self.assertEqual(url, "https://www.google.com/search?q=python+3.12+pyside6")

        with self.assertRaises(ValueError):
            build_search_url("   ")

    def test_web_search_calls_opener_and_handles_failure(self) -> None:
        """Verify web_search passes the built URL to the browser opener."""
        opened_urls: list[str] = []

        ok_res = web_search("ollama tools", opener=lambda u: opened_urls.append(u) or True)
        self.assertTrue(ok_res["ok"])
        self.assertEqual(opened_urls, ["https://www.google.com/search?q=ollama+tools"])

        fail_res = web_search("ollama tools", opener=lambda u: False)
        self.assertFalse(fail_res["ok"])
        self.assertIn("Browser could not be opened", fail_res["error"])
