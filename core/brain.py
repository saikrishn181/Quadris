"""Conversation manager and safety-gated tool execution loop for Quadris."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from config.settings import Settings
from core.ai_connector import AIConnector, AIResponse, ToolRequest
from core.tools import get_approved_tools, get_default_handlers, match_rule_command
from safety.action_log import record_action
from safety.permissions import requires_confirmation, validate_tool_request

MAX_TOOL_STEPS = 5

SafetyChecker = Callable[[str, dict[str, Any], Settings], tuple[bool, str]]
ConfirmationFn = Callable[[str, dict[str, Any]], bool]
ToolExecutor = Callable[[str, dict[str, Any]], dict[str, Any]]
ActionLogger = Callable[[str, dict[str, Any], bool, str, str], Any]


@dataclass(frozen=True)
class ToolExecutionRecord:
    """Result of validating and optionally running a single tool request."""

    tool_name: str
    arguments: dict[str, Any]
    approved: bool
    ok: bool
    output: str


@dataclass(frozen=True)
class BrainReply:
    """Final outcome of processing one user turn."""

    ok: bool
    text: str
    steps_used: int = 0
    tool_results: list[ToolExecutionRecord] = field(default_factory=list)
    error: str | None = None


def _default_confirmation(tool_name: str, arguments: dict[str, Any]) -> bool:
    """Deny actions needing confirmation by default when no confirmation UI is provided."""
    return False


class Brain:
    """Coordinates conversation history, system prompt, model calls, and gated tool steps."""

    def __init__(
        self,
        connector: AIConnector,
        settings: Settings,
        tools: list[dict[str, Any]] | None = None,
        safety_checker: SafetyChecker | None = None,
        confirm_fn: ConfirmationFn | None = None,
        tool_executor: ToolExecutor | None = None,
        action_logger: ActionLogger | None = None,
        max_tool_steps: int = MAX_TOOL_STEPS,
    ) -> None:
        """Initialize the conversation brain with replaceable backend and policy hooks."""
        if max_tool_steps <= 0:
            raise ValueError("max_tool_steps must be a positive integer.")

        self._connector = connector
        self._settings = settings
        self._tools = list(tools) if tools is not None else get_approved_tools()
        self._safety_checker = safety_checker or validate_tool_request
        self._confirm_fn = confirm_fn or _default_confirmation
        self._tool_executor = tool_executor or self._execute_default_handler
        self._action_logger = action_logger or record_action
        self._max_tool_steps = max_tool_steps
        self._history: list[dict[str, Any]] = []

    def _execute_default_handler(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Execute an approved tool using the default computer/ handler."""
        handler = get_default_handlers().get(tool_name)
        if handler is None:
            return {"ok": False, "error": f"No executor configured for tool '{tool_name}'."}
        return handler(arguments, self._settings)

    @property
    def history(self) -> list[dict[str, Any]]:
        """Return a shallow copy of stored non-system conversation messages."""
        return list(self._history)

    def clear_history(self) -> None:
        """Clear all stored conversation history."""
        self._history.clear()

    def _approved_tool_names(self) -> set[str]:
        """Collect registered tool names from the configured tool definitions."""
        names: set[str] = set()
        for tool in self._tools:
            name = tool.get("name")
            if isinstance(name, str) and name.strip():
                names.add(name.strip())
        return names

    def _trim_history(self, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Keep at most settings.history_limit recent conversation messages."""
        limit = self._settings.history_limit
        if len(messages) <= limit:
            return list(messages)
        return list(messages[-limit:])

    def _build_model_messages(self, pending_history: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Prepend the system prompt to the trimmed conversation history."""
        trimmed = self._trim_history(pending_history)
        return [{"role": "system", "content": self._settings.system_prompt}, *trimmed]

    def _run_single_tool(self, request: ToolRequest) -> ToolExecutionRecord:
        """Validate, confirm (when required), execute, and log one tool request."""
        if request.name not in self._approved_tool_names():
            detail = f"Blocked unknown or unapproved tool '{request.name}'."
            self._action_logger(request.name, request.arguments, False, "blocked", detail)
            return ToolExecutionRecord(
                tool_name=request.name,
                arguments=request.arguments,
                approved=False,
                ok=False,
                output=detail,
            )

        is_allowed, reason = self._safety_checker(request.name, request.arguments, self._settings)
        if not is_allowed:
            detail = reason or f"Tool '{request.name}' failed safety validation."
            self._action_logger(request.name, request.arguments, False, "blocked", detail)
            return ToolExecutionRecord(
                tool_name=request.name,
                arguments=request.arguments,
                approved=False,
                ok=False,
                output=detail,
            )

        if requires_confirmation(request.name, request.arguments):
            if not self._confirm_fn(request.name, request.arguments):
                detail = f"Cancelled tool '{request.name}'."
                self._action_logger(request.name, request.arguments, False, "cancelled", detail)
                return ToolExecutionRecord(
                    tool_name=request.name,
                    arguments=request.arguments,
                    approved=False,
                    ok=False,
                    output=detail,
                )

        try:
            raw_result = self._tool_executor(request.name, request.arguments)
        except Exception as exc:
            detail = f"Tool '{request.name}' failed: {exc}"
            self._action_logger(request.name, request.arguments, True, "error", detail)
            return ToolExecutionRecord(
                tool_name=request.name,
                arguments=request.arguments,
                approved=True,
                ok=False,
                output=detail,
            )

        ok = bool(raw_result.get("ok", True)) if isinstance(raw_result, dict) else False
        output = str(raw_result.get("message") or raw_result.get("error") or raw_result)
        status = "ok" if ok else "error"
        self._action_logger(request.name, request.arguments, True, status, output)
        return ToolExecutionRecord(
            tool_name=request.name,
            arguments=request.arguments,
            approved=True,
            ok=ok,
            output=output,
        )

    def _handle_rule_command(self, user_text: str, request: ToolRequest) -> BrainReply:
        """Execute a simple rule-matched command without calling the model, via safety checks."""
        record = self._run_single_tool(request)
        pending_history = list(self._history)
        pending_history.append({"role": "user", "content": user_text})
        pending_history.append({"role": "assistant", "content": record.output})
        self._history = self._trim_history(pending_history)
        return BrainReply(
            ok=record.ok,
            text=record.output,
            steps_used=1,
            tool_results=[record],
            error=None if record.ok else record.output,
        )

    def ask(self, user_text: str) -> BrainReply:
        """Process one user message; keep history untouched if the model request fails."""
        cleaned_text = user_text.strip()
        if not cleaned_text:
            return BrainReply(
                ok=False,
                text="Please enter a command or question.",
                error="Empty user input.",
            )

        rule_request = match_rule_command(cleaned_text, self._settings)
        if rule_request is not None:
            return self._handle_rule_command(cleaned_text, rule_request)

        pending_history = list(self._history)
        pending_history.append({"role": "user", "content": cleaned_text})
        executed_results: list[ToolExecutionRecord] = []
        steps_used = 0

        while True:
            model_messages = self._build_model_messages(pending_history)
            try:
                response = self._connector.chat(model_messages, self._tools)
            except Exception as exc:
                return BrainReply(
                    ok=False,
                    text=f"Model request failed: {exc}",
                    steps_used=steps_used,
                    tool_results=executed_results,
                    error=str(exc),
                )

            if not isinstance(response, AIResponse):
                return BrainReply(
                    ok=False,
                    text="Model returned an invalid response object.",
                    steps_used=steps_used,
                    tool_results=executed_results,
                    error="Invalid response type from AIConnector.",
                )

            if response.text is not None:
                pending_history.append({"role": "assistant", "content": response.text})
                self._history = self._trim_history(pending_history)
                return BrainReply(
                    ok=True,
                    text=response.text,
                    steps_used=steps_used,
                    tool_results=executed_results,
                )

            tool_request = response.tool_request
            assert tool_request is not None

            if steps_used >= self._max_tool_steps:
                stop_message = (
                    f"Stopped after reaching the maximum limit of {self._max_tool_steps} tool steps."
                )
                pending_history.append({"role": "assistant", "content": stop_message})
                self._history = self._trim_history(pending_history)
                return BrainReply(
                    ok=False,
                    text=stop_message,
                    steps_used=steps_used,
                    tool_results=executed_results,
                    error="Tool step limit reached.",
                )

            pending_history.append(
                {
                    "role": "assistant",
                    "content": "",
                    "tool_request": {
                        "name": tool_request.name,
                        "arguments": tool_request.arguments,
                    },
                }
            )
            record = self._run_single_tool(tool_request)
            executed_results.append(record)
            steps_used += 1
            pending_history.append(
                {
                    "role": "tool",
                    "name": tool_request.name,
                    "content": record.output,
                }
            )
