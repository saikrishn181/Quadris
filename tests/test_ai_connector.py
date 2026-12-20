"""Unit tests for core/ai_connector.py."""

from __future__ import annotations

import io
import json
import os
import unittest
from unittest.mock import patch
import urllib.error

from config.settings import Settings
from core.ai_connector import (
    AIResponse,
    CloudConnector,
    ConnectorError,
    MockConnector,
    OllamaConnector,
    ToolRequest,
    create_connector,
)


class _FakeHTTPResponse:
    """Minimal context-managed response stub for urllib tests."""

    def __init__(self, payload: dict[str, object], headers: dict[str, str] | None = None) -> None:
        self._raw = json.dumps(payload).encode("utf-8")
        self.headers = headers or {}

    def read(self) -> bytes:
        return self._raw

    def __enter__(self) -> _FakeHTTPResponse:
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> bool:
        return False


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

        cloud_conn = create_connector(
            Settings(ai_provider="cloud", cloud_model="gemini-flash-lite-latest")
        )
        self.assertIsInstance(cloud_conn, CloudConnector)

        with self.assertRaises(ConnectorError):
            create_connector(Settings(ai_provider="unknown"))

    def test_cloud_connector_requires_env_api_key(self) -> None:
        """Verify CloudConnector fails clearly when QUADRIS_CLOUD_API_KEY is unset."""
        conn = CloudConnector(model="gemini-flash-lite-latest")
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ConnectorError) as ctx:
                conn.chat(messages=[{"role": "user", "content": "hello"}], tools=[])
        self.assertIn("QUADRIS_CLOUD_API_KEY", str(ctx.exception))

    def test_cloud_connector_text_tool_call_and_http_error(self) -> None:
        """Verify Gemini generateContent payload structure, text reply, tool call, and HTTP errors."""
        captured: list[tuple[str, dict[str, str], dict[str, object]]] = []

        def fake_urlopen_text(req: object, timeout: int = 60) -> _FakeHTTPResponse:
            body = json.loads(req.data.decode("utf-8"))
            headers = {k.lower(): v for k, v in req.header_items()}
            captured.append((req.full_url, headers, body))
            return _FakeHTTPResponse(
                {"candidates": [{"content": {"parts": [{"text": "Ready when you are."}]}}]}
            )

        conn = CloudConnector(
            model="gemini-flash-lite-latest",
            urlopen_fn=fake_urlopen_text,
        )
        with patch.dict(os.environ, {"QUADRIS_CLOUD_API_KEY": "fake-key-for-test"}, clear=True):
            reply = conn.chat(
                messages=[
                    {"role": "system", "content": "You are Quadris."},
                    {"role": "user", "content": "Hi"},
                ],
                tools=[
                    {
                        "name": "open_website",
                        "description": "Open site",
                        "parameters": {"url": {"type": "string", "required": True}},
                    }
                ],
            )

        self.assertEqual(reply.text, "Ready when you are.")
        sent_url, sent_headers, sent_body = captured[0]
        self.assertEqual(
            sent_url,
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-flash-lite-latest:generateContent",
        )
        self.assertEqual(sent_headers.get("x-goog-api-key"), "fake-key-for-test")
        self.assertIn("systemInstruction", sent_body)
        self.assertEqual(
            sent_body["tools"][0]["functionDeclarations"][0]["name"],
            "open_website",
        )

        def fake_urlopen_tool(req: object, timeout: int = 60) -> _FakeHTTPResponse:
            return _FakeHTTPResponse(
                {
                    "candidates": [
                        {
                            "content": {
                                "parts": [
                                    {
                                        "functionCall": {
                                            "name": "open_website",
                                            "args": {"url": "https://github.com"},
                                        }
                                    }
                                ]
                            }
                        }
                    ]
                }
            )

        tool_conn = CloudConnector(
            model="gemini-flash-lite-latest",
            api_key="fake-key-for-test",
            urlopen_fn=fake_urlopen_tool,
        )
        tool_reply = tool_conn.chat(messages=[{"role": "user", "content": "open github"}], tools=[])
        self.assertTrue(tool_reply.is_tool_request)
        self.assertEqual(
            tool_reply.tool_request,
            ToolRequest(name="open_website", arguments={"url": "https://github.com"}),
        )

        def fake_urlopen_401(req: object, timeout: int = 60) -> object:
            raise urllib.error.HTTPError(
                req.full_url,
                401,
                "Unauthorized",
                hdrs=None,
                fp=io.BytesIO(b'{"error":{"message":"API key invalid"}}'),
            )

        err_conn = CloudConnector(
            model="gemini-flash-lite-latest",
            api_key="fake-key-for-test",
            urlopen_fn=fake_urlopen_401,
        )
        with self.assertRaises(ConnectorError) as err_ctx:
            err_conn.chat(messages=[{"role": "user", "content": "hi"}], tools=[])
        self.assertIn("authentication failed", str(err_ctx.exception).lower())
        self.assertNotIn("fake-key-for-test", str(err_ctx.exception))

        def fake_urlopen_503(req: object, timeout: int = 60) -> object:
            raise urllib.error.HTTPError(
                req.full_url,
                503,
                "Service Unavailable",
                hdrs=None,
                fp=io.BytesIO(b"{}"),
            )

        busy_conn = CloudConnector(
            model="gemini-flash-lite-latest",
            api_key="fake-key-for-test",
            urlopen_fn=fake_urlopen_503,
        )
        with self.assertRaises(ConnectorError) as busy_ctx:
            busy_conn.chat(messages=[{"role": "user", "content": "hi"}], tools=[])
        self.assertIn("503", str(busy_ctx.exception))

    def test_cloud_connector_openai_compatible_nvidia_nim(self) -> None:
        """Verify OpenAI-compatible NVIDIA NIM requests, tool_calls, and tool_call_id pairing."""
        captured: list[tuple[str, dict[str, str], dict[str, object]]] = []

        def fake_nvidia_tool(req: object, timeout: int = 60) -> _FakeHTTPResponse:
            body = json.loads(req.data.decode("utf-8"))
            headers = {k.lower(): v for k, v in req.header_items()}
            captured.append((req.full_url, headers, body))
            return _FakeHTTPResponse(
                {
                    "choices": [
                        {
                            "message": {
                                "role": "assistant",
                                "content": None,
                                "tool_calls": [
                                    {
                                        "id": "call_1",
                                        "type": "function",
                                        "function": {
                                            "name": "open_website",
                                            "arguments": '{"url": "https://github.com"}',
                                        },
                                    }
                                ],
                            }
                        }
                    ]
                }
            )

        conn = CloudConnector(
            model="nvidia/nemotron-3.5-super-vl-120b-a12b",
            urlopen_fn=fake_nvidia_tool,
        )
        with patch.dict(os.environ, {"QUADRIS_CLOUD_API_KEY": "nvapi-fake-test"}, clear=True):
            reply = conn.chat(
                messages=[
                    {"role": "system", "content": "You are Quadris."},
                    {"role": "user", "content": "Open github"},
                    {
                        "role": "assistant",
                        "content": "",
                        "tool_request": {"name": "web_search", "arguments": {"query": "github"}},
                    },
                    {"role": "tool", "name": "web_search", "content": "ok"},
                ],
                tools=[
                    {
                        "name": "open_website",
                        "description": "Open website",
                        "parameters": {"url": {"type": "string", "required": True}},
                    }
                ],
            )

        self.assertTrue(reply.is_tool_request)
        self.assertEqual(
            reply.tool_request,
            ToolRequest(name="open_website", arguments={"url": "https://github.com"}),
        )
        sent_url, sent_headers, sent_body = captured[0]
        self.assertEqual(sent_url, "https://integrate.api.nvidia.com/v1/chat/completions")
        self.assertEqual(sent_headers.get("authorization"), "Bearer nvapi-fake-test")
        self.assertEqual(sent_body["chat_template_kwargs"], {"enable_thinking": False})
        self.assertEqual(sent_body["messages"][-1]["role"], "tool")
        self.assertEqual(sent_body["messages"][-1]["tool_call_id"], "call_1")

        bad_json_conn = CloudConnector(
            model="nvidia/nemotron-3.5-super-vl-120b-a12b",
            api_key="nvapi-fake-test",
            urlopen_fn=lambda req, timeout=60: _FakeHTTPResponse(
                {
                    "choices": [
                        {
                            "message": {
                                "role": "assistant",
                                "tool_calls": [
                                    {"function": {"name": "open_website", "arguments": "{bad"}}
                                ],
                            }
                        }
                    ]
                }
            ),
        )
        with self.assertRaises(ConnectorError):
            bad_json_conn.chat(messages=[{"role": "user", "content": "hi"}], tools=[])

    def test_cloud_connector_captures_usage_and_rate_headers(self) -> None:
        """Verify CloudConnector records response units and optional rate-limit headers."""
        conn = CloudConnector(
            model="nvidia/nemotron-3.5-super-vl-120b-a12b",
            api_key="nvapi-fake-test",
            urlopen_fn=lambda req, timeout=60: _FakeHTTPResponse(
                {
                    "choices": [{"message": {"role": "assistant", "content": "Hello!"}}],
                    "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
                },
                headers={"x-ratelimit-limit-requests": "200", "x-ratelimit-remaining-requests": "150"},
            ),
        )
        reply = conn.chat(messages=[{"role": "user", "content": "hi"}], tools=[])
        self.assertEqual(reply.text, "Hello!")
        usage = conn.pop_last_usage()
        self.assertIsNotNone(usage)
        self.assertEqual(usage["units_delta"], 15)
        self.assertEqual(usage["rate_limit"], 200)
        self.assertEqual(usage["rate_remaining"], 150)
        self.assertIsNone(conn.pop_last_usage())
