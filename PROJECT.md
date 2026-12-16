# Quadris — Project Specification

## 1. What Quadris Is
Quadris is a personal AI desktop assistant for **Windows**, written in **Python**.
It is a desktop application, not only a chatbot: the user types or speaks a command, Quadris understands it, replies in text and voice, and performs permitted tasks on the laptop.

---

## 2. Core Rules

### Main Rule: Replaceable AI Model
- The AI model is a replaceable part behind one unified interface.
- Quadris must work with:
  1. A **Mock model** first (for immediate building and testing without hardware dependencies).
  2. A **local Ollama model** next (to be selected after Windows laptop specifications are provided and confirmed).
  3. An **optional cloud API model** later.

### Safety Rule: No Terminal, Approved Tools Only
- The AI model **never** runs terminal or shell commands.
- The model can only ask to call pre-approved, structured tools.
- Quadris Python code validates every tool request against rules (allowed folders, approved apps, valid arguments) and asks the user for confirmation before anything sensitive.

### Product Quality Rule (v1)
- Simple, clean UI.
- Version 1 is a real working prototype on the device—not a fake UI demo. Even with the Mock model first, the app must perform real permitted device actions (such as opening apps, creating folders/files, and handling tasks like *"open VS Code and create a Python file"*).

---

## 3. First Version (3 Days — v1 Scope)

### Included in v1
- **Simple, clean UI:** Minimal desktop window for chat, push-to-talk voice, confirmation prompts, settings, and action log.
- **Typed chat:** Send natural text commands and view replies.
- **Replaceable model backend:** Mock model working immediately; Ollama adapter ready once laptop specs are confirmed.
- **Push-to-talk English voice input:** Hold/press a control to speak a command in English.
- **Spoken English replies:** Read assistant responses aloud alongside text output.
- **Approved device tools:**
  - **Open apps:** Open permitted applications (e.g., Chrome, VS Code, Notepad), with optional target file/folder arguments.
  - **Create file:** Create files inside permitted folders (e.g., creating a Python file).
  - **Create folder:** Create folders inside permitted folders.
  - **Find files:** Search for files inside permitted folders.
  - **Web search:** Perform a web search from a command.
- **Chained v1 tasks:** Support simple sequential requests made of approved tools (for example: *"open VS Code and create a Python file"*).
- **Confirmations:** Prompt the user before executing sensitive or state-changing actions.
- **Action log:** Record requested tools, user approval/denial, and execution results.
- **Settings:** Configure model selection, allowed folders, approved apps, and voice preferences.

### Not Fixed Yet (Pending Laptop Specs)
- Windows laptop specifications (Windows 10/11, CPU, RAM, GPU/VRAM, Python version, Ollama setup).
- Exact local Ollama model selection (will be decided after device specifications are shared).

---

## 4. Later Vision (After v1 — Not Now)

1. **Multilingual & mixed speech:** Telugu, Hindi, and code-switched speech (such as *"Chrome open cheyyi"*) for both input and spoken replies.
2. **Wake word:** Hands-free voice activation.
3. **Long-term memory & conversation history:** Persistent recall across sessions.
4. **Mouse and keyboard control:** Direct GUI input automation with strict safety controls.
5. **Browser tasks:** Deeper in-browser navigation and task automation beyond basic web search.
6. **Webcam awareness:** Face detection and visible expression awareness.
7. **Controlled multi-step tasks:** Larger planned workflows with checkpoints and pause/abort controls.
8. **Cloud API model:** Optional cloud LLM backend plugged into the replaceable model interface.
