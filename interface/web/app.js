(() => {
  "use strict";

  const authGate = document.getElementById("auth-gate");
  const authForm = document.getElementById("auth-form");
  const authPasswordInput = document.getElementById("auth-password-input");
  const authError = document.getElementById("auth-error");
  const appShell = document.getElementById("app-shell");

  const modelPill = document.getElementById("model-pill");
  const linkPill = document.getElementById("link-pill");
  const statusPill = document.getElementById("status-pill");
  const statusText = document.getElementById("status-text");
  const hudClock = document.getElementById("hud-clock");
  const reactorMini = document.getElementById("reactor-mini");
  const reactorHero = document.getElementById("reactor-hero");

  const saveHistoryToggle = document.getElementById("save-history-toggle");
  const logsToggleBtn = document.getElementById("logs-toggle-btn");
  const logsCloseBtn = document.getElementById("logs-close-btn");
  const logPanel = document.getElementById("log-panel");
  const viewHistoryBtn = document.getElementById("view-history-btn");
  const deleteHistoryBtn = document.getElementById("delete-history-btn");
  const settingsBtn = document.getElementById("settings-btn");
  const lockBtn = document.getElementById("lock-btn");

  const recordingBanner = document.getElementById("recording-banner");
  const cameraBanner = document.getElementById("camera-banner");
  const cameraOffBtn = document.getElementById("camera-off-btn");
  const chatStream = document.getElementById("chat-stream");
  const emptyState = document.getElementById("empty-state");
  const chatInput = document.getElementById("chat-input");
  const camBtn = document.getElementById("cam-btn");
  const micBtn = document.getElementById("mic-btn");
  const sendBtn = document.getElementById("send-btn");
  const stopBtn = document.getElementById("stop-btn");

  const actionLogList = document.getElementById("action-log-list");
  const logCount = document.getElementById("log-count");

  const confirmModal = document.getElementById("confirm-modal");
  const confirmMessage = document.getElementById("confirm-message");
  const confirmNoBtn = document.getElementById("confirm-no-btn");
  const confirmYesBtn = document.getElementById("confirm-yes-btn");

  const historyModal = document.getElementById("history-modal");
  const historyList = document.getElementById("history-list");
  const historyCloseBtn = document.getElementById("history-close-btn");

  const settingsModal = document.getElementById("settings-modal");
  const settingsForm = document.getElementById("settings-form");
  const settingsCloseBtn = document.getElementById("settings-close-btn");
  const settingsCancelBtn = document.getElementById("settings-cancel-btn");
  const testConnBtn = document.getElementById("test-conn-btn");
  const settingsStatus = document.getElementById("settings-status");

  const setProvider = document.getElementById("set-provider");
  const setOllamaModel = document.getElementById("set-ollama-model");
  const setAllowedFolders = document.getElementById("set-allowed-folders");
  const setAllowedApps = document.getElementById("set-allowed-apps");
  const setVoiceSpeed = document.getElementById("set-voice-speed");
  const voiceSpeedValue = document.getElementById("voice-speed-value");
  const setVoiceMuted = document.getElementById("set-voice-muted");
  const setSaveHistory = document.getElementById("set-save-history");

  let isBusy = false;
  let activeConfirmId = null;

  // Salted SHA-256 hash for browser preview lock screen (never stores plaintext password).
  const ACCESS_SALT = "quadris-v1-access-salt";
  const ACCESS_SHA256_HEX = "d4a2b1f9e3b3907d0e947893aad36e4132b2c279e03868fd7989ea08423453fa";
  const PREVIEW_STORAGE_KEY = "quadris_preview_state_v1";
  const PREVIEW_UNLOCK_KEY = "quadris_unlocked_v1";

  function updateClock() {
    if (!hudClock) return;
    hudClock.textContent = new Date().toTimeString().slice(0, 8);
  }
  updateClock();
  setInterval(updateClock, 1000);

  // Pure-JS SHA-256 so browser verification works over any http://localhost or LAN URL.
  function sha256Hex(ascii) {
    function rightRotate(value, amount) {
      return (value >>> amount) | (value << (32 - amount));
    }
    const maxWord = Math.pow(2, 32);
    const words = [];
    const asciiBitLength = ascii.length * 8;
    const hash = [];
    const k = [];
    let primeCounter = 0;
    const isComposite = {};
    for (let candidate = 2; primeCounter < 64; candidate += 1) {
      if (!isComposite[candidate]) {
        for (let i = 0; i < 313; i += candidate) isComposite[i] = candidate;
        hash[primeCounter] = (Math.pow(candidate, 0.5) * maxWord) | 0;
        k[primeCounter] = (Math.pow(candidate, 1 / 3) * maxWord) | 0;
        primeCounter += 1;
      }
    }
    let padded = ascii + "\x80";
    while ((padded.length % 64) - 56) padded += "\x00";
    for (let i = 0; i < padded.length; i += 1) {
      const j = padded.charCodeAt(i);
      words[i >> 2] |= j << (((3 - i) % 4) * 8);
    }
    words[words.length] = (asciiBitLength / maxWord) | 0;
    words[words.length] = asciiBitLength;

    for (let j = 0; j < words.length; ) {
      const w = words.slice(j, (j += 16));
      const oldHash = hash.slice(0);
      for (let i = 0; i < 64; i += 1) {
        const w15 = w[i - 15];
        const w2 = w[i - 2];
        const a = hash[0];
        const e = hash[4];
        const temp1 =
          hash[7] +
          (rightRotate(e, 6) ^ rightRotate(e, 11) ^ rightRotate(e, 25)) +
          ((e & hash[5]) ^ (~e & hash[6])) +
          k[i] +
          (w[i] =
            i < 16
              ? w[i]
              : (w[i - 16] +
                  (rightRotate(w15, 7) ^ rightRotate(w15, 18) ^ (w15 >>> 3)) +
                  w[i - 7] +
                  (rightRotate(w2, 17) ^ rightRotate(w2, 19) ^ (w2 >>> 10))) |
                0);
        const temp2 =
          (rightRotate(a, 2) ^ rightRotate(a, 13) ^ rightRotate(a, 22)) +
          ((a & hash[1]) ^ (a & hash[2]) ^ (hash[1] & hash[2]));
        hash.unshift((temp1 + temp2) | 0);
        hash[4] = (hash[4] + temp1) | 0;
        hash.pop();
      }
      for (let i = 0; i < 8; i += 1) hash[i] = (hash[i] + oldHash[i]) | 0;
    }

    let result = "";
    for (let i = 0; i < 8; i += 1) {
      for (let j = 3; j + 1; j -= 1) {
        const b = (hash[i] >> (j * 8)) & 255;
        result += (b < 16 ? "0" : "") + b.toString(16);
      }
    }
    return result;
  }

  function createPreviewBridge() {
    const defaults = {
      settings: {
        ai_provider: "mock",
        ollama_model: "",
        allowed_folders: ["~/Desktop", "~/Documents", "~/Downloads"],
        allowed_apps_text: "Notepad=notepad.exe\nCalculator=calc.exe\nChrome=chrome.exe",
        voice_speed: 185,
        voice_muted: false,
        save_history_enabled: true,
      },
      history: [],
      actionLog: [],
    };

    function loadStored() {
      try {
        const raw = localStorage.getItem(PREVIEW_STORAGE_KEY);
        if (!raw) return structuredClone(defaults);
        const parsed = JSON.parse(raw);
        return {
          settings: { ...defaults.settings, ...(parsed.settings || {}) },
          history: Array.isArray(parsed.history) ? parsed.history : [],
          actionLog: Array.isArray(parsed.actionLog) ? parsed.actionLog : [],
        };
      } catch (_) {
        return structuredClone(defaults);
      }
    }

    const state = loadStored();
    state.unlocked = localStorage.getItem(PREVIEW_UNLOCK_KEY) === "true";
    state.recording = false;
    state.cameraActive = false;
    state.confirmCounter = 0;
    state.pendingConfirms = new Map();
    state.timers = [];

    function persist() {
      try {
        localStorage.setItem(
          PREVIEW_STORAGE_KEY,
          JSON.stringify({
            settings: state.settings,
            history: state.history,
            actionLog: state.actionLog,
          })
        );
      } catch (_) {}
    }

    function modelLabel() {
      if (state.settings.ai_provider === "ollama") {
        return "MODEL: ollama (" + (state.settings.ollama_model || "not set") + ")";
      }
      return "MODEL: " + state.settings.ai_provider;
    }

    function pushLog(tool, status, result) {
      state.actionLog.push({
        timestamp: new Date().toISOString(),
        tool,
        status,
        result,
      });
      persist();
      window.quadrisOnEvent({ type: "action_log", entries: state.actionLog });
    }

    function askConfirm(summary) {
      return new Promise((resolve) => {
        state.confirmCounter += 1;
        const id = state.confirmCounter;
        state.pendingConfirms.set(id, resolve);
        window.quadrisOnEvent({ type: "confirm_request", confirm_id: id, summary });
      });
    }

    return {
      async get_initial_state() {
        return {
          unlocked: state.unlocked,
          model_label: modelLabel(),
          status: "Ready",
          save_history_enabled: state.settings.save_history_enabled,
          camera_active: false,
          action_log: state.unlocked ? state.actionLog : [],
        };
      },
      async unlock_app(password) {
        const digest = sha256Hex(ACCESS_SALT + ":" + String(password || ""));
        if (digest !== ACCESS_SHA256_HEX) {
          return { ok: false, message: "Incorrect access password." };
        }
        state.unlocked = true;
        try {
          localStorage.setItem(PREVIEW_UNLOCK_KEY, "true");
        } catch (_) {}
        window.quadrisOnEvent({ type: "auth", unlocked: true });
        window.quadrisOnEvent({ type: "action_log", entries: state.actionLog });
        return { ok: true, unlocked: true };
      },
      async lock_app() {
        state.unlocked = false;
        try {
          localStorage.removeItem(PREVIEW_UNLOCK_KEY);
        } catch (_) {}
        window.quadrisOnEvent({ type: "auth", unlocked: false });
        return { ok: true, unlocked: false };
      },
      async resolve_confirmation(confirmId, approved) {
        const resolver = state.pendingConfirms.get(confirmId);
        if (resolver) {
          state.pendingConfirms.delete(confirmId);
          resolver(Boolean(approved));
        }
        return { ok: true };
      },
      async send_message(text) {
        if (!state.unlocked) return { ok: false, error: "Locked. Enter access password first." };
        if (state.settings.save_history_enabled) {
          state.history.push({ timestamp: new Date().toISOString(), role: "user", content: text });
          persist();
        }
        const previewSites = {
          google: "https://www.google.com",
          youtube: "https://www.youtube.com",
          github: "https://github.com",
          gmail: "https://mail.google.com",
          wikipedia: "https://www.wikipedia.org",
          chatgpt: "https://chat.openai.com",
          whatsapp: "https://web.whatsapp.com",
          reddit: "https://www.reddit.com",
          linkedin: "https://www.linkedin.com",
          stackoverflow: "https://stackoverflow.com",
          "stack overflow": "https://stackoverflow.com",
          x: "https://x.com",
          twitter: "https://x.com",
          maps: "https://maps.google.com",
          "google maps": "https://maps.google.com",
          drive: "https://drive.google.com",
          "google drive": "https://drive.google.com",
          docs: "https://docs.google.com",
          "google docs": "https://docs.google.com",
          amazon: "https://www.amazon.in",
          netflix: "https://www.netflix.com",
          spotify: "https://open.spotify.com",
          instagram: "https://www.instagram.com",
        };
        const appAliases = {
          calc: "calculator",
          "ms calculator": "calculator",
          "google chrome": "chrome",
          browser: "chrome",
          vscode: "vs code",
          "visual studio code": "vs code",
        };

        function stripPolite(raw) {
          let s = String(raw || "").trim();
          const re = /^(?:hey\s+quadris|ok(?:ay)?\s+quadris|quadris|please|can\s+you|could\s+you|would\s+you|will\s+you|kindly|go\s+ahead\s+and)\b[\s,:-]*/i;
          while (s) {
            const next = s.replace(re, "").trim();
            if (next === s) break;
            s = next;
          }
          return s.replace(/(?:\s+(?:please|for\s+me))+[.!?]*$/i, "").trim();
        }

        function matchPreviewApp(target) {
          const rawLower = target.trim().replace(/^["']|["']$/g, "").replace(/\s+app$/i, "").toLowerCase();
          const lookup = appAliases[rawLower] || rawLower;
          const lines = String(state.settings.allowed_apps_text || "").split(/\r?\n/);
          for (const line of lines) {
            const idx = line.indexOf("=");
            if (idx <= 0) continue;
            const appName = line.slice(0, idx).trim();
            if (appName.toLowerCase() === lookup) return appName;
          }
          return null;
        }

        function matchPreviewWebsite(target) {
          let s = target.trim().replace(/^["']|["']$/g, "");
          s = s.replace(/^the\s+/i, "").replace(/\s+(?:website|site|page)$/i, "").trim();
          if (!s) return null;
          const lower = s.toLowerCase();
          if (previewSites[lower]) return previewSites[lower];
          if (/^https?:\/\/\S+$/i.test(s)) return s;
          if (/^[a-z0-9-]+(?:\.[a-z0-9-]+)+(?::\d{1,5})?(?:\/\S*)?$/i.test(s)) {
            const tld = s.split("/")[0].split(":")[0].split(".").pop().toLowerCase();
            if (/^(exe|bat|cmd|ps1|msi|vbs|lnk|url|py|txt|sh)$/.test(tld)) return null;
            return "https://" + s;
          }
          return null;
        }

        const timer = setTimeout(async () => {
          const cleaned = stripPolite(text);
          const lower = cleaned.toLowerCase();
          let reply =
            "Offline command not recognized. Try: 'open youtube', 'open github.com', 'open notepad', 'open calculator', 'search python 3.12', 'search files notes', or 'create folder Documents/QuadrisDemo'.";

          const visitMatch = cleaned.match(/^(?:go\s+to|visit|browse(?:\s+to)?)\s+(.+?)[.!?]*$/i);
          const openMatch = cleaned.match(/^(?:open|launch|start)(?:\s+up)?\s+(.+?)[.!?]*$/i);
          const webMatch = cleaned.match(/^(?:web\s+search(?:\s+for)?|search\s+(?:the\s+web|online)(?:\s+for)?|google)\s+(.+?)[.!?]*$/i);
          const fileMatch = cleaned.match(/^(?:search\s+files(?:\s+for)?|find\s+files?(?:\s+named)?)\s+(.+?)[.!?]*$/i);
          const folderMatch = cleaned.match(/^(?:create|make)(?:\s+a)?\s+(?:folder|directory)(?:\s+at|\s+named)?\s+(.+?)[.!?]*$/i);

          if (visitMatch && matchPreviewWebsite(visitMatch[1])) {
            const url = matchPreviewWebsite(visitMatch[1]);
            window.open(url, "_blank", "noopener,noreferrer");
            pushLog("open_website", "ok", "Opened website " + url);
            reply = "Opened website " + url + ".";
          } else if (openMatch) {
            const target = openMatch[1].trim();
            const appName = matchPreviewApp(target);
            const siteUrl = appName ? null : matchPreviewWebsite(target);
            if (appName) {
              pushLog("open_application", "ok", "Preview verified allowed app: " + appName + " (launches on Windows desktop).");
              reply = appName + " command verified (local desktop apps launch when running python main.py on Windows).";
            } else if (siteUrl) {
              window.open(siteUrl, "_blank", "noopener,noreferrer");
              pushLog("open_website", "ok", "Opened website " + siteUrl);
              reply = "Opened website " + siteUrl + ".";
            } else {
              pushLog("open_application", "blocked", "Blocked unapproved target: " + target);
              reply = "Blocked: '" + target + "' is not in allowed apps or a valid http/https website.";
            }
          } else if (webMatch) {
            const q = webMatch[1].trim();
            const url = "https://www.google.com/search?q=" + encodeURIComponent(q);
            window.open(url, "_blank", "noopener,noreferrer");
            pushLog("web_search", "ok", "Opened Google search for '" + q + "'.");
            reply = "Opened web search for '" + q + "'.";
          } else if (fileMatch) {
            pushLog("search_files", "ok", "Preview checked allowed folders (max 20 results).");
            reply = "File search checked inside allowed folders (disk scan runs in desktop mode).";
          } else if (folderMatch || lower.includes("create_folder")) {
            const folderPath = folderMatch ? folderMatch[1].trim() : "Documents/QuadrisDemo";
            const ok = await askConfirm("Allow Quadris to create folder?\n\nPath: " + folderPath);
            if (!ok) {
              pushLog("create_folder", "cancelled", "Cancelled by user.");
              reply = "Cancelled folder creation.";
            } else {
              pushLog("create_folder", "ok", "Confirmed folder action for " + folderPath);
              reply = "Folder creation confirmed for '" + folderPath + "' (writes to disk in desktop mode).";
            }
          }

          if (state.settings.save_history_enabled) {
            state.history.push({ timestamp: new Date().toISOString(), role: "assistant", content: reply });
            persist();
          }
          window.quadrisOnEvent({ type: "busy", busy: false });
          window.quadrisOnEvent({ type: "chat_message", sender: "Quadris", text: reply, is_error: false });
          window.quadrisOnEvent({ type: "status", status: "Ready" });
        }, 280);
        state.timers.push(timer);
        return { ok: true };
      },
      async toggle_microphone() {
        if (!state.unlocked) return { ok: false, error: "Locked." };
        state.recording = !state.recording;
        window.quadrisOnEvent({ type: "recording", active: state.recording });
        if (state.recording) {
          window.quadrisOnEvent({ type: "status", status: "Listening" });
        } else {
          window.quadrisOnEvent({ type: "status", status: "Thinking" });
          const timer = setTimeout(() => {
            window.quadrisOnEvent({ type: "stt_text", text: "open notepad" });
            window.quadrisOnEvent({ type: "status", status: "Ready" });
          }, 240);
          state.timers.push(timer);
        }
        return { ok: true, recording: state.recording };
      },
      async toggle_camera() {
        if (!state.unlocked) return { ok: false, error: "Locked." };
        if (state.cameraActive) {
          state.cameraActive = false;
          pushLog("webcam_off", "ok", "Turned camera off.");
          window.quadrisOnEvent({ type: "camera", active: false });
          return { ok: true, camera_active: false };
        }
        const ok = await askConfirm(
          "Allow Quadris to open your webcam to describe visible expressions only?\n\nNothing is recorded or saved."
        );
        if (!ok) {
          pushLog("describe_webcam_expression", "cancelled", "Camera permission denied.");
          window.quadrisOnEvent({ type: "camera", active: false });
          window.quadrisOnEvent({
            type: "chat_message",
            sender: "Quadris",
            text: "Camera stayed off.",
            is_error: false,
          });
          return { ok: false, camera_active: false };
        }
        state.cameraActive = true;
        pushLog("describe_webcam_expression", "ok", "Preview visible expression mode active.");
        window.quadrisOnEvent({ type: "camera", active: true });
        window.quadrisOnEvent({
          type: "chat_message",
          sender: "Quadris",
          text: "Camera active (preview mode — real OpenCV + MediaPipe runs in python main.py on Windows).",
          is_error: false,
        });
        return { ok: true, camera_active: true };
      },
      async stop_all() {
        for (const t of state.timers) clearTimeout(t);
        state.timers = [];
        for (const resolve of state.pendingConfirms.values()) resolve(false);
        state.pendingConfirms.clear();
        state.recording = false;
        state.cameraActive = false;
        window.quadrisOnEvent({ type: "recording", active: false });
        window.quadrisOnEvent({ type: "camera", active: false });
        window.quadrisOnEvent({ type: "confirm_close" });
        window.quadrisOnEvent({ type: "busy", busy: false });
        window.quadrisOnEvent({ type: "status", status: "Ready" });
        return { ok: true };
      },
      async set_save_history(enabled) {
        if (!state.unlocked) return { ok: false };
        state.settings.save_history_enabled = Boolean(enabled);
        persist();
        window.quadrisOnEvent({
          type: "state",
          model_label: modelLabel(),
          save_history_enabled: state.settings.save_history_enabled,
        });
        return { ok: true };
      },
      async get_saved_history() {
        return state.unlocked ? state.history : [];
      },
      async request_delete_history() {
        if (!state.unlocked) return { ok: false };
        const ok = await askConfirm("Delete all saved conversation history?");
        if (!ok) return { ok: false };
        const count = state.history.length;
        state.history = [];
        persist();
        window.quadrisOnEvent({
          type: "chat_message",
          sender: "Quadris",
          text: "Deleted " + count + " saved history message(s).",
          is_error: false,
        });
        return { ok: true };
      },
      async get_settings() {
        return { ...state.settings };
      },
      async test_connection(payload) {
        if (payload.ai_provider === "ollama" && !String(payload.ollama_model || "").trim()) {
          return { ok: false, message: "OLLAMA_MODEL is empty. Pick a model after checking laptop specs." };
        }
        if (payload.ai_provider === "mock") {
          return { ok: true, message: "Mock model connection is working." };
        }
        return { ok: true, message: "Preview checked settings for " + payload.ollama_model + "." };
      },
      async save_settings_form(payload) {
        if (!Array.isArray(payload.allowed_folders) || payload.allowed_folders.length === 0) {
          return { ok: false, message: "Enter at least one allowed folder." };
        }
        Object.assign(state.settings, payload);
        persist();
        window.quadrisOnEvent({
          type: "state",
          model_label: modelLabel(),
          save_history_enabled: state.settings.save_history_enabled,
        });
        return { ok: true };
      },
    };
  }

  const previewBridge = createPreviewBridge();

  function hasPyWebView() {
    return Boolean(window.pywebview && window.pywebview.api);
  }

  function api() {
    return hasPyWebView() ? window.pywebview.api : previewBridge;
  }

  function setAuthUnlocked(unlocked) {
    if (unlocked) {
      authGate.classList.add("hidden");
      appShell.classList.remove("app-locked");
      authError.textContent = "";
      authPasswordInput.value = "";
      chatInput.focus();
    } else {
      authGate.classList.remove("hidden");
      appShell.classList.add("app-locked");
      authPasswordInput.focus();
    }
  }

  function setStatus(status) {
    const normalized = String(status || "Ready").toLowerCase();
    statusText.textContent = status;
    statusPill.className = "status-pill status-" + normalized;
    if (reactorMini) reactorMini.className = "reactor-core reactor-" + normalized;
    if (reactorHero) reactorHero.className = "reactor-hero reactor-" + normalized;
  }

  function setBusy(busy) {
    isBusy = Boolean(busy);
    sendBtn.disabled = isBusy;
  }

  function appendMessage(sender, text, isError = false) {
    if (emptyState) {
      emptyState.classList.add("hidden");
    }
    const row = document.createElement("div");
    const roleClass = sender === "You" ? "user" : isError ? "assistant error" : "assistant";
    row.className = "msg-row " + roleClass;

    const label = document.createElement("div");
    label.className = "msg-sender";
    label.textContent = sender === "You" ? "OPERATOR" : "QUADRIS";

    const bubble = document.createElement("div");
    bubble.className = "msg-bubble";
    bubble.textContent = text;

    row.appendChild(label);
    row.appendChild(bubble);
    chatStream.appendChild(row);
    chatStream.scrollTop = chatStream.scrollHeight;
  }

  function renderActionLog(entries) {
    actionLogList.textContent = "";
    const items = Array.isArray(entries) ? entries : [];
    logCount.textContent = String(items.length);

    if (items.length === 0) {
      const empty = document.createElement("div");
      empty.className = "log-empty";
      empty.textContent = "No actions recorded yet.";
      actionLogList.appendChild(empty);
      return;
    }

    for (const entry of items.slice().reverse()) {
      const card = document.createElement("div");
      card.className = "log-card";

      const top = document.createElement("div");
      top.className = "log-card-top";

      const tool = document.createElement("span");
      tool.className = "log-tool";
      tool.textContent = entry.tool || "tool";

      const badge = document.createElement("span");
      const status = String(entry.status || "info").toLowerCase();
      badge.className = "log-badge log-" + status;
      badge.textContent = status;

      top.appendChild(tool);
      top.appendChild(badge);

      const detail = document.createElement("div");
      detail.className = "log-detail";
      detail.textContent = entry.result || "";

      const time = document.createElement("div");
      time.className = "log-time";
      time.textContent = String(entry.timestamp || "").slice(0, 19).replace("T", " ");

      card.appendChild(top);
      card.appendChild(detail);
      card.appendChild(time);
      actionLogList.appendChild(card);
    }
  }

  async function sendCurrentMessage() {
    if (isBusy) return;
    const text = chatInput.value.trim();
    if (!text) return;

    chatInput.value = "";
    appendMessage("You", text);
    setBusy(true);
    setStatus("Thinking");

    try {
      const result = await api().send_message(text);
      if (result && result.ok === false && result.error) {
        appendMessage("Quadris", result.error, true);
        setBusy(false);
        setStatus("Error");
      }
    } catch (err) {
      appendMessage("Quadris", "Could not send message: " + err, true);
      setBusy(false);
      setStatus("Error");
    }
  }

  function showConfirmModal(confirmId, summary) {
    activeConfirmId = confirmId;
    confirmMessage.textContent = summary;
    confirmModal.classList.remove("hidden");
    confirmNoBtn.focus();
  }

  async function resolveConfirm(approved) {
    const confirmId = activeConfirmId;
    activeConfirmId = null;
    confirmModal.classList.add("hidden");
    if (confirmId !== null) {
      await api().resolve_confirmation(confirmId, Boolean(approved));
    }
  }

  window.quadrisOnEvent = function (event) {
    if (!event || typeof event !== "object") return;
    switch (event.type) {
      case "auth":
        setAuthUnlocked(Boolean(event.unlocked));
        break;
      case "status":
        setStatus(event.status || "Ready");
        break;
      case "busy":
        setBusy(Boolean(event.busy));
        break;
      case "chat_message":
        appendMessage(event.sender || "Quadris", event.text || "", Boolean(event.is_error));
        break;
      case "action_log":
        renderActionLog(event.entries || []);
        break;
      case "recording":
        recordingBanner.classList.toggle("hidden", !event.active);
        micBtn.classList.toggle("recording", Boolean(event.active));
        micBtn.setAttribute("aria-pressed", String(Boolean(event.active)));
        break;
      case "camera":
        cameraBanner.classList.toggle("hidden", !event.active);
        camBtn.classList.toggle("active", Boolean(event.active));
        camBtn.setAttribute("aria-pressed", String(Boolean(event.active)));
        camBtn.textContent = event.active ? "Cam Off" : "Cam";
        break;
      case "stt_text": {
        const existing = chatInput.value.trim();
        const incoming = String(event.text || "").trim();
        chatInput.value = existing ? existing + " " + incoming : incoming;
        chatInput.focus();
        break;
      }
      case "confirm_request":
        showConfirmModal(event.confirm_id, event.summary || "Allow this action?");
        break;
      case "confirm_close":
        activeConfirmId = null;
        confirmModal.classList.add("hidden");
        break;
      case "state":
        if (event.model_label) modelPill.textContent = String(event.model_label).toUpperCase();
        if (typeof event.save_history_enabled === "boolean") {
          saveHistoryToggle.checked = event.save_history_enabled;
        }
        break;
      default:
        break;
    }
  };

  authForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const entered = authPasswordInput.value;
    const res = await api().unlock_app(entered);
    if (!res || !res.ok) {
      authError.textContent = (res && res.message) || "Incorrect access password.";
      authPasswordInput.select();
      return;
    }
    setAuthUnlocked(true);
  });

  lockBtn.addEventListener("click", async () => {
    await api().lock_app();
  });

  logsToggleBtn.addEventListener("click", () => {
    logPanel.classList.toggle("open");
  });

  logsCloseBtn.addEventListener("click", () => {
    logPanel.classList.remove("open");
  });

  sendBtn.addEventListener("click", sendCurrentMessage);
  chatInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendCurrentMessage();
    }
  });

  document.querySelectorAll(".chip-btn").forEach((chip) => {
    chip.addEventListener("click", () => {
      chatInput.value = chip.getAttribute("data-prompt") || "";
      sendCurrentMessage();
    });
  });

  micBtn.addEventListener("click", async () => {
    await api().toggle_microphone();
  });

  camBtn.addEventListener("click", async () => {
    await api().toggle_camera();
  });

  cameraOffBtn.addEventListener("click", async () => {
    await api().toggle_camera();
  });

  stopBtn.addEventListener("click", async () => {
    activeConfirmId = null;
    confirmModal.classList.add("hidden");
    await api().stop_all();
  });

  confirmNoBtn.addEventListener("click", () => resolveConfirm(false));
  confirmYesBtn.addEventListener("click", () => resolveConfirm(true));

  saveHistoryToggle.addEventListener("change", async () => {
    await api().set_save_history(saveHistoryToggle.checked);
  });

  viewHistoryBtn.addEventListener("click", async () => {
    const entries = await api().get_saved_history();
    historyList.textContent = "";
    if (!entries || entries.length === 0) {
      const empty = document.createElement("div");
      empty.className = "log-empty";
      empty.textContent = "No saved conversation history.";
      historyList.appendChild(empty);
    } else {
      for (const item of entries) {
        const card = document.createElement("div");
        card.className = "history-item";
        card.textContent = `[${String(item.timestamp || "").slice(0, 19).replace("T", " ")}] ${String(item.role || "").toUpperCase()}: ${item.content || ""}`;
        historyList.appendChild(card);
      }
    }
    historyModal.classList.remove("hidden");
  });

  historyCloseBtn.addEventListener("click", () => historyModal.classList.add("hidden"));

  deleteHistoryBtn.addEventListener("click", async () => {
    await api().request_delete_history();
  });

  function populateSettingsForm(data) {
    setProvider.value = data.ai_provider || "mock";
    setOllamaModel.value = data.ollama_model || "";
    setAllowedFolders.value = (data.allowed_folders || []).join("\n");
    setAllowedApps.value = data.allowed_apps_text || "";
    setVoiceSpeed.value = String(data.voice_speed || 185);
    voiceSpeedValue.textContent = String(data.voice_speed || 185);
    setVoiceMuted.checked = Boolean(data.voice_muted);
    setSaveHistory.checked = Boolean(data.save_history_enabled);
    settingsStatus.textContent = "";
  }

  setVoiceSpeed.addEventListener("input", () => {
    voiceSpeedValue.textContent = setVoiceSpeed.value;
  });

  settingsBtn.addEventListener("click", async () => {
    const data = await api().get_settings();
    if (data && data.ok === false) {
      appendMessage("Quadris", data.error || "Cannot open settings right now.", true);
      return;
    }
    populateSettingsForm(data || {});
    settingsModal.classList.remove("hidden");
  });

  function collectSettingsPayload() {
    return {
      ai_provider: setProvider.value,
      ollama_model: setOllamaModel.value,
      allowed_folders: setAllowedFolders.value.split(/\r?\n/).map((s) => s.trim()).filter(Boolean),
      allowed_apps_text: setAllowedApps.value,
      voice_speed: Number(setVoiceSpeed.value),
      voice_muted: Boolean(setVoiceMuted.checked),
      save_history_enabled: Boolean(setSaveHistory.checked),
    };
  }

  testConnBtn.addEventListener("click", async () => {
    const res = await api().test_connection(collectSettingsPayload());
    settingsStatus.textContent = res.message || "";
    settingsStatus.style.color = res.ok ? "#6ee7b7" : "#fca5a5";
  });

  settingsForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const res = await api().save_settings_form(collectSettingsPayload());
    if (!res.ok) {
      settingsStatus.textContent = res.message || "Invalid settings.";
      settingsStatus.style.color = "#fca5a5";
      return;
    }
    settingsModal.classList.add("hidden");
  });

  settingsCloseBtn.addEventListener("click", () => settingsModal.classList.add("hidden"));
  settingsCancelBtn.addEventListener("click", () => settingsModal.classList.add("hidden"));

  async function initFrontend() {
    linkPill.textContent = hasPyWebView() ? "LINK: PYTHON CORE" : "LINK: BROWSER PREVIEW";
    const initial = await api().get_initial_state();
    setAuthUnlocked(Boolean(initial.unlocked));
    if (initial.model_label) modelPill.textContent = String(initial.model_label).toUpperCase();
    if (typeof initial.save_history_enabled === "boolean") {
      saveHistoryToggle.checked = initial.save_history_enabled;
    }
    window.quadrisOnEvent({ type: "camera", active: Boolean(initial.camera_active) });
    renderActionLog(initial.action_log || []);
    setStatus(initial.status || "Ready");
  }

  window.addEventListener("pywebviewready", initFrontend);
  if (document.readyState === "loading") {
    window.addEventListener("DOMContentLoaded", () => {
      if (!hasPyWebView()) initFrontend();
    });
  } else if (!hasPyWebView()) {
    initFrontend();
  }
})();
