"""Unit tests for dual-key Nemotron model router (Key 1 assigns, Key 2 executes)."""

from __future__ import annotations

import os
import unittest
from unittest.mock import patch

from api.call import handle_vercel_rpc
from config.settings import (
    DEFAULT_CLOUD_MODEL,
    Settings,
    get_router_api_key,
    get_worker_api_key,
)
from core.ai_connector import AIResponse, CloudConnector, ConnectorError
from core.model_router import (
    DEFAULT_WORKER_MODEL_POOL,
    RouterDecision,
    parse_worker_models_list,
    route_request,
    run_with_worker_fallback,
)


class _StubRouterConnector:
    def __init__(self, reply_text: str) -> None:
        self._reply = reply_text
        self.last_messages: list[dict[str, object]] = []

    def chat(self, messages: list[dict[str, object]], tools: list[dict[str, object]]) -> AIResponse:
        self.last_messages = messages
        return AIResponse(text=self._reply)


class TestModelRouter(unittest.TestCase):
    """Tests ensuring Key 1 only routes and Key 2 executes from the Nemotron pool."""

    def test_default_cloud_model_cleared_and_pool_has_multiple_models(self) -> None:
        """Verify hardcoded single model default is removed and pool has multiple models."""
        self.assertEqual(DEFAULT_CLOUD_MODEL, "")
        self.assertGreaterEqual(len(DEFAULT_WORKER_MODEL_POOL), 3)
        cfg = Settings(ai_provider="cloud")
        self.assertEqual(cfg.cloud_model, "")
        self.assertEqual(parse_worker_models_list("m1, m2, m1"), ["m1", "m2"])

    def test_router_assigns_valid_model_and_rejects_unknown_model(self) -> None:
        """Verify Router LLM picks from pool and falls back safely if it invents a model."""
        pool = [
            "nvidia/nemotron-3.5-super-vl-120b-a12b",
            "nvidia/nemotron-3-ultra-550b-a55b",
            "nvidia/nemotron-3.5-lightning-30b-a3b",
        ]
        router = _StubRouterConnector(
            '{"task_type": "reasoning", "model": "nvidia/nemotron-3-ultra-550b-a55b", "reason": "Complex coding."}'
        )
        decision = route_request("design a sorting algorithm", router_connector=router, worker_pool=pool)
        self.assertTrue(decision.used_llm_router)
        self.assertEqual(decision.assigned_model, "nvidia/nemotron-3-ultra-550b-a55b")
        self.assertNotIn(decision.assigned_model, decision.fallback_models)

        bad_router = _StubRouterConnector('{"task_type": "chat", "model": "fake/unknown-model"}')
        fb_decision = route_request("hello", router_connector=bad_router, worker_pool=pool)
        self.assertFalse(fb_decision.used_llm_router)
        self.assertIn(fb_decision.assigned_model, pool)

        vision_decision = route_request(
            "read this screenshot",
            has_image=True,
            router_connector=_StubRouterConnector('{"task_type": "fast", "model": "nvidia/nemotron-3-ultra-550b-a55b"}'),
            worker_pool=pool,
        )
        self.assertEqual(vision_decision.assigned_model, "nvidia/nemotron-3.5-super-vl-120b-a12b")

    def test_worker_fallback_and_dual_env_keys(self) -> None:
        """Verify worker tries fallback models on error and dual keys stay isolated."""
        decision = RouterDecision(
            task_type="fast",
            assigned_model="model-a",
            fallback_models=("model-b", "model-c"),
        )

        class _FlakyWorker:
            def __init__(self, model_id: str) -> None:
                self._id = model_id

            def chat(self, messages: list[dict[str, object]], tools: list[dict[str, object]]) -> AIResponse:
                if self._id == "model-a":
                    raise ConnectorError("rate limited")
                return AIResponse(text=f"ok from {self._id}")

        resp, used, attempted = run_with_worker_fallback(
            decision,
            [{"role": "user", "content": "hi"}],
            [],
            lambda mid: _FlakyWorker(mid),
        )
        self.assertEqual(resp.text, "ok from model-b")
        self.assertEqual(used, "model-b")
        self.assertEqual(attempted, ["model-a", "model-b"])

        with patch.dict(
            os.environ,
            {
                "QUADRIS_ROUTER_API_KEY": "router-key-test",
                "QUADRIS_WORKER_API_KEY": "worker-key-test",
            },
            clear=True,
        ):
            self.assertEqual(get_router_api_key(), "router-key-test")
            self.assertEqual(get_worker_api_key(), "worker-key-test")
            _, ping_res = handle_vercel_rpc("unlock_app", ["wrong"])
            self.assertFalse(ping_res["result"]["ok"])

        conn = CloudConnector(model="model-a", api_key="explicit-key")
        self.assertEqual(conn._resolve_api_key(), "explicit-key")

    def test_vercel_test_connection_resolves_blank_worker_model_via_router(self) -> None:
        """Verify test_connection succeeds when cloud_model is blank by routing through the Nemotron pool."""
        class _OkConn:
            def chat(self, messages: list[dict[str, object]], tools: list[dict[str, object]]) -> AIResponse:
                return AIResponse(text="OK")

        with patch.dict(
            os.environ,
            {
                "QUADRIS_ROUTER_API_KEY": "r-key",
                "QUADRIS_ROUTER_MODEL": "nvidia/nemotron-3.5-super-vl-120b-a12b",
                "QUADRIS_WORKER_API_KEY": "w-key",
            },
            clear=True,
        ), patch("api.call.create_connector", return_value=_OkConn()):
            _, res = handle_vercel_rpc("test_connection", [{"ai_provider": "cloud", "cloud_model": ""}])
        self.assertTrue(res["result"]["ok"])
        self.assertIn("Connected via", res["result"]["message"])
