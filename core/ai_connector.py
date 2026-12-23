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
from core.quadris_knowledge import answer_quadris_question_offline, resolve_retry_command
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
        resolved_retry = resolve_retry_command(user_text, messages[:-1])
        effective_text = resolved_retry or user_text
        parsed_tool = self._parse_slash_tool_command(effective_text)
        if parsed_tool is not None:
            return AIResponse(tool_request=parsed_tool)

        if not effective_text:
            return AIResponse(text="Could you clarify what you would like me to do?")

        quadris_answer = answer_quadris_question_offline(effective_text)
        if quadris_answer is not None:
            return AIResponse(text=quadris_answer)

        return AIResponse(text=f"Mock response: {effective_text}")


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
DEFAULT_OPENAI_ENDPOINT_BASE = "https://integrate.api.nvidia.com/v1"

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
            img_b64 = str(msg.get("image_base64") or "").strip()
            img_mime = str(msg.get("image_mime") or "image/jpeg").strip() or "image/jpeg"
            if img_b64:
                user_parts: list[dict[str, Any]] = [
                    {"text": content},
                    {"inlineData": {"mimeType": img_mime, "data": img_b64}},
                ]
                if contents and contents[-1]["role"] == "user":
                    contents[-1]["parts"].extend(user_parts)
                else:
                    contents.append({"role": "user", "parts": user_parts})
                continue
            part = {"text": content}
            vertex_role = "user"

        if contents and contents[-1]["role"] == vertex_role:
            contents[-1]["parts"].append(part)
        else:
            contents.append({"role": vertex_role, "parts": [part]})

    system_instruction = {"parts": [{"text": "\n\n".join(system_lines)}]} if system_lines else None
    return system_instruction, contents


def _to_openai_tools(tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Convert Quadris tool definitions into OpenAI function tool schemas."""
    formatted: list[dict[str, Any]] = []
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
            properties[str(param_name)] = {"type": raw_type or "string"}
            if spec.get("required"):
                required.append(str(param_name))

        schema: dict[str, Any] = {"type": "object", "properties": properties}
        if required:
            schema["required"] = required
        formatted.append(
            {
                "type": "function",
                "function": {
                    "name": name,
                    "description": str(tool.get("description", "")),
                    "parameters": schema,
                },
            }
        )
    return formatted


def _to_openai_messages(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Convert Quadris chat history into OpenAI chat/completions message objects."""
    converted: list[dict[str, Any]] = []
    call_counter = 0
    last_call_id = "call_1"

    for msg in messages:
        role = str(msg.get("role", "user")).strip().lower()
        content = str(msg.get("content", ""))

        if role == "assistant":
            tool_req = msg.get("tool_request")
            if isinstance(tool_req, dict) and tool_req.get("name"):
                call_counter += 1
                last_call_id = f"call_{call_counter}"
                converted.append(
                    {
                        "role": "assistant",
                        "content": None,
                        "tool_calls": [
                            {
                                "id": last_call_id,
                                "type": "function",
                                "function": {
                                    "name": str(tool_req["name"]),
                                    "arguments": json.dumps(dict(tool_req.get("arguments") or {})),
                                },
                            }
                        ],
                    }
                )
            else:
                converted.append({"role": "assistant", "content": content})
        elif role == "tool":
            converted.append(
                {
                    "role": "tool",
                    "tool_call_id": last_call_id,
                    "name": str(msg.get("name", "tool")),
                    "content": content,
                }
            )
        elif role == "user":
            img_b64 = str(msg.get("image_base64") or "").strip()
            img_mime = str(msg.get("image_mime") or "image/jpeg").strip() or "image/jpeg"
            if img_b64:
                converted.append(
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": content},
                            {"type": "image_url", "image_url": {"url": f"data:{img_mime};base64,{img_b64}"}},
                        ],
                    }
                )
            else:
                converted.append({"role": "user", "content": content})
        elif role == "system":
            converted.append({"role": "system", "content": content})
        else:
            converted.append({"role": "user", "content": content})

    return converted


