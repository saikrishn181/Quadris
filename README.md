# Quadris

**A personal Android & Web AI assistant that listens, remembers, sees your screen, and performs real permission-checked actions — powered by a Dual-Key Multi-Model NVIDIA Nemotron Router and Supabase cloud memory.**

---

## 1. The Idea & Vision

Most AI assistants are trapped inside a chat box: you type a prompt, they return a paragraph of text, and **you** still have to open apps, tap buttons, and copy-paste everything yourself.

**Quadris** bridges the gap between *talking* and *doing*:
- Speak or type naturally in **English, Telugu, Hindi, Tenglish, Hinglish, or mixed trilingual speech**.
- Quadris understands your goal, selects the best AI model for the job automatically, **sees the open screen** when permitted, and performs real device actions on Android using a smooth visible cursor — while enforcing **strict safety, privacy, and user-consent rules**.
- If a device (such as a restricted **Android Smart Board** during a demo or classroom presentation) blocks Accessibility Service, Quadris seamlessly runs in **Limited Mode** and automatically upgrades itself to **Unlimited Mode** the moment permissions are granted later.

---

## 2. Core Features

### Dual-Key Multi-Model Nemotron Router
Instead of locking the app to one single AI model, Quadris splits intelligence across **two isolated NVIDIA API keys**:
- **API Key 1 — Router Brain (`QUADRIS_ROUTER_API_KEY` + `QUADRIS_ROUTER_MODEL`):**
  - Strictly analyzes the user's request and assigns the best worker model ID from the approved pool.
  - Never executes or answers the user's task directly.
  - Rejects hallucinated/unknown model names and upgrades to a vision model whenever an image/screenshot is attached.
- **API Key 2 — Worker Brain (`QUADRIS_WORKER_API_KEY`):**
  - Dynamically executes tasks using a multi-model pool of **NVIDIA Nemotron** models with automatic fallback:
    - `nvidia/nemotron-3.5-super-vl-120b-a12b` — Multimodal vision, screenshots, icons, charts, and tool calling.
    - `nvidia/nemotron-3.5-lightning-30b-a3b` — Fast everyday chat, translations, and lightweight commands.
    - `nvidia/nemotron-3-ultra-550b-a55b` — Deep reasoning, coding, and complex planning fallback.
  - Override or extend the pool anytime using `QUADRIS_WORKER_MODELS` (comma-separated list).

### The Book of Quadris (`QUADRIS_BOOK.md`)
Quadris reads a structured 5-chapter identity and capabilities manual (**Who You Are**, **Dual-Brain Architecture**, **What You Can Do**, **What You Cannot Do & Safety Regulations**, and **How You Should Think & Respond**) so the model always knows its exact identity, platform capabilities, and live **Limited vs Unlimited Mode** state.

### Dynamic Limited Mode ↔ Unlimited Mode
- On first launch, a single **one-time all-permissions gate** requests:
  - **Microphone & Voice** (`RECORD_AUDIO`)
  - **Notifications & Alerts** (`POST_NOTIFICATIONS` on Android 13+)
  - **Display Over Other Apps** (`SYSTEM_ALERT_WINDOW`)
  - **See Screen, Screenshots & Cursor** (`AccessibilityService`)
  - **Installed Apps Access** (`QUERY_ALL_PACKAGES`)
- If an Android Smart Board or MDM policy blocks Accessibility, tap **`Continue (Limited Mode)`** — chat, memory, voice, Telugu-only STT, Gmail drafts, notes, and direct native app launching continue working.
- As soon as all permissions are granted later in Android Settings, `MainActivity.onResume()` automatically upgrades Quadris to **Unlimited Mode**, notifies the user, and informs the AI model on every turn.

