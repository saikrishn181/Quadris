"""Unit tests for core/brain.py."""

from __future__ import annotations

from pathlib import Path
import tempfile
from typing import Any
import unittest

from config.settings import Settings
from core.ai_connector import CloudConnector, ConnectorError, MockConnector
from core.brain import Brain
from database.database import fetch_all_conversation


class TestBrain(unittest.TestCase):
    """Tests for conversation history, system prompt, safety gating, limits, and failures."""

    def test_normal_reply_adds_system_prompt_and_keeps_history(self) -> None:
        """Verify Brain sends system prompt, returns reply, and stores user + assistant turns."""
        connector = MockConnector()
        connector.queue_text("Hello! How can I help?")
        settings = Settings()
        brain = Brain(connector=connector, settings=settings)

        reply = brain.ask("Hi Quadris")

        self.assertTrue(reply.ok)
        self.assertEqual(reply.text, "Hello! How can I help?")
        self.assertEqual(reply.steps_used, 0)
        sent_messages, _ = connector.call_history[0]
        self.assertEqual(sent_messages[0]["role"], "system")
        self.assertEqual(sent_messages[0]["content"], settings.system_prompt)
        self.assertEqual(len(brain.history), 2)
        self.assertEqual(brain.history[0], {"role": "user", "content": "Hi Quadris"})
        self.assertEqual(brain.history[1], {"role": "assistant", "content": "Hello! How can I help?"})

    def test_history_limit_enforced(self) -> None:
        """Verify stored and sent conversation history never exceeds settings.history_limit."""
        connector = MockConnector()
        settings = Settings(history_limit=4)
        brain = Brain(connector=connector, settings=settings)

        for idx in range(5):
            connector.queue_text(f"reply {idx}")
            reply = brain.ask(f"msg {idx}")
            self.assertTrue(reply.ok)

        self.assertEqual(len(brain.history), 4)
        self.assertEqual(brain.history[0]["content"], "msg 3")
        self.assertEqual(brain.history[-1]["content"], "reply 4")

        sent_messages, _ = connector.call_history[-1]
        self.assertEqual(sent_messages[0]["role"], "system")
        self.assertLessEqual(len(sent_messages) - 1, settings.history_limit)

    def test_unknown_tool_blocked_and_reported_to_model(self) -> None:
        """Verify unknown tools never execute and blocked feedback goes back to the model."""
        connector = MockConnector()
        connector.queue_tool_request("run_terminal", {"cmd": "rm -rf /"})
        connector.queue_text("I cannot run terminal commands.")

        executed_calls: list[str] = []
        logged_events: list[tuple[str, str]] = []

        def executor(name: str, args: dict[str, Any]) -> dict[str, Any]:
            executed_calls.append(name)
            return {"ok": True}

        def logger(name: str, args: dict[str, Any], approved: bool, status: str, detail: str) -> None:
            logged_events.append((name, status))

        brain = Brain(
            connector=connector,
            settings=Settings(),
            tools=[{"name": "open_application"}],
            safety_checker=lambda name, args, cfg: (True, "ok"),
            confirm_fn=lambda name, args: True,
            tool_executor=executor,
            action_logger=logger,
        )

        reply = brain.ask("Run a shell command")

        self.assertTrue(reply.ok)
        self.assertEqual(reply.text, "I cannot run terminal commands.")
        self.assertEqual(executed_calls, [])
        self.assertEqual(logged_events, [("run_terminal", "blocked")])
        self.assertEqual(len(reply.tool_results), 1)
        self.assertFalse(reply.tool_results[0].ok)
        self.assertIn("Blocked unknown", reply.tool_results[0].output)

    def test_approved_tool_executes_and_returns_result_to_model(self) -> None:
        """Verify approved tool passes safety + confirmation and sends result back to model."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            folder = str(Path(tmp_dir) / "QuadrisTest")
            connector = MockConnector()
            connector.queue_tool_request("create_folder", {"path": folder})

            brain = Brain(
                connector=connector,
                settings=Settings(allowed_folders=[tmp_dir]),
                confirm_fn=lambda name, args: True,
                tool_executor=lambda name, args: {"ok": True, "message": "Created folder"},
            )

            reply = brain.ask("Create a folder")

            self.assertTrue(reply.ok)
            self.assertEqual(reply.steps_used, 1)
            self.assertIn("Created folder", reply.text)
            self.assertTrue(reply.tool_results[0].approved)
            self.assertTrue(reply.tool_results[0].ok)

    def test_cancel_on_create_folder_prevents_execution(self) -> None:
        """Verify denying confirmation prevents tool execution."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            folder = str(Path(tmp_dir) / "CancelledFolder")
            connector = MockConnector()
            connector.queue_tool_request("create_folder", {"path": folder})
            connector.queue_text("Okay, I cancelled creating the folder.")
            ran: list[str] = []

            brain = Brain(
                connector=connector,
                settings=Settings(allowed_folders=[tmp_dir]),
                confirm_fn=lambda name, args: False,
                tool_executor=lambda name, args: ran.append(name) or {"ok": True},
            )

            reply = brain.ask("Create a folder")

            self.assertTrue(reply.ok)
            self.assertEqual(ran, [])
            self.assertFalse(reply.tool_results[0].approved)
            self.assertIn("Cancelled", reply.tool_results[0].output)

    def test_rule_command_open_notepad_bypasses_model_with_safety_check(self) -> None:
        """Verify 'open notepad' runs via rule + safety check without calling the AI model."""
        connector = MockConnector()
        ran: list[tuple[str, dict[str, Any]]] = []

        def executor(name: str, args: dict[str, Any]) -> dict[str, Any]:
            ran.append((name, args))
            return {"ok": True, "message": "Opened Notepad."}

        brain = Brain(
            connector=connector,
            settings=Settings(),
            tool_executor=executor,
        )

        reply = brain.ask("open notepad")

        self.assertTrue(reply.ok)
        self.assertEqual(reply.text, "Opened Notepad.")
        self.assertEqual(ran, [("open_application", {"name": "Notepad"})])
        self.assertEqual(connector.call_history, [])

    def test_step_limit_stops_after_five_tool_steps(self) -> None:
        """Verify tool loop stops after 5 executed steps and does not run a 6th."""
        connector = MockConnector()
        for idx in range(7):
            connector.queue_tool_request("search_files", {"query": f"file_{idx}"})

        executions: list[str] = []

        def executor(name: str, args: dict[str, Any]) -> dict[str, Any]:
            executions.append(str(args.get("query")))
            return {"ok": True, "message": "found 0 files"}

        brain = Brain(
            connector=connector,
            settings=Settings(),
            tool_executor=executor,
        )

        reply = brain.ask("Keep searching")

        self.assertFalse(reply.ok)
        self.assertEqual(reply.steps_used, 5)
        self.assertEqual(len(executions), 5)
        self.assertEqual(reply.error, "Tool step limit reached.")
        self.assertIn("5 tool steps", reply.text)

    def test_model_failure_does_not_corrupt_history(self) -> None:
        """Verify history stays unchanged if the model fails mid-request (even after a tool step)."""
        connector = MockConnector()
        connector.queue_text("First reply")
        brain = Brain(
            connector=connector,
            settings=Settings(),
            tool_executor=lambda name, args: {"ok": True, "message": "ok"},
        )

        first = brain.ask("First message")
        self.assertTrue(first.ok)
        history_before_failure = brain.history

        connector.queue_error(ConnectorError("Timeout after 60s"))
        failed_direct = brain.ask("Will fail immediately")
        self.assertFalse(failed_direct.ok)
        self.assertEqual(brain.history, history_before_failure)

        connector.queue_tool_request("search_files", {"query": "notes"})
        connector.queue_error(ConnectorError("Backend crashed"))
        failed_mid_loop = brain.ask("Will fail after tool")
        self.assertFalse(failed_mid_loop.ok)
        self.assertEqual(brain.history, history_before_failure)

    def test_sqlite_history_saving_toggle_and_delete(self) -> None:
        """Verify SQLite persistence respects save_history_enabled and sends only recent messages."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "quadris.db"
            connector = MockConnector()
            settings = Settings(history_limit=2, save_history_enabled=True)
            brain = Brain(connector=connector, settings=settings, db_path=db_path)

            connector.queue_text("reply 1")
            brain.ask("hello 1")
            connector.queue_text("reply 2")
            brain.ask("hello 2")

            self.assertEqual(len(fetch_all_conversation(db_path)), 4)

            # Turn saving off: DB stays at 4 rows even after another turn.
            brain.set_save_history_enabled(False)
            connector.queue_text("reply 3")
            brain.ask("hello 3")
            self.assertEqual(len(fetch_all_conversation(db_path)), 4)

            # New Brain instance loads only recent 2 messages for the model.
            reloaded = Brain(connector=MockConnector(), settings=settings, db_path=db_path)
            self.assertEqual(len(reloaded.history), 2)
            self.assertEqual(reloaded.history[0]["content"], "hello 2")
            self.assertEqual(reloaded.history[1]["content"], "reply 2")
            self.assertEqual(len(reloaded.get_saved_history()), 4)

            removed = reloaded.clear_saved_history()
            self.assertEqual(removed, 4)
            self.assertEqual(reloaded.get_saved_history(), [])
            self.assertEqual(reloaded.history, [])

    def test_rule_commands_execute_without_calling_ai_model(self) -> None:
        """Verify websites, apps, and folder creation work via rules even when no model is available."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            connector = MockConnector()
            connector.queue_error(ConnectorError("Model must not be called for offline rules"))
            executed: list[tuple[str, dict[str, Any]]] = []

            def fake_executor(name: str, args: dict[str, Any]) -> dict[str, Any]:
                executed.append((name, args))
                return {"ok": True, "message": f"Executed {name} cleanly."}

            settings = Settings(allowed_folders=[tmp_dir])
            brain = Brain(
                connector=connector,
                settings=settings,
                confirm_fn=lambda name, args: True,
                tool_executor=fake_executor,
            )

            site_reply = brain.ask("please open youtube")
            self.assertTrue(site_reply.ok)
            self.assertEqual(connector.call_history, [])
            self.assertEqual(executed[-1], ("open_website", {"url": "https://www.youtube.com"}))

            app_reply = brain.ask("can you open calc")
            self.assertTrue(app_reply.ok)
            self.assertEqual(connector.call_history, [])
            self.assertEqual(executed[-1], ("open_application", {"name": "Calculator"}))

            target_dir = str(Path(tmp_dir) / "OfflineCreated")
            dir_reply = brain.ask(f"create folder {target_dir}")
            self.assertTrue(dir_reply.ok)
            self.assertEqual(connector.call_history, [])
            self.assertEqual(executed[-1], ("create_folder", {"path": target_dir}))

    def test_brain_executes_cloud_tool_call_through_safety_check(self) -> None:
        """Verify CloudConnector tool proposals still pass Quadris safety validation and confirmation."""
        import json as _json

        responses = [
            {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "functionCall": {
                                        "name": "open_website",
                                        "args": {"url": "https://www.python.org"},
                                    }
                                }
                            ]
                        }
                    }
                ]
            },
            {
                "candidates": [
                    {"content": {"parts": [{"text": "Opened Python website for you."}]}}
                ]
            },
        ]

        class _Resp:
            def __init__(self, data: dict[str, Any]) -> None:
                self._raw = _json.dumps(data).encode("utf-8")

            def read(self) -> bytes:
                return self._raw

            def __enter__(self) -> _Resp:
                return self

            def __exit__(self, *args: object) -> bool:
                return False

        connector = CloudConnector(
            model="gemini-2.5-flash",
            api_key="dummy-key",
            urlopen_fn=lambda req, timeout=60: _Resp(responses.pop(0)),
        )
        executed: list[tuple[str, dict[str, Any]]] = []
        brain = Brain(
            connector=connector,
            settings=Settings(ai_provider="cloud"),
            tool_executor=lambda name, args: executed.append((name, args)) or {"ok": True, "message": "ok"},
        )

        reply = brain.ask("Check Python documentation online")
        self.assertTrue(reply.ok)
        self.assertEqual(reply.text, "Opened Python website for you.")
        self.assertEqual(executed, [("open_website", {"url": "https://www.python.org"})])
