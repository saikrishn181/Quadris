"""Unit test outlines for core/tools.py."""

from __future__ import annotations

import unittest


class TestTools(unittest.TestCase):
    """Tests for approved v1 tool registry and dispatch."""

    def test_get_approved_tools(self) -> None:
        """Verify only approved v1 tools are registered."""
        pass

    def test_no_terminal_tool_registered(self) -> None:
        """Verify no shell or terminal tool exists in registry."""
        pass
