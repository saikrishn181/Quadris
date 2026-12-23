"""Conversation manager and safety-gated tool execution loop for Quadris."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from config.settings import Settings
from core.ai_connector import AIConnector, AIResponse, ToolRequest
from core.memory import (
    extract_memory_facts,
    format_memory_context,
    resolve_recipient_from_memory,
)
from core.quadris_knowledge import (
    QUADRIS_IDENTITY_BOOK_BRIEF,
    QUADRIS_PIN_TO_PIN_SPEC,
    is_retry_command,
    needs_quadris_spec,
    resolve_retry_command,
)
from core.tools import get_approved_tools, get_default_handlers, match_rule_command
from database.database import (
    create_chat_session,
    delete_chat_session,
    delete_conversation_history,
    delete_memory_fact,
    fetch_all_conversation,
    fetch_all_memory_facts,
    fetch_cloud_usage,
    fetch_past_chat_summaries,
    fetch_recent_conversation,
    initialize_database,
    list_chat_sessions,
    record_cloud_usage,
    rename_chat_session,
    reset_cloud_usage as db_reset_cloud_usage,
    save_conversation_message,
    truncate_conversation_from_user_index,
    upsert_memory_facts,
)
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
        db_path: Path | None = None,
        session_id: str | None = None,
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
        self._db_path = db_path
        self._session_id = session_id
        self._history: list[dict[str, Any]] = []
        self._memory_facts: dict[str, dict[str, str]] = {}
        self._memory_cloud_usage: dict[str, int | None] = {
            "requests_used": 0,
            "total_units": 0,
            "rate_limit": None,
            "rate_remaining": None,
        }

        if self._db_path is not None:
            initialize_database(self._db_path)
            if self._session_id is not None:
                existing_sessions = list_chat_sessions(self._db_path)
                if not any(s["id"] == self._session_id for s in existing_sessions):
                    create_chat_session(self._db_path, title="New Chat", session_id=self._session_id)
            self._history = self._load_recent_model_messages()

    @property
    def active_session_id(self) -> str | None:
        """Return the active chat session identifier if using session mode."""
        return self._session_id

    def set_active_session(self, session_id: str) -> None:
        """Switch the active chat session and reload only that session's recent history."""
        self._session_id = session_id
        if self._db_path is not None:
            self._history = self._load_recent_model_messages()
        else:
            self._history = []

    def get_memory_facts(self) -> list[dict[str, Any]]:
        """Return saved long-term memory facts from SQLite or in-memory store."""
        if self._db_path is not None:
            return fetch_all_memory_facts(self._db_path)
        return list(self._memory_facts.values())

    def delete_memory_fact(self, fact_key: str) -> bool:
        """Remove a saved memory fact."""
        self._memory_facts.pop(fact_key, None)
        if self._db_path is not None:
            return delete_memory_fact(self._db_path, fact_key)
        return True

    def _learn_from_text(self, text: str) -> list[dict[str, str]]:
        """Extract safe facts and save them into long-term memory when saving is enabled."""
        facts = extract_memory_facts(text)
        if not facts:
            return []
        for item in facts:
            self._memory_facts[item["key"]] = item
        if self._db_path is not None and self._settings.save_history_enabled:
            upsert_memory_facts(self._db_path, facts)
        return facts

    def _load_recent_model_messages(self) -> list[dict[str, Any]]:
        """Load only the latest settings.history_limit messages from SQLite."""
        if self._db_path is None:
            return []
        rows = fetch_recent_conversation(
            self._db_path,
            limit=self._settings.history_limit,
            session_id=self._session_id,
        )
        messages: list[dict[str, Any]] = []
        for row in rows:
            msg: dict[str, Any] = {"role": row["role"], "content": row["content"]}
            if "tool_name" in row:
                msg["name"] = row["tool_name"]
            if "tool_request" in row:
                msg["tool_request"] = row["tool_request"]
            messages.append(msg)
        return messages

    def _persist_new_messages(self, new_messages: list[dict[str, Any]]) -> None:
        """Persist new turn messages to SQLite only when saving is enabled."""
        if self._db_path is None or not self._settings.save_history_enabled:
            return
        first_user_text = next(
            (str(m.get("content", "")).strip() for m in new_messages if m.get("role") == "user"),
            "",
        )
        for msg in new_messages:
            save_conversation_message(
                self._db_path,
                role=str(msg["role"]),
                content=str(msg.get("content", "")),
                tool_name=msg.get("name"),
                tool_request=msg.get("tool_request"),
                session_id=self._session_id,
            )
        if self._session_id and first_user_text:
            sessions = list_chat_sessions(self._db_path)
            cur = next((s for s in sessions if s["id"] == self._session_id), None)
            if cur is not None and cur["title"] == "New Chat":
                auto_title = " ".join(first_user_text.split()[:6])[:48] or "New Chat"
                rename_chat_session(self._db_path, self._session_id, auto_title)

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

    def set_save_history_enabled(self, enabled: bool) -> None:
        """Toggle whether conversation history is saved to SQLite."""
        self._settings.save_history_enabled = bool(enabled)

    def get_saved_history(self) -> list[dict[str, Any]]:
        """Return all saved conversation messages from SQLite (or in-memory history)."""
        if self._db_path is None:
            return list(self._history)
        return fetch_all_conversation(self._db_path, session_id=self._session_id)

    def clear_saved_history(self) -> int:
        """Delete saved conversation history from SQLite and clear in-memory history."""
        self._history.clear()
        if self._db_path is None:
            return 0
        if self._session_id is not None:
            return delete_conversation_history(self._db_path, session_id=self._session_id)
        return delete_conversation_history(self._db_path)

    def clear_history(self) -> None:
        """Clear in-memory conversation history."""
        self._history.clear()

    def rewind_to_user_message(self, user_msg_index: int) -> bool:
        """Rewind active session history before the Nth saved user message for editing."""
        if user_msg_index < 0:
            return False
        if self._db_path is not None:
            removed = truncate_conversation_from_user_index(
                self._db_path,
                session_id=self._session_id,
                user_msg_index=user_msg_index,
            )
            self._history = self._load_recent_model_messages()
            return removed > 0
        seen = 0
        for idx, msg in enumerate(self._history):
            if msg.get("role") == "user":
                if seen == user_msg_index:
                    self._history = self._history[:idx]
                    return True
                seen += 1
        return False

    @property
    def cloud_usage_stats(self) -> dict[str, int | None]:
        """Return tracked Cloud API usage from SQLite or in-memory counters."""
        if self._db_path is not None:
            return fetch_cloud_usage(self._db_path)
        return dict(self._memory_cloud_usage)

    def reset_cloud_usage(self) -> dict[str, int | None]:
        """Reset tracked Cloud API usage counters."""
        self._memory_cloud_usage = {
            "requests_used": 0,
            "total_units": 0,
            "rate_limit": None,
            "rate_remaining": None,
        }
        if self._db_path is not None:
            return db_reset_cloud_usage(self._db_path)
        return dict(self._memory_cloud_usage)

    def _record_connector_usage(self) -> None:
        """Record usage captured by the active connector if available."""
        pop_fn = getattr(self._connector, "pop_last_usage", None)
        if not callable(pop_fn):
            return
        usage = pop_fn()
        if not isinstance(usage, dict):
            return
        req_delta = int(usage.get("requests_delta") or 1)
        units_delta = int(usage.get("units_delta") or 0)
        rate_limit = usage.get("rate_limit")
        rate_remaining = usage.get("rate_remaining")
        self._memory_cloud_usage["requests_used"] = int(
            self._memory_cloud_usage.get("requests_used") or 0
        ) + req_delta
        self._memory_cloud_usage["total_units"] = int(
            self._memory_cloud_usage.get("total_units") or 0
        ) + units_delta
        if rate_limit is not None:
            self._memory_cloud_usage["rate_limit"] = int(rate_limit)
        if rate_remaining is not None:
            self._memory_cloud_usage["rate_remaining"] = int(rate_remaining)
        if self._db_path is not None:
            record_cloud_usage(
                self._db_path,
                request_delta=req_delta,
                units_delta=units_delta,
                rate_limit=rate_limit,
                rate_remaining=rate_remaining,
            )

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
        """Prepend system prompt and cross-chat long-term memory to trimmed recent history."""
        trimmed = self._trim_history(pending_history)
        facts = self.get_memory_facts()
        past_chats = (
            fetch_past_chat_summaries(self._db_path, exclude_session_id=self._session_id)
            if self._db_path is not None
            else []
        )
        memory_block = format_memory_context(facts, past_chats=past_chats)
        sys_prompt = self._settings.system_prompt
        if "THE BOOK OF QUADRIS" not in sys_prompt:
            sys_prompt = f"{sys_prompt}\n\n{QUADRIS_IDENTITY_BOOK_BRIEF}"
        last_user = ""
        for item in reversed(trimmed):
            if item.get("role") == "user":
                last_user = str(item.get("content", ""))
                break
        if needs_quadris_spec(last_user) and "QUADRIS PIN-TO-PIN IDENTITY" not in sys_prompt:
            sys_prompt = f"{sys_prompt}\n\n{QUADRIS_PIN_TO_PIN_SPEC}"
        if memory_block:
            sys_prompt = f"{sys_prompt}\n\n{memory_block}"
        return [{"role": "system", "content": sys_prompt}, *trimmed]

    def _resolve_tool_arguments(self, request: ToolRequest) -> ToolRequest:
        if request.name == "draft_email":
            args = dict(request.arguments)
            raw_to = str(args.get("to", "")).strip()
            if raw_to and "@" not in raw_to:
                resolved = resolve_recipient_from_memory(raw_to, self.get_memory_facts())
                if resolved:
                    args["to"] = resolved
                else:
                    args.pop("to", None)
            return ToolRequest(name=request.name, arguments=args)
        return request

    def _run_single_tool(self, request: ToolRequest) -> ToolExecutionRecord:
        """Validate, confirm (when required), execute, and log one tool request."""
        request = self._resolve_tool_arguments(request)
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
        new_messages = [
            {"role": "user", "content": user_text},
            {"role": "assistant", "content": record.output},
        ]
        self._persist_new_messages(new_messages)
        self._history = self._trim_history([*self._history, *new_messages])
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

        effective_text = cleaned_text
        if is_retry_command(cleaned_text):
            previous_task = resolve_retry_command(cleaned_text, self._history)
            if previous_task:
                effective_text = previous_task

        self._learn_from_text(effective_text)
        facts = self.get_memory_facts()
        rule_request = match_rule_command(effective_text, self._settings, memory_facts=facts)
        if rule_request is not None:
            return self._handle_rule_command(cleaned_text, rule_request)

        new_messages: list[dict[str, Any]] = [{"role": "user", "content": cleaned_text}]
        pending_history = [*self._history, *new_messages]
        executed_results: list[ToolExecutionRecord] = []
        steps_used = 0

        while True:
            model_messages = self._build_model_messages(pending_history)
            try:
                response = self._connector.chat(model_messages, self._tools)
                self._record_connector_usage()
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
                assistant_msg = {"role": "assistant", "content": response.text}
                new_messages.append(assistant_msg)
                pending_history.append(assistant_msg)
                self._persist_new_messages(new_messages)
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
                stop_msg = {"role": "assistant", "content": stop_message}
                new_messages.append(stop_msg)
                pending_history.append(stop_msg)
                self._persist_new_messages(new_messages)
                self._history = self._trim_history(pending_history)
                return BrainReply(
                    ok=False,
                    text=stop_message,
                    steps_used=steps_used,
                    tool_results=executed_results,
                    error="Tool step limit reached.",
                )

            tool_call_msg = {
                "role": "assistant",
                "content": "",
                "tool_request": {
                    "name": tool_request.name,
                    "arguments": tool_request.arguments,
                },
            }
            new_messages.append(tool_call_msg)
            pending_history.append(tool_call_msg)
            record = self._run_single_tool(tool_request)
            executed_results.append(record)
            steps_used += 1
            tool_result_msg = {
                "role": "tool",
                "name": tool_request.name,
                "content": record.output,
            }
            new_messages.append(tool_result_msg)
            pending_history.append(tool_result_msg)
