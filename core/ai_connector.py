"""Replaceable AI model backends (Mock first, Ollama next, Cloud later)."""

from __future__ import annotations

from typing import Any


class ModelBackend:
    """Base interface implemented by all AI model backends."""

    def generate_response(
        self,
        prompt: str,
        tools: list[dict[str, Any]],
        history: list[dict[str, str]] | None = None,
    ) -> dict[str, Any]:
        """Return a structured reply and any proposed tool calls."""
        pass


class MockModelBackend(ModelBackend):
    """Deterministic mock model backend for offline testing and v1 development."""

    def generate_response(
        self,
        prompt: str,
        tools: list[dict[str, Any]],
        history: list[dict[str, str]] | None = None,
    ) -> dict[str, Any]:
        """Return a mock structured reply and proposed tool calls."""
        pass


class OllamaModelBackend(ModelBackend):
    """Local Ollama model backend (configured after hardware specs are finalized)."""

    def generate_response(
        self,
        prompt: str,
        tools: list[dict[str, Any]],
        history: list[dict[str, str]] | None = None,
    ) -> dict[str, Any]:
        """Query a local Ollama model and return a structured reply and tool calls."""
        pass


def create_model_backend(backend_name: str, settings: dict[str, Any]) -> ModelBackend:
    """Instantiate the selected model backend behind the unified interface."""
    pass