class CloudConnector(AIConnector):
    """Optional cloud model backend (Gemini or OpenAI-compatible NIM) reading API key from env only."""

    def __init__(
        self,
        model: str = "",
        api_key: str | None = None,
        endpoint_base: str | None = None,
        timeout_seconds: int = 60,
        urlopen_fn: Callable[..., Any] | None = None,
    ) -> None:
        """Configure CloudConnector without hardcoding or persisting secrets."""
        self.model = model.strip()
        self._explicit_api_key = api_key.strip() if isinstance(api_key, str) else ""
        self._explicit_endpoint = endpoint_base.strip().rstrip("/") if isinstance(endpoint_base, str) and endpoint_base.strip() else ""
        self.timeout_seconds = timeout_seconds
        self._urlopen = urlopen_fn or urllib.request.urlopen
        self.last_usage: dict[str, int | None] | None = None

    def pop_last_usage(self) -> dict[str, int | None] | None:
        """Return and clear metadata captured from the latest Cloud API call."""
        usage = self.last_usage
        self.last_usage = None
        return usage

    def _resolve_api_key(self) -> str:
        """Resolve API key from explicit test parameter or environment variable."""
        key = self._explicit_api_key or get_cloud_api_key()
        if not key:
            raise ConnectorError(
                "QUADRIS_CLOUD_API_KEY is not set. Set your API key in the QUADRIS_CLOUD_API_KEY "
                "environment variable (or local .env file) to use cloud mode."
            )
        return key

    def _resolve_endpoint_and_protocol(self, api_key: str) -> tuple[str, bool]:
        """Return (base_url, is_openai_compatible) based on endpoint override, key prefix, or model."""
        configured_base = (
            self._explicit_endpoint
            or os.environ.get("QUADRIS_CLOUD_ENDPOINT", "").strip().rstrip("/")
        )
        if configured_base:
            is_google = (
                "generativelanguage.googleapis.com" in configured_base
                or "aiplatform.googleapis.com" in configured_base
            )
            return configured_base, not is_google

        if api_key.startswith(("nvapi-", "sk-")) or "/" in self.model:
            return DEFAULT_OPENAI_ENDPOINT_BASE, True

        return DEFAULT_CLOUD_ENDPOINT_BASE, False

    @staticmethod
    def _parse_rate_headers(resp: Any) -> tuple[int | None, int | None]:
        """Extract optional standard rate-limit headers from an HTTP response."""
        raw_headers = getattr(resp, "headers", None)
        if not raw_headers or not hasattr(raw_headers, "items"):
            return None, None
        lowered = {str(k).lower(): str(v).strip() for k, v in raw_headers.items()}
        limit_val: int | None = None
        remain_val: int | None = None
        for key in ("x-ratelimit-limit-requests", "x-ratelimit-limit", "ratelimit-limit"):
            if key in lowered and lowered[key].isdigit():
                limit_val = int(lowered[key])
                break
        for key in ("x-ratelimit-remaining-requests", "x-ratelimit-remaining", "ratelimit-remaining"):
            if key in lowered and lowered[key].isdigit():
                remain_val = int(lowered[key])
                break
        return limit_val, remain_val

    def _post_json(
        self,
        url: str,
        headers: dict[str, str],
        body: dict[str, Any],
    ) -> dict[str, Any]:
        """Execute an HTTPS JSON POST request with consistent error mapping."""
        request = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with self._urlopen(request, timeout=self.timeout_seconds) as resp:
                raw_bytes = resp.read()
                rate_limit, rate_remaining = self._parse_rate_headers(resp)
        except urllib.error.HTTPError as exc:
            detail = ""
            try:
                err_payload = json.loads(exc.read().decode("utf-8", errors="replace"))
                err_obj = err_payload.get("error")
                if isinstance(err_obj, dict):
                    detail = str(err_obj.get("message") or "").strip()
                elif err_payload.get("detail"):
                    detail = str(err_payload["detail"]).strip()
            except Exception:
                detail = ""
            if exc.code in {401, 403}:
                raise ConnectorError(
                    "Cloud API authentication failed. Check your QUADRIS_CLOUD_API_KEY."
                ) from exc
            if exc.code == 404:
                raise ConnectorError(
                    f"Cloud model '{self.model}' was not found on the configured endpoint."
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
        if not isinstance(parsed, dict):
            raise ConnectorError("Cloud API response must be a JSON object.")
        self._capture_response_usage(parsed, rate_limit, rate_remaining)
        return parsed

    @staticmethod
    def _extract_total_units(parsed: dict[str, Any]) -> int:
        """Read reported total response usage units from OpenAI or Gemini payloads."""
        oai_usage = parsed.get("usage")
        if isinstance(oai_usage, dict):
            total = oai_usage.get("total_tokens")
            if isinstance(total, int) and total >= 0:
                return total
        gem_usage = parsed.get("usageMetadata")
        if isinstance(gem_usage, dict):
            total = gem_usage.get("totalTokenCount")
            if isinstance(total, int) and total >= 0:
                return total
        return 0

    def _capture_response_usage(
        self,
        parsed: dict[str, Any],
        rate_limit: int | None,
        rate_remaining: int | None,
    ) -> None:
        """Store usage metrics from the latest Cloud response for settings reporting."""
        self.last_usage = {
            "requests_delta": 1,
            "units_delta": self._extract_total_units(parsed),
            "rate_limit": rate_limit,
            "rate_remaining": rate_remaining,
        }

    def _chat_openai_compatible(
        self,
        base_url: str,
        api_key: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> AIResponse:
        """Call an OpenAI-compatible /chat/completions endpoint (such as NVIDIA NIM)."""
        url = base_url if base_url.endswith("/chat/completions") else f"{base_url}/chat/completions"
        oai_messages = _to_openai_messages(messages) or [{"role": "user", "content": "Hello"}]
        body: dict[str, Any] = {
            "model": self.model,
            "messages": oai_messages,
            "temperature": 0.45,
            "max_tokens": 768,
        }
        if self.model.startswith("nvidia/"):
            body["chat_template_kwargs"] = {"enable_thinking": False}
        oai_tools = _to_openai_tools(tools)
        if oai_tools:
            body["tools"] = oai_tools

        parsed = self._post_json(
            url=url,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
            body=body,
        )

        choices = parsed.get("choices") or []
        if not choices or not isinstance(choices[0], dict):
            raise ConnectorError("Cloud API returned no completion choices.")

        message = choices[0].get("message") or {}
        tool_calls = message.get("tool_calls") or []
        if isinstance(tool_calls, list) and tool_calls:
            fn_obj = (tool_calls[0] or {}).get("function") or {}
            tool_name = str(fn_obj.get("name", "")).strip()
            raw_args = fn_obj.get("arguments", "{}")
            if isinstance(raw_args, dict):
                args = dict(raw_args)
            elif isinstance(raw_args, str):
                cleaned_args = raw_args.strip() or "{}"
                try:
                    decoded = json.loads(cleaned_args)
                except json.JSONDecodeError as exc:
                    raise ConnectorError(f"Cloud API returned invalid tool JSON arguments: {exc}") from exc
                if not isinstance(decoded, dict):
                    raise ConnectorError("Cloud API tool arguments must decode to a JSON object.")
                args = decoded
            else:
                args = {}
            return AIResponse(tool_request=ToolRequest(name=tool_name, arguments=args))

        content = message.get("content")
        if isinstance(content, str) and content.strip():
            return AIResponse(text=content.strip())

        raise ConnectorError("Cloud API returned an empty response payload.")

    def _chat_gemini(
        self,
        base_url: str,
        api_key: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> AIResponse:
        """Call Google Gemini generateContent endpoint."""
        system_instruction, contents = _to_vertex_contents(messages)
        if not contents:
            contents = [{"role": "user", "parts": [{"text": "Hello"}]}]

        body: dict[str, Any] = {
            "contents": contents,
            "generationConfig": {"temperature": 0.45, "maxOutputTokens": 768},
        }
        if system_instruction is not None:
            body["systemInstruction"] = system_instruction

        declarations = _to_vertex_function_declarations(tools)
        if declarations:
            body["tools"] = [{"functionDeclarations": declarations}]
            body["toolConfig"] = {"functionCallingConfig": {"mode": "AUTO"}}

        parsed = self._post_json(
            url=f"{base_url}/{self.model}:generateContent",
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": api_key,
            },
            body=body,
        )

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

    def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> AIResponse:
        """Call the configured Cloud API (Gemini or OpenAI-compatible) and return text or a tool request."""
        if not self.model:
            raise ConnectorError("Cloud model name cannot be empty.")

        api_key = self._resolve_api_key()
        base_url, is_openai = self._resolve_endpoint_and_protocol(api_key)
        if is_openai:
            return self._chat_openai_compatible(base_url, api_key, messages, tools)
        return self._chat_gemini(base_url, api_key, messages, tools)


def create_connector(
    settings: Settings,
    *,
    api_key_override: str | None = None,
    model_override: str | None = None,
) -> AIConnector:
    """Create the configured AIConnector from Settings with optional key/model overrides."""
    provider = settings.ai_provider.strip().lower()
    if provider == "mock":
        return MockConnector()
    if provider == "ollama":
        return OllamaConnector(
            model=model_override if model_override is not None else settings.ollama_model,
            host=settings.ollama_host,
            timeout_seconds=settings.timeout_seconds,
        )
    if provider == "cloud":
        return CloudConnector(
            model=model_override if model_override is not None else settings.cloud_model,
            api_key=api_key_override,
            timeout_seconds=settings.timeout_seconds,
        )
    raise ConnectorError(f"Unsupported AI_PROVIDER: {settings.ai_provider!r}")
