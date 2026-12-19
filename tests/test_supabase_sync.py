"""Unit tests for zero-dependency Supabase cross-device sync and merge logic."""

from __future__ import annotations

import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from api.call import handle_vercel_rpc
from config.settings import Settings
from core.ai_connector import MockConnector
from core.brain import Brain
from database.database import create_chat_session, fetch_all_conversation, fetch_all_memory_facts, initialize_database, save_conversation_message
from database.supabase_sync import (
    SupabaseSyncSecurityError,
    is_supabase_configured,
    merge_sync_states,
    sanitize_sync_payload,
    sync_state_with_supabase,
)
from interface.dashboard import QuadrisBridge
from safety.action_log import ActionLog


class _JsonResp(io.BytesIO):
    status = 200

    def __enter__(self) -> _JsonResp:
        return self

    def __exit__(self, *args: object) -> None:
        return None


class TestSupabaseSync(unittest.TestCase):
    """Verify Supabase payload security checks, deterministic merge, and RPC integration."""

    def test_sanitize_blocks_secrets_and_binary_audio(self) -> None:
        """Verify forbidden password, api_key, and binary audio payloads are rejected."""
        with self.assertRaises(SupabaseSyncSecurityError):
            sanitize_sync_payload({"api_key": "nvapi-secret"})
        with self.assertRaises(SupabaseSyncSecurityError):
            sanitize_sync_payload({"sessions": [{"id": "c1", "password": "vrhs"}]})
        with self.assertRaises(SupabaseSyncSecurityError):
            sanitize_sync_payload({"raw_wav": b"RIFF"})

    def test_merge_sync_states_combines_chats_memory_routines_and_reminders(self) -> None:
        """Verify cross-device merge keeps newest chats and combines memory across devices."""
        local = {
            "sessions": [
                {
                    "id": "chat-1",
                    "title": "PC Chat",
                    "updated_at": "2026-12-19T05:00:00Z",
                    "messages": [{"role": "user", "content": "open notepad", "timestamp": "t1"}],
                }
            ],
            "memory_facts": [{"key": "my_email", "label": "My Email", "value": "pc@example.com", "updated_at": "t2"}],
            "routines": [{"id": "morning", "name": "Morning", "steps": ["open youtube"], "updated_at": "t1"}],
            "reminders": [{"id": "rem-1", "title": "Study", "due_at": "2026-12-19T19:00:00", "done": False, "updated_at": "t1"}],
        }
        remote = {
            "sessions": [
                {
                    "id": "chat-2",
                    "title": "Phone Chat",
                    "updated_at": "2026-12-19T05:10:00Z",
                    "messages": [{"role": "user", "content": "open docs", "timestamp": "t2"}],
                }
            ],
            "memory_facts": [{"key": "friend_email", "label": "Friend Email", "value": "friend@example.com", "updated_at": "t3"}],
            "routines": [],
            "reminders": [],
        }
        merged = merge_sync_states(local, remote)
        self.assertEqual([s["id"] for s in merged["sessions"]], ["chat-2", "chat-1"])
        fact_keys = {item["key"] for item in merged["memory_facts"]}
        self.assertEqual(fact_keys, {"my_email", "friend_email"})
        self.assertEqual(len(merged["routines"]), 1)
        self.assertEqual(len(merged["reminders"]), 1)

    def test_sync_with_supabase_pulls_merges_and_pushes(self) -> None:
        """Verify end-to-end sync pulls remote row, merges locally, and pushes back via PostgREST."""
        remote_rows = [
            {
                "sync_id": "quadris_primary",
                "sessions_json": [
                    {
                        "id": "remote-chat",
                        "title": "Phone",
                        "updated_at": "2026-12-19T05:20:00Z",
                        "messages": [{"role": "user", "content": "hello from phone", "timestamp": "t1"}],
                    }
                ],
                "memory_facts_json": [{"key": "city", "label": "City", "value": "Hyderabad", "updated_at": "t1"}],
                "routines_json": [],
                "reminders_json": [],
                "updated_at": "2026-12-19T05:20:00Z",
            }
        ]
        pushed_bodies: list[dict[str, object]] = []

        def _fake_urlopen(req: object, timeout: float = 10.0) -> _JsonResp:
            method = getattr(req, "get_method", lambda: "GET")()
            if method == "GET":
                return _JsonResp(json.dumps(remote_rows).encode("utf-8"))
            raw_data = getattr(req, "data", b"{}")
            pushed_bodies.append(json.loads(raw_data.decode("utf-8")))
            return _JsonResp(b"")

        with patch.dict(
            os.environ,
            {"QUADRIS_SUPABASE_URL": "https://demo.supabase.co", "QUADRIS_SUPABASE_KEY": "anon-demo-key"},
            clear=False,
        ):
            self.assertTrue(is_supabase_configured())
            with patch("urllib.request.urlopen", side_effect=_fake_urlopen):
                status, rpc_res = handle_vercel_rpc(
                    "sync_with_cloud",
                    [{"sessions": [], "memory_facts": [{"key": "name", "label": "Name", "value": "Sai"}]}],
                )
        self.assertEqual(status.value, 200)
        self.assertTrue(rpc_res["result"]["ok"])
        self.assertEqual(len(pushed_bodies), 1)
        self.assertEqual(len(pushed_bodies[0]["sessions_json"]), 1)
        self.assertEqual(len(pushed_bodies[0]["memory_facts_json"]), 2)

    def test_bridge_sync_with_cloud_persists_into_sqlite(self) -> None:
        """Verify Desktop QuadrisBridge saves remote sessions and memory facts into SQLite."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "quadris.db"
            initialize_database(db_path)
            create_chat_session(db_path, title="Local PC", session_id="pc-1")
            save_conversation_message(db_path, role="user", content="pc cmd", session_id="pc-1")

            bridge = QuadrisBridge(
                settings=Settings(db_path=str(db_path)),
                brain=Brain(connector=MockConnector(), settings=Settings(), db_path=db_path, session_id="pc-1"),
                action_log=ActionLog(db_path=db_path),
                db_path=db_path,
            )
            bridge.unlock_app("vrhs.sai.ai.2026-2027")

            remote_payload = {
                "sessions": [
                    {
                        "id": "pc-1",
                        "title": "Local PC",
                        "updated_at": "2026-12-19T05:00:00Z",
                        "messages": [{"role": "user", "content": "pc cmd", "timestamp": "t1"}],
                    },
                    {
                        "id": "phone-1",
                        "title": "Phone Session",
                        "updated_at": "2026-12-19T05:30:00Z",
                        "messages": [{"role": "user", "content": "phone cmd", "timestamp": "t2"}],
                    },
                ],
                "memory_facts": [{"key": "my_email", "label": "My Email", "value": "sai@example.com"}],
                "routines": [],
                "reminders": [],
                "updated_at": "2026-12-19T05:30:00Z",
            }
            with patch("interface.dashboard.sync_state_with_supabase", return_value=remote_payload):
                res = bridge.sync_with_cloud()
            self.assertTrue(res["ok"])
            phone_msgs = fetch_all_conversation(db_path, session_id="phone-1")
            self.assertEqual(len(phone_msgs), 1)
            self.assertEqual(phone_msgs[0]["content"], "phone cmd")
            facts = fetch_all_memory_facts(db_path)
            self.assertEqual(facts[0]["value"], "sai@example.com")
