# PLAN.md — 3-Day Version 1 Build Plan

Work through **one step at a time** following `AGENTS.md` and `PROJECT.md`.
No code is written until a step is started. All steps begin as **Not done**.

---

## Day 1 — Core Structure, Model Interface, Safety & Device Tools

### Step 1: Project layout, settings loader, and action log
- **Goal:** Create the basic Python package structure, configuration/settings storage (allowed folders, approved apps, model choice, voice toggle), and persistent action log writer.
- **Files:** `quadris/__init__.py`, `quadris/config.py`, `quadris/action_log.py`, `requirements.txt` (empty or stdlib-first notes).
- **Test I can do by hand:** Run a small CLI check or read the generated settings and log JSON files to verify defaults load cleanly and a sample log entry is saved without personal paths or keys.
- **Status:** Not done

### Step 2: Replaceable model interface and Mock model
- **Goal:** Define the unified model adapter interface (structured response + proposed tool calls) and build the Mock model so all features can be developed and tested without Ollama yet.
- **Files:** `quadris/models/__init__.py`, `quadris/models/base.py`, `quadris/models/mock_model.py`.
- **Test I can do by hand:** Send sample prompts (like *"open VS Code and create a Python file"* or *"find notes.txt"*) to the Mock model and inspect the structured reply and tool requests it returns.
- **Status:** Not done

### Step 3: Safety gate and confirmation policy
- **Goal:** Build the rule checker that verifies tool names, normalizes and restricts paths to allowed folders, checks the approved apps list, blocks shell/disallowed executables, and marks sensitive requests as needing confirmation.
- **Files:** `quadris/safety.py`.
- **Test I can do by hand:** Test safe vs. unsafe requests (for example, creating a file inside Documents vs. trying to access Windows system folders or launch a terminal) and confirm unsafe requests are rejected.
- **Status:** Not done

### Step 4: File and folder tools
- **Goal:** Implement `find_files`, `create_folder`, and `create_file` restricted to allowed directories with readable error messages.
- **Files:** `quadris/tools/__init__.py`, `quadris/tools/filesystem.py`.
- **Test I can do by hand:** Run each tool against a test folder inside an allowed directory to verify creating a folder, creating a `.py` file, and finding files by name all work on disk.
- **Status:** Not done

### Step 5: App launcher, web search, and core orchestrator
- **Goal:** Implement `open_app` (supporting approved apps and optional target file/folder paths like VS Code + a `.py` file), `web_search`, and the orchestrator loop connecting Model -> Safety Gate -> Confirmation -> Tool Execution -> Action Log.
- **Files:** `quadris/tools/apps.py`, `quadris/tools/web.py`, `quadris/orchestrator.py`.
- **Test I can do by hand:** Run a text prompt through the orchestrator with the Mock model for *"open VS Code and create a Python file"*, approve the confirmation prompt, and verify the `.py` file is created, VS Code opens, and the action log records the steps.
- **Status:** Not done

---

## Day 2 — Clean Desktop UI & English Push-to-Talk Voice

### Step 6: Simple, clean desktop UI window
- **Goal:** Create a clean main window with chat transcript, text input box, send button, push-to-talk button, and status line (confirming UI library choice, license, and size beforehand).
- **Files:** `quadris/ui/__init__.py`, `quadris/ui/main_window.py`, `main.py`.
- **Test I can do by hand:** Launch `main.py` on Windows, type a message in the clean window, and see the Mock reply appear without the UI freezing.
- **Status:** Not done

### Step 7: Confirmation dialog, background workers, action log viewer, and settings view
- **Goal:** Connect the UI to the orchestrator on background threads, show a clear confirmation popup before sensitive actions, and add simple views/dialogs for the action log and settings (allowed folders & approved apps).
- **Files:** `quadris/ui/dialogs.py`, `quadris/ui/main_window.py`.
- **Test I can do by hand:** Ask Quadris to create a folder or open an app from the UI, test both **Approve** and **Cancel** in the confirmation popup, and inspect the updated action log and settings views.
- **Status:** Not done

### Step 8: Push-to-talk English speech-to-text (STT)
- **Goal:** Add push-to-talk microphone capture and English transcription (after approving the audio/STT libraries' purpose, license, and size) so spoken commands fill and submit through the same orchestrator.
- **Files:** `quadris/voice/__init__.py`, `quadris/voice/stt.py`, `quadris/ui/main_window.py`.
- **Test I can do by hand:** Press the push-to-talk button, speak *"create a Python file"* or *"open Chrome"* in English, and verify your spoken words appear accurately and trigger the normal flow.
- **Status:** Not done

### Step 9: Spoken English text-to-speech (TTS) replies
- **Goal:** Speak Quadris's replies aloud using an approved TTS library, with a toggle in settings and a button to stop speaking mid-reply.
- **Files:** `quadris/voice/tts.py`, `quadris/ui/main_window.py`, `quadris/config.py`.
- **Test I can do by hand:** Send a typed or spoken command, hear the reply spoken clearly through your laptop speakers, and verify the mute/stop control works.
- **Status:** Not done

---

## Day 3 — Local Ollama Model & End-to-End Windows Testing

### Step 10: Local Ollama model adapter (pending device specs)
- **Goal:** Once Windows laptop specifications are provided and the Ollama model is confirmed, implement the Ollama adapter behind the replaceable model interface with strict tool-call parsing and safe fallback on malformed output.
- **Files:** `quadris/models/ollama_model.py`, `quadris/models/__init__.py`, `quadris/config.py`.
- **Test I can do by hand:** Switch the model setting from Mock to Ollama, ask a natural question and a tool command, and verify real responses and valid tool proposals return cleanly.
- **Status:** Not done

### Step 11: Model switching and error recovery polish
- **Goal:** Ensure switching between Mock and Ollama works cleanly from settings, handle unreachable Ollama or mic errors with clear readable messages, and keep voice/UI responsive.
- **Files:** `quadris/ui/main_window.py`, `quadris/ui/dialogs.py`, `quadris/orchestrator.py`.
- **Test I can do by hand:** Stop Ollama temporarily and send a command to confirm Quadris shows a clear error instead of crashing; restart Ollama and switch back and forth with Mock in settings.
- **Status:** Not done

### Step 12: End-to-end Windows acceptance test
- **Goal:** Verify the complete v1 checklist on your Windows laptop using both typed chat and push-to-talk English voice across all v1 tools and safety checks.
- **Files:** `PLAN.md` (status updates) and any small fixes discovered during testing.
- **Test I can do by hand:** Run through every v1 scenario on Windows: typed chat, push-to-talk voice, spoken reply, open apps, create folder, find files, web search, *"open VS Code and create a Python file"*, deny a sensitive action, check action log, and edit settings.
- **Status:** Not done
