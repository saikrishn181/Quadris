(() => {
  "use strict";

  const modelPill = document.getElementById("model-pill");
  const linkPill = document.getElementById("link-pill");
  const statusPill = document.getElementById("status-pill");
  const statusText = document.getElementById("status-text");
  const hudClock = document.getElementById("hud-clock");
  const reactorMini = document.getElementById("reactor-mini");
  const reactorHero = document.getElementById("reactor-hero");

  const saveHistoryToggle = document.getElementById("save-history-toggle");
  const viewHistoryBtn = document.getElementById("view-history-btn");
  const deleteHistoryBtn = document.getElementById("delete-history-btn");
  const settingsBtn = document.getElementById("settings-btn");

  const recordingBanner = document.getElementById("recording-banner");
  const chatStream = document.getElementById("chat-stream");
  const emptyState = document.getElementById("empty-state");
  const chatInput = document.getElementById("chat-input");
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

  function updateClock() {
    if (!hudClock) return;
    const now = new Date();
    hudClock.textContent = now.toTimeString().slice(0, 8);
  }
  updateClock();
  setInterval(updateClock, 1000);

  function createPreviewBridge() {
    const state = {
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
      recording: false,
      confirmCounter: 0,
      pendingConfirms: new Map(),
      timers: [],
    };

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
          model_label: modelLabel(),
          status: "Ready",
          save_history_enabled: state.settings.save_history_enabled,
          action_log: state.actionLog,
        };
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
        if (state.settings.save_history_enabled) {
          state.history.push({ timestamp: new Date().toISOString(), role: "user", content: text });
        }
        const timer = setTimeout(async () => {
          const lower = text.toLowerCase();
          let reply = "Browser Preview (" + state.settings.ai_provider + "): " + text;

          if (lower === "open notepad") {
            pushLog("open_application", "ok", "Preview simulated opening Notepad.");
            reply = "Notepad launch checked in preview (real app opens in Python desktop mode).";
          } else if (lower.startsWith("search files")) {
            pushLog("search_files", "ok", "Preview checked allowed folders (max 20 results).");
            reply = "Preview: searched allowed folders cleanly.";
          } else if (lower.startsWith("web search")) {
            pushLog("web_search", "ok", "Preview built safe Google search URL.");
            reply = "Preview: web search ready for default browser.";
          } else if (lower.includes("create_folder")) {
            const ok = await askConfirm("Allow Quadris to create folder in preview?\n\nPath: Documents/QuadrisDemo");
            if (!ok) {
              pushLog("create_folder", "cancelled", "Cancelled by user.");
              reply = "Cancelled folder creation.";
            } else {
              pushLog("create_folder", "ok", "Preview confirmed folder action.");
              reply = "Confirmed folder creation (runs on disk in Python desktop mode).";
            }
          }

          if (state.settings.save_history_enabled) {
            state.history.push({ timestamp: new Date().toISOString(), role: "assistant", content: reply });
          }
          window.quadrisOnEvent({ type: "busy", busy: false });
          window.quadrisOnEvent({ type: "chat_message", sender: "Quadris", text: reply, is_error: false });
          window.quadrisOnEvent({ type: "status", status: "Ready" });
        }, 320);
        state.timers.push(timer);
        return { ok: true };
      },
      async toggle_microphone() {
        state.recording = !state.recording;
        window.quadrisOnEvent({ type: "recording", active: state.recording });
        if (state.recording) {
          window.quadrisOnEvent({ type: "status", status: "Listening" });
        } else {
          window.quadrisOnEvent({ type: "status", status: "Thinking" });
          const timer = setTimeout(() => {
            window.quadrisOnEvent({ type: "stt_text", text: "open notepad" });
            window.quadrisOnEvent({ type: "status", status: "Ready" });
          }, 260);
          state.timers.push(timer);
        }
        return { ok: true, recording: state.recording };
      },
      async stop_all() {
        for (const t of state.timers) clearTimeout(t);
        state.timers = [];
        for (const resolve of state.pendingConfirms.values()) resolve(false);
        state.pendingConfirms.clear();
        state.recording = false;
        window.quadrisOnEvent({ type: "recording", active: false });
        window.quadrisOnEvent({ type: "confirm_close" });
        window.quadrisOnEvent({ type: "busy", busy: false });
        window.quadrisOnEvent({ type: "status", status: "Ready" });
        return { ok: true };
      },
      async set_save_history(enabled) {
        state.settings.save_history_enabled = Boolean(enabled);
        window.quadrisOnEvent({
          type: "state",
          model_label: modelLabel(),
          save_history_enabled: state.settings.save_history_enabled,
        });
        return { ok: true };
      },
      async get_saved_history() {
        return state.history;
      },
      async request_delete_history() {
        const ok = await askConfirm("Delete all saved conversation history?");
        if (!ok) return { ok: false };
        const count = state.history.length;
        state.history = [];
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
          return { ok: true, message: "Mock model connection is working (Preview Mode)." };
        }
        return { ok: true, message: "Preview checked settings for " + payload.ollama_model + "." };
      },
      async save_settings_form(payload) {
        if (!Array.isArray(payload.allowed_folders) || payload.allowed_folders.length === 0) {
          return { ok: false, message: "Enter at least one allowed folder." };
        }
        Object.assign(state.settings, payload);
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
    populateSettingsForm(data);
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
    if (initial.model_label) modelPill.textContent = String(initial.model_label).toUpperCase();
    if (typeof initial.save_history_enabled === "boolean") {
      saveHistoryToggle.checked = initial.save_history_enabled;
    }
    renderActionLog(initial.action_log || []);
    setStatus(initial.status || "Ready");
  }

  window.addEventListener("pywebviewready", initFrontend);
  window.addEventListener("DOMContentLoaded", () => {
    if (!hasPyWebView()) {
      initFrontend();
    }
  });
})();
