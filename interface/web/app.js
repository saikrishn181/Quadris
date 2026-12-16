(() => {
  "use strict";

  const modelPill = document.getElementById("model-pill");
  const statusPill = document.getElementById("status-pill");
  const statusText = document.getElementById("status-text");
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

  function api() {
    return window.pywebview && window.pywebview.api ? window.pywebview.api : null;
  }

  function setStatus(status) {
    statusText.textContent = status;
    statusPill.className = "status-pill status-" + String(status).toLowerCase();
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
    label.textContent = sender;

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
    const bridge = api();
    if (!bridge) return;

    chatInput.value = "";
    appendMessage("You", text);
    setBusy(true);
    setStatus("Thinking");

    try {
      const result = await bridge.send_message(text);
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
    const bridge = api();
    if (bridge && confirmId !== null) {
      await bridge.resolve_confirmation(confirmId, Boolean(approved));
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
        if (event.model_label) modelPill.textContent = event.model_label;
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
    const bridge = api();
    if (!bridge) return;
    await bridge.toggle_microphone();
  });

  stopBtn.addEventListener("click", async () => {
    const bridge = api();
    if (!bridge) return;
    activeConfirmId = null;
    confirmModal.classList.add("hidden");
    await bridge.stop_all();
  });

  confirmNoBtn.addEventListener("click", () => resolveConfirm(false));
  confirmYesBtn.addEventListener("click", () => resolveConfirm(true));

  saveHistoryToggle.addEventListener("change", async () => {
    const bridge = api();
    if (!bridge) return;
    await bridge.set_save_history(saveHistoryToggle.checked);
  });

  viewHistoryBtn.addEventListener("click", async () => {
    const bridge = api();
    if (!bridge) return;
    const entries = await bridge.get_saved_history();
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
    const bridge = api();
    if (!bridge) return;
    await bridge.request_delete_history();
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
    const bridge = api();
    if (!bridge) return;
    const data = await bridge.get_settings();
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
    const bridge = api();
    if (!bridge) return;
    const res = await bridge.test_connection(collectSettingsPayload());
    settingsStatus.textContent = res.message || "";
    settingsStatus.style.color = res.ok ? "#6ee7b7" : "#fca5a5";
  });

  settingsForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const bridge = api();
    if (!bridge) return;
    const res = await bridge.save_settings_form(collectSettingsPayload());
    if (!res.ok) {
      settingsStatus.textContent = res.message || "Invalid settings.";
      settingsStatus.style.color = "#fca5a5";
      return;
    }
    settingsModal.classList.add("hidden");
  });

  settingsCloseBtn.addEventListener("click", () => settingsModal.classList.add("hidden"));
  settingsCancelBtn.addEventListener("click", () => settingsModal.classList.add("hidden"));

  window.addEventListener("pywebviewready", async () => {
    const bridge = api();
    if (!bridge) return;
    const initial = await bridge.get_initial_state();
    if (initial.model_label) modelPill.textContent = initial.model_label;
    if (typeof initial.save_history_enabled === "boolean") {
      saveHistoryToggle.checked = initial.save_history_enabled;
    }
    renderActionLog(initial.action_log || []);
    setStatus(initial.status || "Ready");
  });
})();
