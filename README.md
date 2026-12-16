# Quadris

Personal AI desktop assistant for Windows, written in Python.

See [PROJECT.md](PROJECT.md) for full product scope, [AGENTS.md](AGENTS.md) for engineering rules, and [PLAN.md](PLAN.md) for the 3-day v1 build plan.

## v1 Structure

- `main.py` — Application entry point
- `config/settings.py` — Centralized application settings
- `core/` — Replaceable AI backends (`ai_connector.py`), conversation/tool loop (`brain.py`), approved tools (`tools.py`)
- `safety/` — Validation & confirmation rules (`permissions.py`), action records (`action_log.py`)
- `computer/` — Approved OS actions: apps (`apps.py`), files/folders (`files.py`), web search (`web.py`)
- `voice/` — Push-to-talk mic (`recorder.py`), English STT (`speech_to_text.py`), spoken replies (`text_to_speech.py`)
- `interface/` — Clean desktop UI (`dashboard.py`) and settings screen (`settings.py`)
- `database/database.py` — SQLite storage
- `tests/` — Unit test files (one per module)