### Android Cursor Accessibility & Manual App Launching
- When Accessibility is enabled, saying **"Open YouTube"** or **"Open Spotify"** opens the app **manually like a human**:
  1. Goes Home (`GLOBAL_ACTION_HOME`).
  2. Scans Home screen pages (up to 3 pages).
  3. Opens the App Drawer (uses the launcher's `"Search apps"` box with human-paced typing when available, or scrolls drawer pages).
  4. Moves the visible animated cursor smoothly and taps the real app icon.
  5. Verifies the foreground package actually changed.
- When Accessibility is unavailable (Limited Mode on Smart Boards), gracefully falls back to direct native package launch (`getLaunchIntentForPackage`).
- **Strict No-Browser Rule:** Never opens `http://` or `https://` browser pages unless the user explicitly requested a browser, website, URL, or web search (otherwise asks explicit confirmation first).

### Automatic Screen Vision & Privacy-Guarded Screenshots
- No extra clutter button in the `⋮` menu — screen reading works automatically when needed.
- Always inspects the app window **underneath** the floating bar (`getTargetApplicationRoot()`, skipping `com.quadris.app`).
- On Android 11+, captures RAM-only JPEG screenshots (`AccessibilityService.takeScreenshot()`) for sparse/canvas screens, failed steps, and direct screen questions (`"What is on my screen?"`, `"read my screen"`, `"screen lo em undi"`, `"mera screen dekho"`).
- **Privacy Guard:** Screenshots are automatically skipped whenever a password field is visible on screen, and secrets/API keys/passwords are redacted before analysis.

### Floating Bottom Bar & Shared Persistent Chat History
- Consistent floating bottom bar outside the app with wake word (**`"Quadris"` / `"Qadris"`**), resize/move/hide/settings controls, and **5-second silence auto-send pause**.
- **Auto-Minimize During Tasks:** When executing a task, the floating bar minimizes to its collapsed pill so the cursor has an unobstructed view, temporarily reappears only if you must tap **Allow / Cancel**, and expands back when the task finishes.
- **One Shared Conversation:** Every prompt and reply sent from the outside floating bar is persisted (`SharedPreferences`) and automatically merged into the main Quadris app when reopened — then synced to **Supabase**.

### Supabase Cloud Storage & Cross-Chat Memory
- Stores all chat sessions, cross-chat memory facts (e.g., contacts, phone numbers, preferences), routines, and reminders in **Supabase** (`public.quadris_sync_state`).
- **Full Cross-Chat Recall:** Opening a **New Chat** automatically supplies summaries of up to **12 previous chats × 8 messages** plus saved memory facts so Quadris remembers what you told it earlier.
- **Anti-Hallucination Guard:** Never invents or types unverified phone numbers or email addresses missing from the prompt or Saved User Memory.

### Multilingual Voice & Productivity
- Supports **English, Telugu, Hindi, Tenglish, Hinglish, and mixed speech**.
- Setting Speech Language to **Telugu (`te-IN`)** adds `EXTRA_ONLY_RETURN_LANGUAGE_PREFERENCE` so Android transcribes strictly in **Telugu script (`తెలుగు`) only**, and Quadris responds in Telugu script only.
- Includes **ask-details-first Gmail drafting**, quick **Notes**, **Today's Daily Brief**, **Routines & Reminders**, **Macro Recording**, **Clipboard Explain**, and **live voice interrupts** (`stop`, `wait`, `aagu`, `ruko`).

---

## 3. Architecture Diagram

```mermaid
flowchart TD
    User["User (Voice / Text)"] --> UI["Quadris App (WebView / PWA)"]
    User --> Bar["Floating Bottom Bar (QuadrisOverlayService.kt)"]
    Bar --> Shared["Shared Chat History + Memory (AndroidDeviceControl.kt)"]
    Shared --> UI
    UI --> Vercel["Vercel Serverless API (api/call.py)"]
    Bar --> Vercel
    Vercel --> Book["Book of Quadris + Mode (Unlimited / Limited)"]
    Vercel --> Router["API Key 1: Router Brain (core/model_router.py)"]
    Router --> Pool["API Key 2: NVIDIA Nemotron Pool"]
    Pool --> VL["nemotron-3.5-super-vl-120b-a12b (Vision + Tools)"]
    Pool --> Fast["nemotron-3.5-lightning-30b-a3b (Fast Chat)"]
    Pool --> Reason["nemotron-3-ultra-550b-a55b (Deep Reasoning)"]
    Vercel --> Supa["Supabase PostgREST (quadris_sync_state)"]
    Bar --> Acc["QuadrisAccessibilityService.kt (Cursor, Screen, Typing)"]
```

---

## 4. Tech Stack

| Layer | Technology |
| --- | --- |
| **Android App** | Kotlin, Android SDK, WebView, `AccessibilityService`, `SpeechRecognizer`, `TextToSpeech`, Foreground Overlay Service |
| **Frontend UI** | HTML5, CSS3, Vanilla JavaScript (monochrome minimal UI, zero external JS frameworks, zero third-party bundles) |
| **Backend / API** | Python 3 (standard library only), Vercel Serverless Functions (`api/call.py`, `api/ping.py`, `api/download.py`) |
| **AI Models** | NVIDIA NIM (`integrate.api.nvidia.com/v1`) — Dual-Key Router + Multi-Model Nemotron Pool (plus replaceable `Mock` & `Ollama` adapters) |
| **Cloud Storage** | Supabase PostgREST (`quadris_sync_state`, RLS enabled) |
| **CI/CD & Builds** | GitHub Actions (`android-apk.yml` publishing `Quadris-latest.apk` to Releases), Vercel auto-deploy |

---

## 5. Repository Structure

```text
Quadris/
├── QUADRIS_BOOK.md               # 5-chapter identity, capabilities, and safety manual
├── PROJECT.md                    # Core project specification
├── AGENTS.md                     # Working rules and safety constraints
├── vercel.json                   # Vercel routing (/download -> download.html) & Python functions
├── api/
│   ├── call.py                   # Serverless RPC (chat, router, vision, mobile steps, Supabase sync)
│   ├── ping.py                   # Health & dual-key/Supabase discovery endpoint
│   └── download.py               # Redirects directly to newest Quadris-latest.apk release
├── config/
│   └── settings.py               # Central Settings, .env loading, dual-key env helpers
├── core/
│   ├── ai_connector.py           # Replaceable AIConnector (Mock, Ollama, Cloud)
│   ├── model_router.py           # API Key 1 Router + API Key 2 Nemotron Pool fallback
│   ├── quadris_knowledge.py      # Book of Quadris loader, identity brief, retry helpers
│   ├── brain.py                  # Prompt assembly, memory injection, tool loop
│   ├── memory.py                 # Fact/phone extraction & anti-hallucination guards
│   ├── explain.py                # Screen/clipboard explain triggers & secret redaction
│   ├── email_draft.py            # Ask-details-first Gmail composer
│   ├── daily_brief.py            # Today's brief generator
│   ├── macro_recorder.py         # Teach-by-demonstration routine recorder
│   └── routines.py               # Saved routines & reminders helpers
├── database/
│   ├── database.py               # Local SQLite storage
│   └── supabase_sync.py          # Zero-dependency Supabase PostgREST sync & merge
├── safety/
│   ├── permissions.py            # Password verification & safety rules
│   └── action_log.py             # Structured tool audit log
├── interface/web/
│   ├── index.html                # Minimal monochrome chat app + one-time permissions gate
│   ├── download.html             # Clean Android APK download page (no clutter)
│   ├── app.js                    # Bridges, session store, shared bar sync, mode tracking
│   ├── styles.css                # Monochrome responsive styling
│   ├── icon.svg                  # App icon
│   └── manifest.webmanifest      # PWA manifest
├── android/
│   └── app/src/main/java/com/quadris/app/
│       ├── MainActivity.kt               # WebView host, one-time permissions, JS bridges
│       ├── QuadrisOverlayService.kt      # Floating bottom bar, wake word, auto-minimize, chat
│       ├── QuadrisAccessibilityService.kt # Visible cursor, app launcher, screen reading, typing
│       └── AndroidDeviceControl.kt       # Shared chat history, mode prefs, app/intent helpers
└── tests/                        # Unit test suite (145+ automated tests)
```

---

## 6. Environment Variables (Vercel / Local `.env`)

Never commit raw API keys to Git. Configure these in **Vercel -> Settings -> Environment Variables (Production)** and/or in a local gitignored `.env`:

| Variable | Type | Purpose |
| --- | --- | --- |
| `QUADRIS_ROUTER_API_KEY` | **Secret** | **API Key 1** — NVIDIA key for the Router model |
| `QUADRIS_ROUTER_MODEL` | **Config** | Router model ID (e.g. `nvidia/nemotron-3.5-super-vl-120b-a12b`) |
| `QUADRIS_WORKER_API_KEY` | **Secret** | **API Key 2** — NVIDIA key for the multi-model Nemotron worker pool |
| `QUADRIS_WORKER_MODELS` | **Config** *(optional)* | Comma-separated worker model pool override |
| `SUPABASE_URL` | **Config** | Your Supabase Project URL (`https://<project>.supabase.co`) |
| `SUPABASE_ANON_KEY` | **Secret** | Your Supabase `sb_secret_...` / `service_role` key (server-side only) |

---

## 7. Supabase Database Setup

In **Supabase -> SQL Editor**, run:

```sql
create table if not exists public.quadris_sync_state (
  sync_id text primary key,
  sessions_json jsonb not null default '[]'::jsonb,
  memory_facts_json jsonb not null default '[]'::jsonb,
  routines_json jsonb not null default '[]'::jsonb,
  reminders_json jsonb not null default '[]'::jsonb,
  updated_at text not null default ''
);
```

Keep **Enable Data API**, **Grant API access to new tables automatically**, and **Enable RLS on new tables automatically** turned **ON**.

---

## 8. Download, Install & Verify

1. Verify your Vercel deployment at `<your-vercel-url>/api/ping`:
   - `"router_key_configured": true`
   - `"worker_key_configured": true`
   - `"supabase_configured": true`
   - `"worker_pool_count": 3`
2. Open `<your-vercel-url>/download` on Android (works in Guest mode too) and install **`Quadris-latest.apk`**.
3. Unlock Quadris with your access password.
4. Complete the one-time permissions gate (or tap **`Continue (Limited Mode)`** on restricted Android Smart Boards).
5. In **Menu -> Settings**, confirm your **Server URL** points to `<your-vercel-url>` and tap **Test Connection** + **Sync with Cloud**.

---

## 9. Running Automated Tests

```bash
python3 -m unittest discover -s tests -q
node --check interface/web/app.js
```

---

## 10. Security & Safety Principles

- **No raw terminal or shell tool** is ever exposed to the AI model.
- **No hardcoded API keys, tokens, or personal paths** in source code.
- **Password fields are strictly protected** (never read, typed into, or captured in screenshots).
- **No silent browser launches** without explicit user permission.
- **Secret redaction** strips API keys, passwords, and tokens before screen/clipboard explanation or Supabase sync.
- **Binary audio is never uploaded** to Supabase.
