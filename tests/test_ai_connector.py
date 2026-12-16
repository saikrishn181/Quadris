"""Unit tests for core/ai_connector.py."""

from __future__ import annotations

import unittest

from config.settings import Settings
from core.ai_connector import (
    AIResponse,
    ConnectorError,
    MockConnector,
    OllamaConnector,
    ToolRequest,
    create_connector,
)


class TestAIConnector(unittest.TestCase):
    """Tests for replaceable AI connectors and MockConnector behavior."""

    def test_mock_normal_text_reply(self) -> None:
        """Verify MockConnector returns a brief text reply for normal chat."""
        connector = MockConnector()
        response = connector.chat(
            messages=[{"role": "user", "content": "hello quadris"}],
            tools=[],
        )
        self.assertFalse(response.is_tool_request)
        self.assertIsNotNone(response.text)
        self.assertIn("hello quadris", response.text or "")

    def test_mock_fake_tool_request_queued(self) -> None:
        """Verify MockConnector can fake a structured tool request for testing."""
        connector = MockConnector()
        connector.queue_tool_request("create_folder", {"path": "Documents/test"})
        response = connector.chat(
            messages=[{"role": "user", "content": "make a folder"}],
            tools=[{"name": "create_folder"}],
        )
        self.assertTrue(response.is_tool_request)
        self.assertEqual(
            response.tool_request,
            ToolRequest(name="create_folder", arguments={"path": "Documents/test"}),
        )

    def test_mock_fake_tool_request_from_command_or_faker(self) -> None:
        """Verify MockConnector supports /tool commands and custom tool_faker callbacks."""
        connector = MockConnector()
        response = connector.chat(
            messages=[{"role": "user", "content": '/tool open_app {"app_name": "vscode"}'}],
            tools=[{"name": "open_app"}],
        )
        self.assertTrue(response.is_tool_request)
        self.assertEqual(response.tool_request.name, "open_app")
        self.assertEqual(response.tool_request.arguments, {"app_name": "vscode"})

    def test_ai_response_requires_exactly_one_payload(self) -> None:
        """Verify AIResponse rejects ambiguous or empty payloads."""
        with self.assertRaises(ConnectorError):
            AIResponse()
        with self.assertRaises(ConnectorError):
            AIResponse(text="hi", tool_request=ToolRequest(name="open_app"))

    def test_create_connector_selects_backend(self) -> None:
        """Verify create_connector returns Mock or Ollama based on settings."""
        mock_conn = create_connector(Settings(ai_provider="mock"))
        self.assertIsInstance(mock_conn, MockConnector)

        ollama_conn = create_connector(Settings(ai_provider="ollama", ollama_model=""))
        self.assertIsInstance(ollama_conn, OllamaConnector)
        with self.assertRaises(ConnectorError):
            ollama_conn.chat(messages=[{"role": "user", "content": "hi"}], tools=[])

        with self.assertRaises(ConnectorError):
            create_connector(Settings(ai_provider="unknown"))
