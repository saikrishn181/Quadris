"""Replaceable AI model backends behind a single chat(messages, tools) interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass, field
import json
from typing import Any
import urllib.error
import urllib.request

from config.settings import Settings, get_cloud_api_key
import os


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


DEFAULT_CLOUD_ENDPOINT_BASE = "https://generativelanguage.googleapis.com/v1beta/models"

_JSON_TO_VERTEX_TYPES: dict[str, str] = {
    "string": "STRING",
    "integer": "INTEGER",
    "number": "NUMBER",
    "boolean": "BOOLEAN",
    "object": "OBJECT",
    "array": "ARRAY",
}


def _to_vertex_function_declarations(tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Convert Quadris tool definitions into Vertex AI functionDeclarations."""
    declarations: list[dict[str, Any]] = []
    for tool in tools:
        name = str(tool.get("name", "")).strip()
        if not name:
            continue
        raw_params = tool.get("parameters") or {}
        properties: dict[str, dict[str, str]] = {}
        required: list[str] = []
        for param_name, spec in raw_params.items():
            if not isinstance(spec, dict):
                continue
            raw_type = str(spec.get("type", "string")).strip().lower()
            properties[str(param_name)] = {
                "type": _JSON_TO_VERTEX_TYPES.get(raw_type, "STRING"),
            }
            if spec.get("required"):
                required.append(str(param_name))

        schema: dict[str, Any] = {"type": "OBJECT", "properties": properties}
        if required:
            schema["required"] = required
        declarations.append(
            {
                "name": name,
                "description": str(tool.get("description", "")),
                "parameters": schema,
            }
        )
    return declarations


def _to_vertex_contents(messages: list[dict[str, Any]]) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    """Convert Quadris chat history into Vertex AI systemInstruction and contents."""
    system_lines: list[str] = []
    contents: list[dict[str, Any]] = []

    for msg in messages:
        role = str(msg.get("role", "user")).strip().lower()
        content = str(msg.get("content", ""))

        if role == "system":
            if content.strip():
                system_lines.append(content.strip())
            continue

        if role == "assistant":
            tool_req = msg.get("tool_request")
            if isinstance(tool_req, dict) and tool_req.get("name"):
                part: dict[str, Any] = {
                    "functionCall": {
                        "name": str(tool_req["name"]),
                        "args": dict(tool_req.get("arguments") or {}),
                    }
                }
            else:
                part = {"text": content}
            vertex_role = "model"
        elif role == "tool":
            part = {
                "functionResponse": {
                    "name": str(msg.get("name", "tool")),
                    "response": {"result": content},
                }
            }
            vertex_role = "user"
        else:
            part = {"text": content}
            vertex_role = "user"

        if contents and contents[-1]["role"] == vertex_role:
            contents[-1]["parts"].append(part)
        else:
            contents.append({"role": vertex_role, "parts": [part]})

    system_instruction = {"parts": [{"text": "\n\n".join(system_lines)}]} if system_lines else None
    return system_instruction, contents


