"""Unit tests for safe SVG diagram generation and sanitization."""

from __future__ import annotations

import unittest
from unittest.mock import patch

from api.call import handle_vercel_rpc
from core.ai_connector import AIResponse
from core.diagrams import (
    build_fallback_diagram_svg,
    extract_svg_and_caption,
    is_diagram_request,
    sanitize_svg,
)


class TestDiagrams(unittest.TestCase):
    """Verify SVG detection, strict sanitization, fallback rendering, and Vercel integration."""

    def test_is_diagram_request_detection(self) -> None:
        """Detect vector diagram requests without hijacking live Android canvas commands."""
        self.assertTrue(is_diagram_request("draw a diagram of a login flow"))
        self.assertTrue(is_diagram_request("Create a flowchart for CI/CD pipeline"))
        self.assertTrue(is_diagram_request("make an architecture diagram showing API and DB"))
        self.assertFalse(is_diagram_request("open whiteboard and draw a circle"))
        self.assertFalse(is_diagram_request("draw a box on my screen"))
        self.assertFalse(is_diagram_request("open YouTube"))

    def test_sanitize_svg_strips_unsafe_elements_and_blocks_external_urls(self) -> None:
        """Ensure scripts, event handlers, DOCTYPE, and external URLs are rejected or stripped."""
        self.assertIsNone(sanitize_svg("<!DOCTYPE svg><svg></svg>"))
        self.assertIsNone(sanitize_svg("<svg><script>alert(1)</script></svg>"))
        safe = sanitize_svg(
            '<svg width="400" height="200">'
            '<rect x="10" y="10" width="80" height="40" fill="#1e293b" onclick="alert(1)" />'
            '<line x1="90" y1="30" x2="150" y2="30" stroke="#38bdf8" marker-end="url(#arr)" />'
            '<foreignObject><div>bad</div></foreignObject>'
            '<text x="20" y="35" fill="url(https://evil.example/x)">Hello</text>'
            "</svg>"
        )
        self.assertIsNotNone(safe)
        assert safe is not None
        self.assertIn('xmlns="http://www.w3.org/2000/svg"', safe)
        self.assertIn('viewBox="0 0 400 200"', safe)
        self.assertIn('marker-end="url(#arr)"', safe)
        self.assertNotIn("onclick", safe)
        self.assertNotIn("foreignObject", safe)
        self.assertNotIn("https://evil.example", safe)

    def test_extract_svg_and_caption_from_fenced_block(self) -> None:
        """Parse fenced SVG output cleanly and preserve a concise caption."""
        raw = (
            "Here is your diagram:\n```svg\n"
            '<svg viewBox="0 0 200 100"><circle cx="50" cy="50" r="20" fill="#38bdf8" /></svg>\n'
            "```\nSimple circle diagram."
        )
        svg, caption = extract_svg_and_caption(raw)
        self.assertIsNotNone(svg)
        assert svg is not None
        self.assertIn("<circle", svg)
        self.assertIn("Simple circle diagram.", caption)

    def test_fallback_diagram_and_vercel_rpc(self) -> None:
        """Fallback SVG is valid and /api/call returns diagrams payload for diagram requests."""
        fallback = build_fallback_diagram_svg("draw a flowchart of user, api, database")
        self.assertIn("<svg", fallback)
        self.assertIn("STEP 1", fallback)

        _, offline_res = handle_vercel_rpc(
            "send_message",
            ["draw a flowchart of login, verify, home", [], {"ai_provider": "mock"}],
        )
        self.assertTrue(offline_res["result"]["ok"])
        self.assertEqual(len(offline_res["result"]["diagrams"]), 1)
        self.assertIn("<svg", offline_res["result"]["diagrams"][0]["svg"])

        class _FakeDiagramConn:
            def chat(self, messages: list[dict[str, object]], tools: list[dict[str, object]]) -> AIResponse:
                return AIResponse(
                    text=(
                        '```svg\n<svg viewBox="0 0 300 150">'
                        '<rect x="10" y="10" width="120" height="50" fill="#1e293b" />'
                        "</svg>\n```\nGenerated cleanly."
                    )
                )

        with patch("api.call.create_connector", return_value=_FakeDiagramConn()):
            _, cloud_res = handle_vercel_rpc(
                "send_message",
                ["draw a diagram of Quadris brain", [], {"ai_provider": "cloud"}],
            )
        self.assertTrue(cloud_res["result"]["ok"])
        self.assertEqual(len(cloud_res["result"]["diagrams"]), 1)
        self.assertIn("rect", cloud_res["result"]["diagrams"][0]["svg"])
        self.assertIn("Generated cleanly.", cloud_res["result"]["reply"])


if __name__ == "__main__":
    unittest.main()
