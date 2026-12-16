# AGENTS.md — Working Rules for Quadris

**Mandatory first step:** Read both `AGENTS.md` and `PROJECT.md` before every task.

---

## Coding & Collaboration Rules

1. **One step at a time, then stop.**
   - Complete only the current planned step, report the result, and wait before moving to the next step.

2. **Before coding, list the files you will change and why.**
   - State every file to be created or modified and its exact purpose before making edits.

3. **Give complete code, never "rest stays the same".**
   - Always provide or write full, self-contained file contents without omitting sections or using placeholders.

4. **Never claim something works unless you ran it.**
   - Show the real command/test output you observed and explicitly state what remains untested (for example, Windows-only behavior not run on Linux).

5. **Check official documentation before using a library. Never invent functions.**
   - Verify exact APIs, classes, and parameters against official docs or installed package references before using them.

6. **Do not add a library without telling me its purpose, license and size.**
   - Before introducing any third-party dependency, explain what it does, its open-source license, and its approximate install size.

7. **Do not rewrite working code without a reason.**
   - Make minimal, targeted changes and preserve existing working logic unless there is a clear bug or requirement change.

8. **No API keys or personal paths in code.**
   - Never hardcode secrets, tokens, API keys, usernames, or machine-specific personal paths; load them from environment variables or user settings.

9. **Type hints, clear names, short functions, readable errors.**
   - Use Python type hints consistently, name symbols clearly, keep functions small and focused, and surface human-readable error messages.

10. **Commit and push every change to GitHub.**
    - Commit every completed step and file change, and push it to `origin` (`main`) so GitHub stays updated.

---

## Project Safety Reminders (from `PROJECT.md`)

- Never give the AI model a terminal or shell execution tool.
- Every tool call must pass explicit validation and confirmation policies in Python code.
- Keep the AI model behind the replaceable model adapter interface (`Mock` -> `Ollama` -> `Cloud`).