class CloudConnector(AIConnector):
    """Optional cloud model backend (Gemini generateContent API) reading API key from env only."""

    def __init__(
        self,
        model: str = "gemini-flash-lite-latest",
        api_key: str | None = None,
        endpoint_base: str | None = None,
        timeout_seconds: int = 60,
        urlopen_fn: Callable[..., Any] | None = None,
    ) -> None:
        """Configure CloudConnector without hardcoding or persisting secrets."""
        self.model = model.strip()
        self._explicit_api_key = api_key.strip() if isinstance(api_key, str) else ""
        resolved_base = (
            endpoint_base
            or os.environ.get("QUADRIS_CLOUD_ENDPOINT")
            or DEFAULT_CLOUD_ENDPOINT_BASE
        )
        self.endpoint_base = resolved_base.strip().rstrip("/")
        self.timeout_seconds = timeout_seconds
        self._urlopen = urlopen_fn or urllib.request.urlopen

    def _resolve_api_key(self) -> str:
        """Resolve API key from explicit test parameter or environment variable."""
        key = self._explicit_api_key or get_cloud_api_key()
        if not key:
            raise ConnectorError(
                "QUADRIS_CLOUD_API_KEY is not set. Set your API key in the QUADRIS_CLOUD_API_KEY "
                "environment variable (or local .env file) to use cloud mode."
            )
        return key

    def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> AIResponse:
        """Call Vertex AI Express Mode generateContent and return text or a tool request."""
        if not self.model:
            raise ConnectorError("Cloud model name cannot be empty.")

        api_key = self._resolve_api_key()
        system_instruction, contents = _to_vertex_contents(messages)
        if not contents:
            contents = [{"role": "user", "parts": [{"text": "Hello"}]}]

        body: dict[str, Any] = {
            "contents": contents,
            "generationConfig": {"temperature": 0.2},
        }
        if system_instruction is not None:
            body["systemInstruction"] = system_instruction

        declarations = _to_vertex_function_declarations(tools)
        if declarations:
            body["tools"] = [{"functionDeclarations": declarations}]
            body["toolConfig"] = {"functionCallingConfig": {"mode": "AUTO"}}

        url = f"{self.endpoint_base}/{self.model}:generateContent"
        request = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": api_key,
            },
            method="POST",
        )

        try:
            with self._urlopen(request, timeout=self.timeout_seconds) as resp:
                raw_bytes = resp.read()
        except urllib.error.HTTPError as exc:
            detail = ""
            try:
                err_payload = json.loads(exc.read().decode("utf-8", errors="replace"))
                detail = str((err_payload.get("error") or {}).get("message") or "").strip()
            except Exception:
                detail = ""
            if exc.code in {401, 403}:
                raise ConnectorError(
                    "Cloud API authentication failed. Check your QUADRIS_CLOUD_API_KEY."
                ) from exc
            if exc.code == 404:
                raise ConnectorError(
                    f"Cloud model '{self.model}' was not found on the configured Gemini API."
                ) from exc
            if exc.code == 429:
                raise ConnectorError("Cloud API rate limit or quota exceeded. Try again shortly.") from exc
            if exc.code in {502, 503, 504}:
                raise ConnectorError(
                    f"Cloud API is temporarily unavailable (HTTP {exc.code}). Please try again."
                ) from exc
            suffix = f": {detail}" if detail else ""
            raise ConnectorError(f"Cloud API returned HTTP {exc.code}{suffix}.") from exc
        except TimeoutError as exc:
            raise ConnectorError(f"Cloud API timed out after {self.timeout_seconds}s.") from exc
        except Exception as exc:
            raise ConnectorError(f"Could not reach Cloud API: {exc}") from exc

        try:
            parsed = json.loads(raw_bytes.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ConnectorError(f"Cloud API returned invalid JSON: {exc}") from exc

        candidates = parsed.get("candidates") or []
        if not candidates:
            raise ConnectorError("Cloud API returned no response candidates.")

        parts = ((candidates[0].get("content") or {}).get("parts")) or []
        text_chunks: list[str] = []
        for part in parts:
            if not isinstance(part, dict):
                continue
            fn_call = part.get("functionCall")
            if isinstance(fn_call, dict) and fn_call.get("name"):
                raw_args = fn_call.get("args")
                args = dict(raw_args) if isinstance(raw_args, dict) else {}
                return AIResponse(
                    tool_request=ToolRequest(name=str(fn_call["name"]), arguments=args)
                )
            text_val = part.get("text")
            if isinstance(text_val, str) and text_val.strip():
                text_chunks.append(text_val.strip())

        if text_chunks:
            return AIResponse(text="\n".join(text_chunks))

        raise ConnectorError("Cloud API returned an empty response payload.")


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
    if provider == "cloud":
        return CloudConnector(
            model=settings.cloud_model,
            timeout_seconds=settings.timeout_seconds,
        )
    raise ConnectorError(f"Unsupported AI_PROVIDER: {settings.ai_provider!r}")
