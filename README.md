# Quadris

Personal AI desktop assistant for Windows, written in Python.

See [PROJECT.md](PROJECT.md) for product scope and [AGENTS.md](AGENTS.md) for engineering rules.

## v1 Structure

- `main.py` — Application entry point
- `config/settings.py` — Centralized application settings
- `core/` — Replaceable AI backends (`ai_connector.py`), conversation/tool loop (`brain.py`), approved tools (`tools.py`)
- `safety/` — Validation & confirmation rules (`permissions.py`), action records (`action_log.py`)
- `computer/` — Approved OS actions: apps (`apps.py`), files/folders (`files.py`), web search (`web.py`)
- `voice/` — Push-to-talk mic (`recorder.py`), English STT (`speech_to_text.py`)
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

## Deploy as Web & Mobile App on Vercel

1. Push this repository to GitHub and import it in Vercel (Framework Preset: `Other`, Output Directory: `interface/web` from `vercel.json`).
2. Add Environment Variables in Vercel Project Settings:
   - `QUADRIS_CLOUD_API_KEY` = your NVIDIA (`nvapi-...`) or Gemini API key
   - `QUADRIS_CLOUD_MODEL` = `nvidia/nemotron-3.5-lightning-30b-a3b`
3. Open the deployed Vercel URL on your phone and tap **Add to Home Screen** to install the PWA. Note: mobile browsers allow checking browser hardware/permissions (microphone, audio devices, network) and opening registered mobile app links (`tel:`, `sms:`, `whatsapp`, `youtube`, etc.) plus custom links saved in Settings.

## Download & Install Native Android APK

The `android/` folder contains the native Android WebView wrapper with `PackageManager` app scanning and native email/note intents, along with the ready-to-use GitHub Actions workflow template in `android/ci-android-apk.yml`:

1. On GitHub, create `.github/workflows/android-apk.yml` (via **Add file -> Create new file** or **Actions -> set up a workflow yourself**) and paste the contents of `android/ci-android-apk.yml`.
2. Open your GitHub repository -> **Actions** -> **Build Android APK**.
3. Click the latest workflow run on `main` (or click **Run workflow** to trigger a fresh build).
4. Under **Artifacts**, download **Quadris-debug-apk** (zip) and extract `app-debug.apk`.
5. Transfer `app-debug.apk` to your Android phone, enable **Install unknown apps** when prompted, and install **Quadris**.
6. Open Quadris, unlock it with your access password, and click **Allow & Check** when asked so Quadris scans your installed Android apps.
7. To keep the floating bottom search/voice bar active over other apps and enable visible cursor device control:
   - Open **Settings -> Mobile Apps & Detected Devices** inside Quadris.
   - Tap **Allow Overlay** and turn on **Display over other apps** for Quadris.
   - Tap **Cursor Accessibility** and enable **Quadris Cursor Control**. *(On Android 13+, first open Android **Settings -> Apps -> Quadris -> 3-dots menu -> Allow restricted settings**.)*
   - Tap **Start Bottom Bar** to pin the floating Quadris bar at the bottom of your screen everywhere.
8. To enable Cloud AI inside the Android app and floating bar, paste your Vercel URL into **Android Cloud Server URL** and click **Save**.
9. To build locally instead of GitHub Actions, open the `android/` directory in Android Studio and run **Build -> Build Bundle(s) / APK(s) -> Build APK(s)**.
