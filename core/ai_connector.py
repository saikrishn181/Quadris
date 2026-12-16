"""Replaceable AI model backends behind a single chat(messages, tools) interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass, field
import json
from typing import Any

from config.settings import Settings


class ConnectorError(RuntimeError):
    """Raised when a model connector fails or returns an invalid response."""


@dataclass(frozen=True)
class ToolRequest:
    """Structured tool invocation proposed by a model."""

    name: str
    arguments: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """Ensure tool request fields have valid types."""
        if not isinstance(self.name, str) or not self.name.strip():
            raise ConnectorError("ToolRequest.name must be a non-empty string.")
        if not isinstance(self.arguments, dict):
            raise ConnectorError("ToolRequest.arguments must be a dictionary.")


@dataclass(frozen=True)
class AIResponse:
    """Unified response returned by any connector: either text or a tool request."""

    text: str | None = None
    tool_request: ToolRequest | None = None

    def __post_init__(self) -> None:
        """Require exactly one of text or tool_request."""
        has_text = self.text is not None
        has_tool = self.tool_request is not None
        if has_text == has_tool:
            raise ConnectorError(
                "AIResponse must contain either 'text' or 'tool_request', not both or neither."
            )

    @property
    def is_tool_request(self) -> bool:
        """Return True when the model proposed a tool call."""
        return self.tool_request is not None


class AIConnector(ABC):
    """Common interface for all AI model backends (Mock, Ollama, future Cloud)."""

    @abstractmethod
    def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> AIResponse:
        """Send conversation messages and approved tools; return text or a tool request."""


ToolFaker = Callable[[list[dict[str, Any]], list[dict[str, Any]]], ToolRequest | None]


class MockConnector(AIConnector):
    """Mock model connector supporting normal text replies and faked tool requests."""

    def __init__(
        self,
        scripted_responses: list[AIResponse | Exception] | None = None,
        tool_faker: ToolFaker | None = None,
    ) -> None:
        """Initialize optional scripted outputs or a custom tool faker callback."""
        self._queue: list[AIResponse | Exception] = list(scripted_responses or [])
        self._tool_faker = tool_faker
        self.call_history: list[tuple[list[dict[str, Any]], list[dict[str, Any]]]] = []

    def queue_text(self, text: str) -> None:
        """Queue a text reply for the next chat call."""
        self._queue.append(AIResponse(text=text))

    def queue_tool_request(self, name: str, arguments: dict[str, Any] | None = None) -> None:
        """Queue a faked tool request for the next chat call."""
        self._queue.append(
            AIResponse(tool_request=ToolRequest(name=name, arguments=arguments or {}))
        )

    def queue_error(self, error: Exception) -> None:
        """Queue an exception to simulate a model failure."""
        self._queue.append(error)

    def _parse_slash_tool_command(self, text: str) -> ToolRequest | None:
        """Parse '/tool <name> <json_args>' for easy manual mock tool testing."""
        stripped = text.strip()
        if not stripped.startswith("/tool "):
            return None

        parts = stripped[6:].strip().split(maxsplit=1)
        if not parts:
            raise ConnectorError("Mock '/tool' command requires a tool name.")

        tool_name = parts[0]
        arguments: dict[str, Any] = {}
        if len(parts) == 2:
            try:
                parsed = json.loads(parts[1])
            except json.JSONDecodeError as exc:
                raise ConnectorError(f"Invalid JSON arguments for mock '/tool': {exc}") from exc
            if not isinstance(parsed, dict):
                raise ConnectorError("Mock '/tool' arguments must be a JSON object.")
            arguments = parsed

        return ToolRequest(name=tool_name, arguments=arguments)

    def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> AIResponse:
        """Return a queued response, faked tool request, tool summary, or brief text reply."""
        self.call_history.append((list(messages), list(tools)))

        if self._queue:
            next_item = self._queue.pop(0)
            if isinstance(next_item, Exception):
                raise next_item
            return next_item

        if not messages:
            return AIResponse(text="How can I help you?")

        last_message = messages[-1]
        if last_message.get("role") == "tool":
            tool_name = last_message.get("name", "tool")
            tool_output = str(last_message.get("content", "")).strip()
            return AIResponse(text=f"Tool '{tool_name}' reported: {tool_output}")

        if self._tool_faker is not None:
            faked = self._tool_faker(messages, tools)
            if faked is not None:
                return AIResponse(tool_request=faked)

        user_text = str(last_message.get("content", "")).strip()
        parsed_tool = self._parse_slash_tool_command(user_text)
        if parsed_tool is not None:
            return AIResponse(tool_request=parsed_tool)

        if not user_text:
            return AIResponse(text="Could you clarify what you would like me to do?")

        return AIResponse(text=f"Mock response: {user_text}")


class OllamaConnector(AIConnector):
    """Local Ollama backend (enabled after laptop specs and OLLAMA_MODEL are set)."""

    def __init__(
        self,
        model: str,
        host: str = "http://localhost:11434",
        timeout_seconds: int = 60,
    ) -> None:
        """Store Ollama connection settings."""
        self.model = model.strip()
        self.host = host.strip()
        self.timeout_seconds = timeout_seconds

    def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> AIResponse:
        """Fail clearly until OLLAMA_MODEL and local Ollama integration are configured."""
        if not self.model:
            raise ConnectorError(
                "OLLAMA_MODEL is empty. Confirm laptop specs and set OLLAMA_MODEL first."
            )
        raise ConnectorError(
            "OllamaConnector HTTP execution is not enabled yet; use AI_PROVIDER=mock for now."
        )


def create_connector(settings: Settings) -> AIConnector:
    """Create the configured AIConnector from Settings."""
    provider = settings.ai_provider.strip().lower()
    if provider == "mock":
        return MockConnector()
    if provider == "ollama":
        return OllamaConnector(
            model=settings.ollama_model,
            host=settings.ollama_host,
            timeout_seconds=settings.timeout_seconds,
        )
    raise ConnectorError(f"Unsupported AI_PROVIDER: {settings.ai_provider!r}")
