"""Dual-key Nemotron model router (Key 1 assigns task model; Key 2 executes from pool)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
import json
import re
from typing import Any

from core.ai_connector import AIConnector, AIResponse, ConnectorError

DEFAULT_WORKER_MODEL_POOL: tuple[dict[str, str], ...] = (
    {
        "id": "nvidia/nemotron-3.5-super-vl-120b-a12b",
        "role": "vision",
        "summary": "Multimodal vision, screenshots, icons, charts, and tool calling.",
    },
    {
        "id": "nvidia/nemotron-nano-12b-v2-vl",
        "role": "vision_fast",
        "summary": "Fast lightweight vision fallback for screenshots and mobile UI.",
    },
    {
        "id": "nvidia/nemotron-3-ultra-550b-a55b",
        "role": "reasoning",
        "summary": "Deep reasoning, complex coding, architecture, and multi-step planning.",
    },
    {
        "id": "nvidia/nemotron-3.5-lightning-30b-a3b",
        "role": "fast",
        "summary": "Fast everyday chat, short Q&A, translations, and lightweight commands.",
    },
)

_VISION_RE = re.compile(
    r"\b(?:screen|screenshot|image|picture|photo|icon|diagram|chart|layout|look\s+at|see\s+my|what\s+is\s+on)\b",
    re.IGNORECASE,
)
_REASONING_RE = re.compile(
    r"\b(?:code|script|debug|bug|error|traceback|architecture|plan|design|analyze|analyse|"
    r"compare|algorithm|math|calculate|solve|refactor|write\s+a\s+program|explain\s+in\s+detail)\b",
    re.IGNORECASE,
)
_JSON_OBJ_RE = re.compile(r"\{[^{}]*\}", re.DOTALL)


@dataclass(frozen=True)
class RouterDecision:
    """Result returned by API Key 1 router assigning a worker model from API Key 2's pool."""

    task_type: str
    assigned_model: str
    fallback_models: tuple[str, ...] = field(default_factory=tuple)
    reason: str = ""
    used_llm_router: bool = False

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable summary safe to show in the UI and action logs."""
        return {
            "task_type": self.task_type,
            "assigned_model": self.assigned_model,
            "fallback_models": list(self.fallback_models),
            "reason": self.reason,
            "used_llm_router": self.used_llm_router,
        }


def get_default_worker_model_ids() -> list[str]:
    """Return the built-in ordered list of NVIDIA Nemotron worker model IDs."""
    return [entry["id"] for entry in DEFAULT_WORKER_MODEL_POOL]


def parse_worker_models_list(raw: str | list[str] | None) -> list[str]:
    """Parse a comma/newline-separated override list of worker model IDs, falling back to default pool."""
    items: list[str] = []
    if isinstance(raw, list):
        candidates = raw
    elif isinstance(raw, str):
        candidates = re.split(r"[,\n;]+", raw)
    else:
        candidates = []
    seen: set[str] = set()
    for part in candidates:
        cleaned = str(part or "").strip()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            items.append(cleaned)
    return items if items else get_default_worker_model_ids()


def _infer_task_type(user_text: str, *, has_image: bool, is_mobile_step: bool) -> str:
    """Infer task category deterministically when routing locally or as fallback."""
    if has_image or _VISION_RE.search(user_text):
        return "vision"
    if is_mobile_step:
        return "mobile_control"
    if _REASONING_RE.search(user_text):
        return "reasoning"
    return "fast"


def _pick_by_role(task_type: str, pool: list[str]) -> str:
    """Select the best matching model ID present in the active worker pool."""
    preferred_roles: dict[str, tuple[str, ...]] = {
        "vision": ("vision", "vision_fast", "reasoning", "fast"),
        "mobile_control": ("vision", "vision_fast", "fast", "reasoning"),
        "reasoning": ("reasoning", "vision", "fast", "vision_fast"),
        "coding": ("reasoning", "vision", "fast", "vision_fast"),
        "fast": ("fast", "vision_fast", "vision", "reasoning"),
        "chat": ("fast", "vision_fast", "vision", "reasoning"),
    }
    role_to_id = {entry["role"]: entry["id"] for entry in DEFAULT_WORKER_MODEL_POOL}
    for role in preferred_roles.get(task_type, ("fast", "vision", "reasoning", "vision_fast")):
        candidate = role_to_id.get(role, "")
        if candidate and candidate in pool:
            return candidate
    return pool[0]


def _build_fallbacks(primary: str, pool: list[str]) -> tuple[str, ...]:
    """Return ordered fallback model IDs excluding the primary assigned model."""
    return tuple(model_id for model_id in pool if model_id != primary)


def _extract_router_json(raw_text: str) -> dict[str, Any] | None:
    """Extract the first JSON object from a router model response."""
    cleaned = str(raw_text or "").strip()
    if not cleaned:
        return None
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass
    match = _JSON_OBJ_RE.search(cleaned)
    if not match:
        return None
    try:
        parsed = json.loads(match.group(0))
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        return None


def route_request(
    user_text: str,
    *,
    has_image: bool = False,
    is_mobile_step: bool = False,
    router_connector: AIConnector | None = None,
    worker_pool: list[str] | None = None,
) -> RouterDecision:
    """Use API Key 1 router (if configured) to assign a worker model from API Key 2's pool."""
    pool = parse_worker_models_list(worker_pool)
    default_task = _infer_task_type(user_text, has_image=has_image, is_mobile_step=is_mobile_step)
    default_model = _pick_by_role(default_task, pool)

    if router_connector is None:
        return RouterDecision(
            task_type=default_task,
            assigned_model=default_model,
            fallback_models=_build_fallbacks(default_model, pool),
            reason=f"Auto-selected {default_model} for {default_task}.",
            used_llm_router=False,
        )

    catalog_lines = "\n".join(f"- {model_id}" for model_id in pool)
    system_msg = (
        "You are Quadris Router (API Key 1). Your ONLY job is to classify the user's request and assign "
        "the single best worker model ID from the approved NVIDIA Nemotron pool below. "
        "NEVER answer the user's task yourself. Reply with ONLY valid JSON:\n"
        '{"task_type": "vision|mobile_control|reasoning|coding|fast|chat", '
        '"model": "<exact model id from pool>", "reason": "<short 1-line reason>"}\n\n'
        f"Approved Worker Pool (API Key 2):\n{catalog_lines}"
    )
    user_msg = json.dumps(
        {
            "request": str(user_text or "")[:600],
            "has_image": bool(has_image),
            "is_mobile_step": bool(is_mobile_step),
        },
        ensure_ascii=False,
    )
    try:
        resp = router_connector.chat(
            [
                {"role": "system", "content": system_msg},
                {"role": "user", "content": user_msg},
            ],
            tools=[],
        )
        parsed = _extract_router_json(resp.text)
    except Exception:
        parsed = None

    if parsed:
        chosen_model = str(parsed.get("model") or "").strip()
        chosen_task = str(parsed.get("task_type") or default_task).strip().lower() or default_task
        chosen_reason = str(parsed.get("reason") or "").strip()
        if chosen_model in pool:
            if has_image and "vl" not in chosen_model.lower() and "vision" not in chosen_model.lower():
                vision_pick = _pick_by_role("vision", pool)
                return RouterDecision(
                    task_type="vision",
                    assigned_model=vision_pick,
                    fallback_models=_build_fallbacks(vision_pick, pool),
                    reason=f"Upgraded to vision model {vision_pick} because an image is attached.",
                    used_llm_router=True,
                )
            return RouterDecision(
                task_type=chosen_task,
                assigned_model=chosen_model,
                fallback_models=_build_fallbacks(chosen_model, pool),
                reason=chosen_reason or f"Router assigned {chosen_model} for {chosen_task}.",
                used_llm_router=True,
            )

    return RouterDecision(
        task_type=default_task,
        assigned_model=default_model,
        fallback_models=_build_fallbacks(default_model, pool),
        reason=f"Fallback selected {default_model} for {default_task}.",
        used_llm_router=False,
    )


def run_with_worker_fallback(
    decision: RouterDecision,
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]],
    connector_factory: Callable[[str], AIConnector],
) -> tuple[AIResponse, str, list[str]]:
    """Run the assigned worker model on API Key 2, falling back through pool models on error."""
    attempted: list[str] = []
    last_error: Exception | None = None
    candidates = [decision.assigned_model, *decision.fallback_models]
    for model_id in candidates:
        attempted.append(model_id)
        try:
            conn = connector_factory(model_id)
            resp = conn.chat(messages, tools)
            return resp, model_id, attempted
        except Exception as exc:
            last_error = exc
            continue
    raise ConnectorError(
        f"All worker models failed ({', '.join(attempted)}): {last_error}"
    )
