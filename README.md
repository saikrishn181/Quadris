# Quadris

Personal AI desktop assistant for Windows, written in Python.

See [PROJECT.md](PROJECT.md) for product scope, [AGENTS.md](AGENTS.md) for engineering rules, and [PLAN.md](PLAN.md) for the v1 build plan.

## v1 Structure

- `main.py` — Application entry point
- `config/settings.py` — Centralized application settings
- `core/` — Replaceable AI backends (`ai_connector.py`), conversation/tool loop (`brain.py`), approved tools (`tools.py`)
- `safety/` — Validation & confirmation rules (`permissions.py`), action records (`action_log.py`)
- `computer/` — Approved OS actions: apps (`apps.py`), files/folders (`files.py`), web search (`web.py`)
- `voice/` — Push-to-talk mic (`recorder.py`), English STT (`speech_to_text.py`), spoken replies (`text_to_speech.py`)
- `interface/` — `pywebview` bridge (`dashboard.py`), settings helpers (`settings.py`), and glossy Apple-style HTML/CSS/JS frontend (`interface/web/`)
- `database/database.py` — SQLite storage
- `tests/` — Unit test files (one per module)

## Windows Setup (64-bit Python 3.12)

```powershell
git clone https://github.com/saikrishn181/Quadris.git
cd Quadris
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

## Installing on Your Windows Computer

- **Quick Desktop Shortcut (no console window):** Create a Windows shortcut targeting `.venv\Scripts\pythonw.exe main.py` with Start-in set to your `Quadris` folder.
- **Standalone `.exe` (optional):** Install `pyinstaller` inside `.venv` (`pip install pyinstaller`) and run:
  ```powershell
  pyinstaller --noconfirm --windowed --name Quadris --add-data "interface/web;interface/web" main.py
  ```
