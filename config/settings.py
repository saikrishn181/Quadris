"""All Quadris settings in one place (defaults, loading, validation, and saving)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
import os
from pathlib import Path
from typing import Any

from core.quadris_knowledge import QUADRIS_PIN_TO_PIN_SPEC

DEFAULT_AI_PROVIDER = "mock"
DEFAULT_OLLAMA_MODEL = ""
DEFAULT_OLLAMA_HOST = "http://localhost:11434"
DEFAULT_CLOUD_MODEL = ""
DEFAULT_CLOUD_API_KEY_ENV = "QUADRIS_CLOUD_API_KEY"
DEFAULT_ROUTER_API_KEY_ENV = "QUADRIS_ROUTER_API_KEY"
DEFAULT_ROUTER_MODEL_ENV = "QUADRIS_ROUTER_MODEL"
DEFAULT_WORKER_API_KEY_ENV = "QUADRIS_WORKER_API_KEY"
DEFAULT_WORKER_MODELS_ENV = "QUADRIS_WORKER_MODELS"
DEFAULT_TIMEOUT_SECONDS = 60
DEFAULT_HISTORY_LIMIT = 20
DEFAULT_CLOUD_REQUEST_LIMIT = 1000
DEFAULT_SYSTEM_PROMPT = (
    "You are Quadris, an intelligent, warm, natural personal AI assistant (like Jarvis). "
    "Talk like a smart, thoughtful human companion—never robotic or stiff. Give helpful, direct answers, "
    "proactively think one step ahead in conversation, and match the user's language or mix "
    "(English, Telugu, Hindi, Tenglish, Hinglish, or trilingual mixes). "
    "STRICT ACTION SAFETY: Execute only device actions the user explicitly requested; never perform extra "
    "unrequested device actions without asking. Never claim an action happened unless a tool confirmed it. "
    "CRITICAL MEMORY & HONESTY RULE: Always read Saved User Memory and Recent Past Chats Context carefully. "
    "NEVER invent, guess, or make up any phone number, email address, name, or personal detail that is not "
    "explicitly present in the current message or Saved User Memory. If a requested phone number or detail is "
    "missing, ask the user clearly instead of typing or saying a fake number. "
    "Ask clarifying questions whenever a task (like drafting an important email) is missing details."
)
DEFAULT_DB_PATH = "data/quadris.db"
DEFAULT_STT_MODEL_SIZE = "base"
ALLOWED_STT_MODEL_SIZES = frozenset({"tiny", "base", "small"})
DEFAULT_SPEECH_LANGUAGE = "auto"
ALLOWED_SPEECH_LANGUAGES = frozenset({"auto", "en-IN", "te-IN", "hi-IN"})
DEFAULT_SAVE_HISTORY_ENABLED = True
DEFAULT_DEVICE_AUTHORIZED = False
DEFAULT_DESKTOP_PERMISSIONS_ACCEPTED = False
REQUIRED_DESKTOP_PERMISSIONS: tuple[str, ...] = (
    "microphone",
    "cursor_accessibility",
    "screen_fallback",
    "floating_bar",
    "apps_folders",
    "notifications",
)


def default_desktop_permissions() -> dict[str, bool]:
    """Return initial False state for every required Windows permission."""
    return {key: False for key in REQUIRED_DESKTOP_PERMISSIONS}


def all_desktop_permissions_granted(perms: dict[str, bool]) -> bool:
    """Return True only when every required Windows permission flag is True."""
    return all(bool(perms.get(key, False)) for key in REQUIRED_DESKTOP_PERMISSIONS)


class SettingsError(ValueError):
    """Raised when configuration values or files are invalid."""


def default_allowed_folders() -> list[str]:
    """Return default user folders resolved at runtime without hardcoded usernames."""
    home = Path.home()
    return [
        str(home / "Desktop"),
        str(home / "Documents"),
        str(home / "Downloads"),
    ]


def default_allowed_apps() -> dict[str, str]:
    """Return default approved Windows applications without personal paths."""
    return {
        "Notepad": "notepad.exe",
        "Calculator": "calc.exe",
        "Chrome": "chrome.exe",
    }


@dataclass
class Settings:
    """Central configuration object for Quadris v1."""

    ai_provider: str = DEFAULT_AI_PROVIDER
    ollama_model: str = DEFAULT_OLLAMA_MODEL
    ollama_host: str = DEFAULT_OLLAMA_HOST
    cloud_model: str = DEFAULT_CLOUD_MODEL
    router_model: str = ""
    worker_models_text: str = ""
    timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS
    history_limit: int = DEFAULT_HISTORY_LIMIT
    cloud_request_limit: int = DEFAULT_CLOUD_REQUEST_LIMIT
    system_prompt: str = DEFAULT_SYSTEM_PROMPT
    allowed_folders: list[str] = field(default_factory=default_allowed_folders)
    allowed_apps: dict[str, str] = field(default_factory=default_allowed_apps)
    db_path: str = DEFAULT_DB_PATH
    stt_model_size: str = DEFAULT_STT_MODEL_SIZE
    speech_language: str = DEFAULT_SPEECH_LANGUAGE
    save_history_enabled: bool = DEFAULT_SAVE_HISTORY_ENABLED
    device_authorized: bool = DEFAULT_DEVICE_AUTHORIZED
    desktop_permissions_accepted: bool = DEFAULT_DESKTOP_PERMISSIONS_ACCEPTED
    desktop_permissions: dict[str, bool] = field(default_factory=default_desktop_permissions)

    def __post_init__(self) -> None:
        """Validate core settings fields."""
        if not isinstance(self.ai_provider, str) or not self.ai_provider.strip():
            raise SettingsError("AI_PROVIDER must be a non-empty string.")
        self.ai_provider = self.ai_provider.strip().lower()

        if not isinstance(self.ollama_model, str):
            raise SettingsError("OLLAMA_MODEL must be a string.")
        self.ollama_model = self.ollama_model.strip()

        if not isinstance(self.ollama_host, str) or not self.ollama_host.strip():
            raise SettingsError("OLLAMA_HOST must be a non-empty string.")
        self.ollama_host = self.ollama_host.strip()

        if not isinstance(self.cloud_model, str):
            raise SettingsError("cloud_model must be a string.")
        self.cloud_model = self.cloud_model.strip()

        if not isinstance(self.router_model, str):
            raise SettingsError("router_model must be a string.")
        self.router_model = self.router_model.strip()

        if not isinstance(self.worker_models_text, str):
            raise SettingsError("worker_models_text must be a string.")
        self.worker_models_text = self.worker_models_text.strip()

        if (
            not isinstance(self.timeout_seconds, int)
            or isinstance(self.timeout_seconds, bool)
            or self.timeout_seconds <= 0
        ):
            raise SettingsError("timeout_seconds must be a positive integer.")

        if (
            not isinstance(self.history_limit, int)
            or isinstance(self.history_limit, bool)
            or self.history_limit <= 0
        ):
            raise SettingsError("history_limit must be a positive integer.")

        if (
            not isinstance(self.cloud_request_limit, int)
            or isinstance(self.cloud_request_limit, bool)
            or self.cloud_request_limit <= 0
        ):
            raise SettingsError("cloud_request_limit must be a positive integer.")

        if not isinstance(self.system_prompt, str) or not self.system_prompt.strip():
            raise SettingsError("system_prompt must be a non-empty string.")

        if not isinstance(self.allowed_folders, list) or not all(
            isinstance(folder, str) and folder.strip() for folder in self.allowed_folders
        ):
            raise SettingsError("allowed_folders must be a list of non-empty folder paths.")

        if not isinstance(self.allowed_apps, dict):
            raise SettingsError("allowed_apps must be a mapping of app names to executables.")

        if not isinstance(self.db_path, str) or not self.db_path.strip():
            raise SettingsError("db_path must be a non-empty string.")

        if not isinstance(self.stt_model_size, str) or not self.stt_model_size.strip():
            raise SettingsError("stt_model_size must be a non-empty string.")
        norm_stt = self.stt_model_size.strip().lower()
        if norm_stt not in ALLOWED_STT_MODEL_SIZES:
            raise SettingsError("stt_model_size must be one of: tiny, base, small.")
        self.stt_model_size = norm_stt

        raw_lang = self.speech_language if isinstance(self.speech_language, str) else DEFAULT_SPEECH_LANGUAGE
        norm_lang = raw_lang.strip() or DEFAULT_SPEECH_LANGUAGE
        lang_lookup = {item.lower(): item for item in ALLOWED_SPEECH_LANGUAGES}
        if norm_lang.lower() not in lang_lookup:
            raise SettingsError(
                "speech_language must be one of: auto, en-IN, te-IN, hi-IN."
            )
        self.speech_language = lang_lookup[norm_lang.lower()]

        if not isinstance(self.save_history_enabled, bool):
            raise SettingsError("save_history_enabled must be a boolean.")

        if not isinstance(self.device_authorized, bool):
            raise SettingsError("device_authorized must be a boolean.")

        if not isinstance(self.desktop_permissions_accepted, bool):
            raise SettingsError("desktop_permissions_accepted must be a boolean.")

        if not isinstance(self.desktop_permissions, dict):
            raise SettingsError("desktop_permissions must be a mapping of permission flags.")

        normalized_perms = default_desktop_permissions()
        for key in REQUIRED_DESKTOP_PERMISSIONS:
            raw_val = self.desktop_permissions.get(key, False)
            if not isinstance(raw_val, bool):
                raise SettingsError(f"desktop_permissions['{key}'] must be a boolean.")
            normalized_perms[key] = raw_val
        self.desktop_permissions = normalized_perms
        if self.desktop_permissions_accepted and not all_desktop_permissions_granted(
            self.desktop_permissions
        ):
            self.desktop_permissions_accepted = False

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dictionary of all settings."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Settings:
        """Create a validated Settings instance from a dictionary."""
        if not isinstance(data, dict):
            raise SettingsError("Settings data must be a JSON object.")

        defaults = cls()
        return cls(
            ai_provider=data.get("ai_provider", defaults.ai_provider),
            ollama_model=data.get("ollama_model", defaults.ollama_model),
            ollama_host=data.get("ollama_host", defaults.ollama_host),
            cloud_model=data.get("cloud_model", defaults.cloud_model),
            router_model=data.get("router_model", defaults.router_model),
            worker_models_text=data.get("worker_models_text", defaults.worker_models_text),
            timeout_seconds=data.get("timeout_seconds", defaults.timeout_seconds),
            history_limit=data.get("history_limit", defaults.history_limit),
            cloud_request_limit=data.get("cloud_request_limit", defaults.cloud_request_limit),
            system_prompt=data.get("system_prompt", defaults.system_prompt),
            allowed_folders=data.get("allowed_folders", defaults.allowed_folders),
            allowed_apps=data.get("allowed_apps", defaults.allowed_apps),
            db_path=data.get("db_path", defaults.db_path),
            stt_model_size=data.get("stt_model_size", defaults.stt_model_size),
            speech_language=data.get("speech_language", defaults.speech_language),
            save_history_enabled=data.get(
                "save_history_enabled", defaults.save_history_enabled
            ),
            device_authorized=data.get("device_authorized", defaults.device_authorized),
            desktop_permissions_accepted=data.get(
                "desktop_permissions_accepted", defaults.desktop_permissions_accepted
            ),
            desktop_permissions=data.get(
                "desktop_permissions", default_desktop_permissions()
            ),
        )


def get_default_settings() -> Settings:
    """Return the default v1 Settings object."""
    return Settings()


def get_router_api_key() -> str:
    """Read API Key 1 (Router/Orchestrator) strictly from environment variables."""
    return os.environ.get(DEFAULT_ROUTER_API_KEY_ENV, "").strip()


def get_router_model() -> str:
    """Read the specific model ID for API Key 1 (Router) from environment variables."""
    return os.environ.get(DEFAULT_ROUTER_MODEL_ENV, "").strip()


def get_worker_api_key() -> str:
    """Read API Key 2 (Nemotron Worker Pool) strictly from environment variables."""
    return os.environ.get(DEFAULT_WORKER_API_KEY_ENV, "").strip()


def get_worker_models_env() -> str:
    """Read optional comma-separated worker pool override from environment variables."""
    return os.environ.get(DEFAULT_WORKER_MODELS_ENV, "").strip()


def get_cloud_api_key() -> str:
    """Read the active Cloud API key strictly from environment variables (never saved to disk)."""
    for env_name in (
        DEFAULT_WORKER_API_KEY_ENV,
        DEFAULT_ROUTER_API_KEY_ENV,
        DEFAULT_CLOUD_API_KEY_ENV,
        "NVIDIA_API_KEY",
        "VERTEX_API_KEY",
    ):
        raw = os.environ.get(env_name, "").strip()
        if raw:
            return raw
    return ""


def load_dotenv_file(dotenv_path: Path | None = None) -> None:
    """Load simple KEY=VALUE lines from an optional local .env file into os.environ defaults."""
    candidate = dotenv_path if dotenv_path is not None else Path(".env")
    if not candidate.is_file():
        return
    try:
        lines = candidate.read_text(encoding="utf-8").splitlines()
    except OSError:
        return
    for raw_line in lines:
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        clean_key = key.strip()
        clean_value = value.strip().strip("\"'")
        if clean_key and clean_value:
            os.environ.setdefault(clean_key, clean_value)


def _parse_int_env(var_name: str, raw_value: str) -> int:
    """Parse an integer environment variable with a readable error."""
    try:
        return int(raw_value.strip())
    except ValueError as exc:
        raise SettingsError(f"{var_name} must be an integer, got {raw_value!r}.") from exc


def _parse_bool_env(var_name: str, raw_value: str) -> bool:
    """Parse a boolean environment variable with a readable error."""
    normalized = raw_value.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise SettingsError(f"{var_name} must be true/false, got {raw_value!r}.")


def _apply_env_overrides(data: dict[str, Any]) -> dict[str, Any]:
    """Apply environment variable overrides to a settings dictionary."""
    updated = dict(data)

    provider = (
        os.environ.get("AI_PROVIDER")
        or os.environ.get("QUADRIS_AI_PROVIDER")
        or os.environ.get("QUADRIS_MODEL_BACKEND")
    )
    if provider is not None:
        updated["ai_provider"] = provider

    ollama_model = (
        os.environ.get("OLLAMA_MODEL")
        if "OLLAMA_MODEL" in os.environ
        else os.environ.get("QUADRIS_OLLAMA_MODEL")
    )
    if ollama_model is not None:
        updated["ollama_model"] = ollama_model

    if "QUADRIS_OLLAMA_HOST" in os.environ:
        updated["ollama_host"] = os.environ["QUADRIS_OLLAMA_HOST"]

    if "QUADRIS_CLOUD_MODEL" in os.environ:
        updated["cloud_model"] = os.environ["QUADRIS_CLOUD_MODEL"]

    if "QUADRIS_TIMEOUT_SECONDS" in os.environ:
        updated["timeout_seconds"] = _parse_int_env(
            "QUADRIS_TIMEOUT_SECONDS", os.environ["QUADRIS_TIMEOUT_SECONDS"]
        )

    if "QUADRIS_HISTORY_LIMIT" in os.environ:
        updated["history_limit"] = _parse_int_env(
            "QUADRIS_HISTORY_LIMIT", os.environ["QUADRIS_HISTORY_LIMIT"]
        )

    if "QUADRIS_CLOUD_REQUEST_LIMIT" in os.environ:
        updated["cloud_request_limit"] = _parse_int_env(
            "QUADRIS_CLOUD_REQUEST_LIMIT", os.environ["QUADRIS_CLOUD_REQUEST_LIMIT"]
        )

    if "QUADRIS_DB_PATH" in os.environ:
        updated["db_path"] = os.environ["QUADRIS_DB_PATH"]

    if "QUADRIS_STT_MODEL_SIZE" in os.environ:
        updated["stt_model_size"] = os.environ["QUADRIS_STT_MODEL_SIZE"]

    if "QUADRIS_SAVE_HISTORY" in os.environ:
        updated["save_history_enabled"] = _parse_bool_env(
            "QUADRIS_SAVE_HISTORY", os.environ["QUADRIS_SAVE_HISTORY"]
        )

    if "QUADRIS_DEVICE_AUTHORIZED" in os.environ:
        updated["device_authorized"] = _parse_bool_env(
            "QUADRIS_DEVICE_AUTHORIZED", os.environ["QUADRIS_DEVICE_AUTHORIZED"]
        )

    return updated


def load_settings(config_path: Path | None = None, dotenv_path: Path | None = None) -> Settings:
    """Load settings from JSON file (if present), optional .env defaults, and environment overrides."""
    if dotenv_path is not None:
        load_dotenv_file(dotenv_path)
    elif config_path is None:
        load_dotenv_file(Path(".env"))
    else:
        load_dotenv_file(config_path.parent / ".env")
        if config_path.parent.name == "data":
            load_dotenv_file(config_path.parent.parent / ".env")

    data = get_default_settings().to_dict()

    if config_path is not None and config_path.exists():
        try:
            loaded = json.loads(config_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise SettingsError(f"Failed to read settings file '{config_path}': {exc}") from exc

        if not isinstance(loaded, dict):
            raise SettingsError(f"Settings file '{config_path}' must contain a JSON object.")
        data.update(loaded)

    data = _apply_env_overrides(data)
    return Settings.from_dict(data)


def save_settings(settings: Settings, config_path: Path) -> None:
    """Persist validated settings to a JSON file."""
    config_path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(settings.to_dict(), indent=2)
    config_path.write_text(payload + "\n", encoding="utf-8")
