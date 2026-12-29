(() => {
  "use strict";

  const winPermTitle = document.getElementById("win-perm-title");
  const winPermGate = document.getElementById("win-perm-gate");
  const winPermList = document.getElementById("win-perm-list");
  const winPermProgress = document.getElementById("win-perm-progress");
  const winPermError = document.getElementById("win-perm-error");
  const winPermAcceptAllBtn = document.getElementById("win-perm-accept-all-btn");
  const winPermContinueBtn = document.getElementById("win-perm-continue-btn");
  const windowsControlSection = document.getElementById("windows-control-section");
  const windowsControlStatus = document.getElementById("windows-control-status");
  const winReviewPermsBtn = document.getElementById("win-review-perms-btn");
  const winStartBarBtn = document.getElementById("win-start-bar-btn");
  const winStopBarBtn = document.getElementById("win-stop-bar-btn");
  const winTestCursorBtn = document.getElementById("win-test-cursor-btn");
  const winHideMainBtn = document.getElementById("win-hide-main-btn");
  const winStartupToggle = document.getElementById("win-startup-toggle");
  const authGate = document.getElementById("auth-gate");
  const authForm = document.getElementById("auth-form");
  const authPasswordInput = document.getElementById("auth-password-input");
  const authError = document.getElementById("auth-error");
  const appShell = document.getElementById("app-shell");

  const modelPill = document.getElementById("model-pill");
  const cloudWarningPill = document.getElementById("cloud-warning-pill");
  const linkPill = document.getElementById("link-pill");
  const statusPill = document.getElementById("status-pill");
  const statusText = document.getElementById("status-text");

  const topMoreBtn = document.getElementById("top-more-btn");
  const topMoreMenu = document.getElementById("top-more-menu");
  const saveHistoryToggle = document.getElementById("save-history-toggle");
  const voiceReplyToggle = document.getElementById("voice-reply-toggle");
  const convModeToggle = document.getElementById("conv-mode-toggle");
  const stepsBtn = document.getElementById("steps-btn");
  const logsToggleBtn = document.getElementById("logs-toggle-btn");
  const logsCloseBtn = document.getElementById("logs-close-btn");
  const logPanel = document.getElementById("log-panel");
  const devicesBtn = document.getElementById("devices-btn");
  const newChatBtn = document.getElementById("new-chat-btn");
  const viewHistoryBtn = document.getElementById("view-history-btn");
  const routinesBtn = document.getElementById("routines-btn");
  const dailyBriefBtn = document.getElementById("daily-brief-btn");
  const explainClipboardBtn = document.getElementById("explain-clipboard-btn");
  const deleteHistoryBtn = document.getElementById("delete-history-btn");
  const downloadAppBtn = document.getElementById("download-app-btn");
  const settingsBtn = document.getElementById("settings-btn");
  const lockBtn = document.getElementById("lock-btn");

  const recordingBanner = document.getElementById("recording-banner");
  const recordingBannerText = document.getElementById("recording-banner-text");
  const chatStream = document.getElementById("chat-stream");
  const emptyState = document.getElementById("empty-state");
  const chatInput = document.getElementById("chat-input");
  const wakeBtn = document.getElementById("wake-btn");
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
  const historyNewChatBtn = document.getElementById("history-new-chat-btn");
  const memoryFactsList = document.getElementById("memory-facts-list");
  const historyCloseBtn = document.getElementById("history-close-btn");

  const stepsModal = document.getElementById("steps-modal");
  const stepsSummary = document.getElementById("steps-summary");
  const stepsList = document.getElementById("steps-list");
  const stepsCloseBtn = document.getElementById("steps-close-btn");

  const routinesModal = document.getElementById("routines-modal");
  const routinesCloseBtn = document.getElementById("routines-close-btn");
  const notifPermBtn = document.getElementById("notif-perm-btn");
  const routineAddForm = document.getElementById("routine-add-form");
  const routineNameInput = document.getElementById("routine-name-input");
  const routineStepsInput = document.getElementById("routine-steps-input");
  const routinesList = document.getElementById("routines-list");
  const reminderAddForm = document.getElementById("reminder-add-form");
  const reminderTitleInput = document.getElementById("reminder-title-input");
  const reminderDueInput = document.getElementById("reminder-due-input");
  const remindersList = document.getElementById("reminders-list");

  const settingsModal = document.getElementById("settings-modal");
  const settingsForm = document.getElementById("settings-form");
  const settingsCloseBtn = document.getElementById("settings-close-btn");
  const settingsCancelBtn = document.getElementById("settings-cancel-btn");
  const testConnBtn = document.getElementById("test-conn-btn");
  const settingsStatus = document.getElementById("settings-status");

  const setProvider = document.getElementById("set-provider");
  const setOllamaModel = document.getElementById("set-ollama-model");
  const setCloudModel = document.getElementById("set-cloud-model");
  const setSpeechLanguage = document.getElementById("set-speech-language");
  const setSttModelSize = document.getElementById("set-stt-model-size");
  const setCloudApiKey = document.getElementById("set-cloud-api-key");
  const cloudKeyBadge = document.getElementById("cloud-key-badge");
  const cloudFieldsGroup = document.getElementById("cloud-fields-group");
  const ollamaFieldsGroup = document.getElementById("ollama-fields-group");
  const setAllowedFolders = document.getElementById("set-allowed-folders");
  const setAllowedApps = document.getElementById("set-allowed-apps");
  const setMobileApps = document.getElementById("set-mobile-apps");
  const androidServerSection = document.getElementById("android-server-section");
  const setAndroidServerUrl = document.getElementById("set-android-server-url");
  const androidControlStatus = document.getElementById("android-control-status");
  const startFloatingBarBtn = document.getElementById("start-floating-bar-btn");
  const stopFloatingBarBtn = document.getElementById("stop-floating-bar-btn");
  const androidOverlayPermBtn = document.getElementById("android-overlay-perm-btn");
  const androidAccSettingsBtn = document.getElementById("android-acc-settings-btn");
  const deviceSummaryBox = document.getElementById("device-summary-box");
  const rescanDevicesBtn = document.getElementById("rescan-devices-btn");
  const deviceCheckModal = document.getElementById("device-check-modal");
  const deviceAllowBtn = document.getElementById("device-allow-btn");
  const deviceSkipBtn = document.getElementById("device-skip-btn");
  const setSaveHistory = document.getElementById("set-save-history");
  const setVoiceReply = document.getElementById("set-voice-reply");
  const setCloudLimit = document.getElementById("set-cloud-limit");
  const setHistoryLimit = document.getElementById("set-history-limit");
  const syncNowBtn = document.getElementById("sync-now-btn");
  const supabaseSyncStatus = document.getElementById("supabase-sync-status");
  const setSupabaseUrl = document.getElementById("set-supabase-url");
  const setSupabaseKey = document.getElementById("set-supabase-key");
  const setSupabaseSyncId = document.getElementById("set-supabase-sync-id");
  const cloudUsageText = document.getElementById("cloud-usage-text");
  const cloudUsageBar = document.getElementById("cloud-usage-bar");
  const cloudUsageNote = document.getElementById("cloud-usage-note");
  const historyUsageText = document.getElementById("history-usage-text");
  const historyUsageBar = document.getElementById("history-usage-bar");
  const resetCloudUsageBtn = document.getElementById("reset-cloud-usage-btn");

  let isBusy = false;
  let lastUnlockedState = false;
  let androidPermissionsAccepted = true;
  let androidPermissionItems = [];
  let currentDeviceMode = "unlimited";
  let desktopPermissionsRequired = false;
  let desktopPermissionsAccepted = true;
  let desktopPermissionItems = [];
  let activeConfirmId = null;
  let localConfirmCounter = 0;
  let sessionSupabaseKey = "";
  let supabaseConfiguredOnServer = false;
  const VOICE_REPLY_STORAGE_KEY = "quadris_voice_reply_enabled_v1";
  let voiceReplyEnabled = false;
  let conversationModeEnabled = false;
  const CONV_MODE_STORAGE_KEY = "quadris_conversation_mode_v1";
  try {
    conversationModeEnabled = localStorage.getItem(CONV_MODE_STORAGE_KEY) === "true";
  } catch (_) {}
  if (convModeToggle) convModeToggle.checked = conversationModeEnabled;

  function isVoiceInterruptCommandJs(rawText) {
    return /^(?:(?:(?:hey|ok(?:ay)?)\s+)?(?:quadris|qadris)[,:\s]*)?(?:stop|wait|hold\s+on|pause|quiet|stop\s+talking|be\s+quiet|shut\s+up|cancel|aagu|aapey|ruko|chup|bas)[\s.!?]*$/i.test(
      String(rawText || "").trim()
    );
  }
  try {
    voiceReplyEnabled = localStorage.getItem(VOICE_REPLY_STORAGE_KEY) === "true";
  } catch (_) {}
  const localPendingConfirms = new Map();

  function cleanTextForSpeechJs(rawText) {
    return String(rawText || "")
      .replace(/https?:\/\/\S+/g, "link")
      .replace(/[*_`#]+/g, " ")
      .replace(/\s+/g, " ")
      .trim()
      .slice(0, 450);
  }

  function resolveSpeechLocaleForTextJs(text, mode) {
    if (/[\u0C00-\u0C7F]/.test(text)) return "te-IN";
    if (/[\u0900-\u097F]/.test(text)) return "hi-IN";
    const m = String(mode || "auto").trim().toLowerCase();
    if (m === "te-in" || m === "te") return "te-IN";
    if (m === "hi-in" || m === "hi") return "hi-IN";
    return "en-IN";
  }

  function createTalkBackSpeaker() {
    let androidEndTimer = null;

    function stop() {
      if (androidEndTimer) {
        clearTimeout(androidEndTimer);
        androidEndTimer = null;
      }
      if (hasAndroidBridge() && typeof window.QuadrisAndroid.stopSpeaking === "function") {
        try {
          window.QuadrisAndroid.stopSpeaking();
        } catch (_) {}
      }
      if (typeof window.speechSynthesis !== "undefined" && window.speechSynthesis) {
        try {
          window.speechSynthesis.cancel();
        } catch (_) {}
      }
    }

    function speak(rawText, onDone) {
      if (!voiceReplyEnabled) return;
      const clean = cleanTextForSpeechJs(rawText);
      if (!clean) return;
      const mode = (setSpeechLanguage && setSpeechLanguage.value) || "auto";
      if (hasAndroidBridge() && typeof window.QuadrisAndroid.speakText === "function") {
        try {
          const res = parseAndroidJson(window.QuadrisAndroid.speakText(clean, mode));
          if (res && res.ok) {
            if (typeof onDone === "function") {
              if (androidEndTimer) clearTimeout(androidEndTimer);
              const estMs = Math.min(18000, Math.max(1800, clean.length * 68));
              androidEndTimer = setTimeout(() => {
                androidEndTimer = null;
                onDone();
              }, estMs);
            }
            return;
          }
        } catch (_) {}
      }
      if (typeof window.speechSynthesis === "undefined" || typeof window.SpeechSynthesisUtterance === "undefined") {
        return;
      }
      try {
        window.speechSynthesis.cancel();
        const utter = new window.SpeechSynthesisUtterance(clean);
        utter.lang = resolveSpeechLocaleForTextJs(clean, mode);
        utter.rate = 1.0;
        if (typeof onDone === "function") {
          utter.onend = () => onDone();
          utter.onerror = () => {};
        }
        window.speechSynthesis.speak(utter);
      } catch (_) {}
    }

    function setEnabled(enabled) {
      voiceReplyEnabled = Boolean(enabled);
      try {
        localStorage.setItem(VOICE_REPLY_STORAGE_KEY, voiceReplyEnabled ? "true" : "false");
      } catch (_) {}
      if (voiceReplyToggle) voiceReplyToggle.checked = voiceReplyEnabled;
      if (setVoiceReply) setVoiceReply.checked = voiceReplyEnabled;
      if (hasAndroidBridge() && typeof window.QuadrisAndroid.setVoiceReplyEnabled === "function") {
        try {
          window.QuadrisAndroid.setVoiceReplyEnabled(voiceReplyEnabled);
        } catch (_) {}
      }
      if (!voiceReplyEnabled) stop();
    }

    return { speak, stop, setEnabled };
  }

  const talkBack = createTalkBackSpeaker();

  function askLocalConfirm(summary) {
    return new Promise((resolve) => {
      localConfirmCounter -= 1;
      const id = localConfirmCounter;
      localPendingConfirms.set(id, resolve);
      window.quadrisOnEvent({ type: "confirm_request", confirm_id: id, summary });
    });
  }

  function closeTopMenu() {
    if (topMoreMenu) topMoreMenu.classList.add("hidden");
    if (topMoreBtn) topMoreBtn.setAttribute("aria-expanded", "false");
  }

  function isExplicitBrowserRequestJs(rawText) {
    return /\b(?:browser|website|web\s*page|webpage|site|url|http|https|www|web\s+search|google\s+search|search\s+google|search\s+online|search\s+the\s+web)\b|\.(?:com|org|net|in|io|edu|gov)\b/i.test(
      String(rawText || "")
    );
  }

  function isScreenQuestionJs(rawText) {
    const cleaned = String(rawText || "").trim();
    return /^(?:(?:hey|ok(?:ay)?|hi)\s+(?:quadris|qadris)[,:\s]*)?(?:(?:can|could|do|will)\s+(?:you|u)\s+|please\s+|bro\s+)?(?:(?:see|look\s+at|read|describe|check|analyze|analyse|inspect|view|watch|scan|explain|summarize|summarise)\s+(?:my|the|this)\s+screen|tell\s+me\s+what(?:'s|\s+is)\s+on\s+(?:my|the|this)\s+screen|what(?:'s|\s+is)\s+(?:on|visible\s+on|open\s+on|shown\s+on)\s+(?:my|the|this)\s+screen|what\s+am\s+i\s+looking\s+at|what\s+app\s+is\s+(?:open|on\s+my\s+screen|running)|(?:naa|na)\s+screen\s+(?:chudu|chuudu|lo\s+em\s+undi)|screen\s+(?:lo|me|mein|par)\s+(?:em\s+undi|kya\s+hai)|(?:mera|meri)\s+screen\s+(?:dekho|dekh|batao|padho))(?:\s+in\s+(?:telugu|hindi|english|tenglish|hinglish))?(?:\s+(?:please|bro))?[.!?]*$/i.test(
      cleaned
    );
  }

  function isRetryCommandJs(rawText) {
    const cleaned = String(rawText || "").trim();
    return /^(?:hey\s+(?:quadris|qadris)\s*[,:-]?\s*)?(?:please\s+|can\s+you\s+|bro\s+)?(?:do\s+it\s+again|try\s+(?:it\s+)?again|retry(?:\s+(?:it|that|last\s+task|the\s+task))?|run\s+(?:it|that)\s+again|repeat(?:\s+(?:it|that|last\s+command))?|once\s+more|malli\s+cheyyi|phir\s+se\s+karo|dobara\s+karo)(?:\s+(?:please|bro))?[.!?]*$/i.test(
      cleaned
    );
  }

  function resolveRetryCommandJs(rawText, historyMsgs, fallbackCommand = "") {
    if (!isRetryCommandJs(rawText)) return null;
    if (Array.isArray(historyMsgs)) {
      for (let i = historyMsgs.length - 1; i >= 0; i -= 1) {
        const msg = historyMsgs[i];
        if (!msg || msg.role !== "user") continue;
        const candidate = String(msg.content || "").trim();
        if (candidate && !isRetryCommandJs(candidate)) return candidate;
      }
    }
    const cleanFallback = String(fallbackCommand || "").trim();
    return cleanFallback && !isRetryCommandJs(cleanFallback) ? cleanFallback : null;
  }

  function answerQuadrisQuestionOfflineJs(rawText) {
    const cleaned = String(rawText || "").trim();
    if (!cleaned) return null;
    if (
      /(?:\b(?:what\s+is\s+quadris|who\s+is\s+quadris|about\s+quadris|explain\s+quadris|quadris\s+purpose|purpose\s+of\s+quadris|what\s+(?:can|does)\s+quadris\s+do|how\s+does\s+quadris\s+work|script\s+of\s+quadris|quadris\s+script|your\s+purpose|about\s+yourself|what\s+are\s+you\s+built\s+with)\b|\bpin\s+to\s+pin\b.*\bquadris\b)/i.test(
        cleaned
      )
    ) {
      return (
        "Quadris is a personal cross-platform AI assistant built for real device execution—not just chat—across Windows Desktop (python main.py), Web/Vercel (api/call.py + interface/web), and Android (Quadris-latest.apk).\n\n" +
        "Core Architecture:\n" +
        "- AI Connectors (core/ai_connector.py): MockConnector, local OllamaConnector, and CloudConnector (NVIDIA NIM / Gemini).\n" +
        "- Safety & Memory (safety/permissions.py, core/memory.py, database/database.py): Strict no-terminal rule, allowlists, confirmations, and cross-chat memory.\n" +
        "- Multilingual Voice & Automation (core/multilingual.py, QuadrisOverlayService.kt, QuadrisAccessibilityService.kt): English/Telugu/Hindi mixed speech, wake word 'quadris'/'qadris', smooth accessibility cursor, and outside floating bottom bar."
      );
    }
    return null;
  }

  function isMultiStepAndroidTaskJs(rawText) {
    const cleaned = String(rawText || "")
      .trim()
      .replace(/^(?:(?:hey|ok(?:ay)?|hi)\s+(?:quadris|qadris)|quadris|qadris|please|can\s+you|could\s+you|bro)\b[\s,:-]*/i, "")
      .trim();
    if (!cleaned) return false;
    return /^(?:(?:open|launch|start)\s+.+?\s+(?:and|then)\s+\S+|(?:click|tap|press|type|scroll|swipe|move\s+cursor)\b|(?:play|listen\s+to)\s+.+?\s+(?:on|in)\s+(?:spotify|youtube)\b)/i.test(
      cleaned
    );
  }

  function parseSaveRoutineJs(rawText) {
    const cleaned = String(rawText || "").trim().replace(/^(?:hey\s+(?:quadris|qadris)|quadris|qadris|please|bro)\b[\s,:-]*/i, "");
    const m = cleaned.match(/^(?:save|create|add|make)\s+(?:a\s+)?(?:quick\s+)?routine\s+(?:called\s+|named\s+)?([a-z0-9 _-]{2,40}?)\s*[:=-]\s*(.+)$/i);
    if (!m) return null;
    const name = m[1].trim();
    const raw = m[2].trim();
    const sep = raw.includes(";") ? ";" : raw.includes("|") ? "|" : raw.includes(",") ? "," : null;
    const parts = (sep ? raw.split(sep) : raw.split(/\s+then\s+/i)).map((p) => p.trim()).filter(Boolean).slice(0, 12);
    if (!name || parts.length === 0) return null;
    const id = name.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "").slice(0, 48) || "routine";
    return { id, name, steps: parts, updated_at: new Date().toISOString() };
  }

  function parseRunRoutineJs(rawText) {
    const cleaned = String(rawText || "").trim().replace(/^(?:hey\s+(?:quadris|qadris)|quadris|qadris|please|bro)\b[\s,:-]*/i, "");
    const m =
      cleaned.match(/^(?:run|start|execute|trigger)\s+(?:my\s+)?routine\s+([a-z0-9 _-]{2,40}?)[.!?]*$/i) ||
      cleaned.match(/^(?:run|start|execute|trigger)\s+(?:my\s+)?([a-z0-9 _-]{2,40}?)\s+routine[.!?]*$/i);
    return m ? m[1].trim() : null;
  }

  function parseReminderJs(rawText) {
    const cleaned = String(rawText || "").trim().replace(/^(?:hey\s+(?:quadris|qadris)|quadris|qadris|please|bro)\b[\s,:-]*/i, "");
    const now = new Date();
    const rel = cleaned.match(/^(?:remind\s+me|set\s+(?:a\s+)?reminder)\s+in\s+(\d{1,4})\s+(second|seconds|sec|secs|minute|minutes|min|mins|hour|hours|hr|hrs)\s+(?:to\s+|about\s+|for\s+)?(.+?)[.!?]*$/i);
    if (rel) {
      const amount = Math.max(1, Number(rel[1]));
      const unit = rel[2].toLowerCase();
      const title = rel[3].trim();
      if (!title) return null;
      const ms = unit.startsWith("sec") ? amount * 1000 : unit.startsWith("h") ? amount * 3600000 : amount * 60000;
      const due = new Date(now.getTime() + ms);
      return {
        id: "rem_" + Date.now().toString(36) + Math.random().toString(36).slice(2, 6),
        title: title.slice(0, 160),
        due_at: due.toISOString(),
        done: false,
        updated_at: now.toISOString(),
      };
    }
    const abs = cleaned.match(/^(?:remind\s+me|set\s+(?:a\s+)?reminder)\s+(?:at\s+)?(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\s+(?:to\s+|about\s+|for\s+)?(.+?)[.!?]*$/i);
    if (abs) {
      let hour = Number(abs[1]);
      const minute = Number(abs[2] || 0);
      const ampm = (abs[3] || "").toLowerCase();
      const title = abs[4].trim();
      if (!title || minute < 0 || minute > 59) return null;
      if (ampm) {
        if (hour < 1 || hour > 12) return null;
        if (ampm === "pm" && hour !== 12) hour += 12;
        if (ampm === "am" && hour === 12) hour = 0;
      } else if (hour < 0 || hour > 23) {
        return null;
      }
      const due = new Date(now);
      due.setHours(hour, minute, 0, 0);
      if (due.getTime() <= now.getTime()) due.setDate(due.getDate() + 1);
      return {
        id: "rem_" + Date.now().toString(36) + Math.random().toString(36).slice(2, 6),
        title: title.slice(0, 160),
        due_at: due.toISOString(),
        done: false,
        updated_at: now.toISOString(),
      };
    }
    return null;
  }

  function showReminderAlert(title, body) {
    if (hasAndroidBridge() && typeof window.QuadrisAndroid.showNotification === "function") {
      try {
        window.QuadrisAndroid.showNotification(title, body);
      } catch (_) {}
    } else if (hasPyWebView() && typeof api().show_notification === "function") {
      try {
        api().show_notification(title, body);
      } catch (_) {}
    } else if (typeof window.Notification !== "undefined" && window.Notification.permission === "granted") {
      try {
        new window.Notification(title, { body });
      } catch (_) {}
    }
  }

  function clearLocalConfirms() {
    for (const resolve of localPendingConfirms.values()) resolve(false);
    localPendingConfirms.clear();
  }

  function createBrowserMediaController() {
    const SILENCE_AUTO_SEND_MS = 5000;
    const mediaState = {
      speechLanguage: "auto",
      recording: false,
      recognition: null,
      silenceTimer: null,
      speechErrorHandled: false,
      speechFinal: "",
      speechInterim: "",
      wakeEnabled: false,
      wakeRecognition: null,
      wakeAwaitingCmd: false,
      wakeSendTimer: null,
      wakeRestartTimer: null,
      wakeLatestCmd: "",
    };

    function clearWakeTimers() {
      if (mediaState.wakeSendTimer) {
        clearTimeout(mediaState.wakeSendTimer);
        mediaState.wakeSendTimer = null;
      }
      if (mediaState.wakeRestartTimer) {
        clearTimeout(mediaState.wakeRestartTimer);
        mediaState.wakeRestartTimer = null;
      }
    }

    function updateWakeBtnUi() {
      if (!wakeBtn) return;
      wakeBtn.classList.toggle("wake-active", Boolean(mediaState.wakeEnabled));
      wakeBtn.setAttribute("aria-pressed", String(Boolean(mediaState.wakeEnabled)));
      wakeBtn.textContent = mediaState.wakeEnabled ? "Wake On" : "Wake";
    }

    function stopWakeRecognitionOnly() {
      clearWakeTimers();
      if (mediaState.wakeRecognition) {
        try {
          mediaState.wakeRecognition.abort();
        } catch (_) {}
        mediaState.wakeRecognition = null;
      }
    }

    function resolveBrowserSpeechLang(mode) {
      const m = String(mode || mediaState.speechLanguage || "auto").trim().toLowerCase();
      if (m === "te-in" || m === "te") return "te-IN";
      if (m === "hi-in" || m === "hi") return "hi-IN";
      return "en-IN";
    }

    function setSpeechLanguageMode(mode) {
      const clean = String(mode || "auto").trim();
      mediaState.speechLanguage = clean || "auto";
    }

    function setWakeEnabledState(enabled) {
      mediaState.wakeEnabled = Boolean(enabled);
      updateWakeBtnUi();
    }

    function startBrowserWakeCycle() {
      if (!mediaState.wakeEnabled || mediaState.recording) return;
      const SpeechRecognitionCtor = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!SpeechRecognitionCtor || !window.isSecureContext) {
        mediaState.wakeEnabled = false;
        updateWakeBtnUi();
        return;
      }
      stopWakeRecognitionOnly();
      const rec = new SpeechRecognitionCtor();
      rec.lang = resolveBrowserSpeechLang(mediaState.speechLanguage);
      rec.interimResults = true;
      rec.continuous = true;
      mediaState.wakeRecognition = rec;
      mediaState.wakeAwaitingCmd = false;
      mediaState.wakeLatestCmd = "";

      rec.onresult = (event) => {
        let combined = "";
        for (let i = event.resultIndex; i < event.results.length; i++) {
          const part = (event.results[i][0] && event.results[i][0].transcript ? event.results[i][0].transcript : "").trim();
          if (part) combined += (combined ? " " : "") + part;
        }
        if (!combined) return;
        const m = combined.match(/\b(?:hey\s+|ok(?:ay)?\s+)?(?:qadris|quadris|quadrus|kwadris|quadress)\b[\s,:-]*(.*)$/i);
        let cmd = "";
        if (m) {
          mediaState.wakeAwaitingCmd = true;
          cmd = (m[1] || "").trim();
          window.quadrisOnEvent({
            type: "recording_text",
            text: cmd ? cmd : "Quadris heard — speak command...",
          });
          if (recordingBanner) recordingBanner.classList.remove("hidden");
        } else if (mediaState.wakeAwaitingCmd) {
          cmd = combined.trim();
          window.quadrisOnEvent({ type: "recording_text", text: cmd });
        }
        if (cmd) {
          mediaState.wakeLatestCmd = cmd;
          if (mediaState.wakeSendTimer) clearTimeout(mediaState.wakeSendTimer);
          mediaState.wakeSendTimer = setTimeout(() => {
            const finalCmd = mediaState.wakeLatestCmd.trim();
            mediaState.wakeAwaitingCmd = false;
            mediaState.wakeLatestCmd = "";
            if (recordingBanner) recordingBanner.classList.add("hidden");
            if (finalCmd) {
              try {
                rec.stop();
              } catch (_) {}
              window.quadrisOnEvent({ type: "stt_text", text: finalCmd, auto_send: true });
            }
          }, 1800);
        }
      };

      rec.onerror = (event) => {
        const err = event && event.error ? String(event.error) : "";
        if (err === "not-allowed" || err === "service-not-allowed") {
          mediaState.wakeEnabled = false;
          updateWakeBtnUi();
          if (recordingBanner) recordingBanner.classList.add("hidden");
        }
      };

      rec.onend = () => {
        mediaState.wakeRecognition = null;
        if (mediaState.wakeEnabled && !mediaState.recording) {
          mediaState.wakeRestartTimer = setTimeout(startBrowserWakeCycle, 350);
        }
      };

      try {
        rec.start();
      } catch (_) {
        mediaState.wakeRecognition = null;
      }
    }

    async function toggleWakeWord() {
      if (hasAndroidBridge() && typeof window.QuadrisAndroid.setWakeWordEnabled === "function") {
        const nextVal = !mediaState.wakeEnabled;
        const res = parseAndroidJson(window.QuadrisAndroid.setWakeWordEnabled(nextVal));
        if (!res || !res.ok) {
          const msg = (res && res.error) || "Could not toggle Wake word.";
          window.quadrisOnEvent({ type: "chat_message", sender: "Quadris", text: msg, is_error: true });
          return { ok: false, error: msg };
        }
        mediaState.wakeEnabled = Boolean(res.wakeEnabled);
        updateWakeBtnUi();
        window.quadrisOnEvent({
          type: "chat_message",
          sender: "Quadris",
          text: res.message || (mediaState.wakeEnabled ? "Wake word 'Quadris' enabled." : "Wake word disabled."),
          is_error: false,
        });
        return { ok: true, wakeEnabled: mediaState.wakeEnabled };
      }

      if (hasPyWebView() && typeof api().set_windows_wake_word === "function") {
        const nextVal = !mediaState.wakeEnabled;
        const res = await api().set_windows_wake_word(nextVal);
        if (!res || !res.ok) {
          const msg = (res && (res.error || res.message)) || "Could not toggle Windows wake word.";
          window.quadrisOnEvent({ type: "chat_message", sender: "Quadris", text: msg, is_error: true });
          return { ok: false, error: msg };
        }
        mediaState.wakeEnabled = Boolean(res.wakeEnabled);
        updateWakeBtnUi();
        window.quadrisOnEvent({
          type: "chat_message",
          sender: "Quadris",
          text: res.message || (mediaState.wakeEnabled ? "Wake word 'Quadris' enabled." : "Wake word disabled."),
          is_error: false,
        });
        return { ok: true, wakeEnabled: mediaState.wakeEnabled };
      }

      if (mediaState.wakeEnabled) {
        mediaState.wakeEnabled = false;
        stopWakeRecognitionOnly();
        if (recordingBanner) recordingBanner.classList.add("hidden");
        updateWakeBtnUi();
        return { ok: true, wakeEnabled: false };
      }

      const SpeechRecognitionCtor = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!SpeechRecognitionCtor || !window.isSecureContext) {
        const msg = "Wake word requires HTTPS/localhost Chrome/Edge or the Android APK.";
        window.quadrisOnEvent({ type: "chat_message", sender: "Quadris", text: msg, is_error: true });
        return { ok: false, error: msg };
      }
      mediaState.wakeEnabled = true;
      updateWakeBtnUi();
      startBrowserWakeCycle();
      return { ok: true, wakeEnabled: true };
    }

    function clearSilenceTimer() {
      if (mediaState.silenceTimer) {
        clearTimeout(mediaState.silenceTimer);
        mediaState.silenceTimer = null;
      }
    }

    async function toggleMic() {
      if (mediaState.recording) {
        clearSilenceTimer();
        mediaState.recording = false;
        window.quadrisOnEvent({ type: "status", status: "Thinking" });
        if (mediaState.recognition) {
          try {
            mediaState.recognition.stop();
          } catch (_) {
            window.quadrisOnEvent({ type: "recording", active: false });
            window.quadrisOnEvent({ type: "status", status: "Ready" });
          }
        } else {
          window.quadrisOnEvent({ type: "recording", active: false });
          window.quadrisOnEvent({ type: "status", status: "Ready" });
        }
        return { ok: true, recording: false };
      }

      stopWakeRecognitionOnly();

      const SpeechRecognitionCtor = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!SpeechRecognitionCtor) {
        const msg =
          "Speech-to-text is not supported in this browser. Use Chrome/Edge or desktop python main.py.";
        window.quadrisOnEvent({ type: "recording", active: false });
        window.quadrisOnEvent({ type: "chat_message", sender: "Quadris", text: msg, is_error: true });
        window.quadrisOnEvent({ type: "status", status: "Error" });
        return { ok: false, recording: false, error: msg };
      }

      if (!window.isSecureContext) {
        const msg =
          "Microphone access requires localhost or HTTPS. Open http://127.0.0.1:8091 or run python main.py.";
        window.quadrisOnEvent({ type: "recording", active: false });
        window.quadrisOnEvent({ type: "chat_message", sender: "Quadris", text: msg, is_error: true });
        window.quadrisOnEvent({ type: "status", status: "Error" });
        return { ok: false, recording: false, error: msg };
      }

      const rec = new SpeechRecognitionCtor();
      rec.lang = resolveBrowserSpeechLang(mediaState.speechLanguage);
      rec.interimResults = true;
      rec.continuous = true;

      mediaState.recognition = rec;
      mediaState.recording = true;
      mediaState.speechErrorHandled = false;
      mediaState.speechFinal = "";
      mediaState.speechInterim = "";

      function scheduleAutoSendOnSilence() {
        clearSilenceTimer();
        mediaState.silenceTimer = setTimeout(() => {
          if (!mediaState.recording) return;
          const spoken = [mediaState.speechFinal, mediaState.speechInterim].filter(Boolean).join(" ").trim();
          if (!spoken) return;
          mediaState.recording = false;
          window.quadrisOnEvent({ type: "status", status: "Thinking" });
          try {
            rec.stop();
          } catch (_) {
            window.quadrisOnEvent({ type: "recording", active: false });
            window.quadrisOnEvent({ type: "stt_text", text: spoken, auto_send: true });
          }
        }, SILENCE_AUTO_SEND_MS);
      }

      rec.onresult = (event) => {
        let finalText = "";
        let interimText = "";
        for (let i = 0; i < event.results.length; i++) {
          const res = event.results[i];
          const part = (res[0] && res[0].transcript ? res[0].transcript : "").trim();
          if (!part) continue;
          if (res.isFinal) {
            finalText += (finalText ? " " : "") + part;
          } else {
            interimText += (interimText ? " " : "") + part;
          }
        }
        mediaState.speechFinal = finalText.trim();
        mediaState.speechInterim = interimText.trim();
        const live = [mediaState.speechFinal, mediaState.speechInterim].filter(Boolean).join(" ").trim();
        if (live) {
          window.quadrisOnEvent({ type: "recording_text", text: live });
          scheduleAutoSendOnSilence();
        }
      };

      rec.onerror = (event) => {
        clearSilenceTimer();
        mediaState.speechErrorHandled = true;
        mediaState.recording = false;
        mediaState.recognition = null;
        const code = String(event && event.error ? event.error : "unknown");
        const errorMap = {
          "not-allowed": "Microphone permission denied. Allow microphone access in your browser.",
          "service-not-allowed": "Microphone permission is blocked by browser policy.",
          "no-speech": "No speech detected. Click Mic and try again.",
          "audio-capture": "No working microphone found.",
          network: "Browser speech recognition requires internet access in Chrome.",
          aborted: "Voice input cancelled.",
        };
        const msg = errorMap[code] || "Voice recognition error: " + code;
        window.quadrisOnEvent({ type: "recording", active: false });
        if (code !== "aborted") {
          window.quadrisOnEvent({ type: "chat_message", sender: "Quadris", text: msg, is_error: true });
          window.quadrisOnEvent({ type: "status", status: "Error" });
        } else {
          window.quadrisOnEvent({ type: "status", status: "Ready" });
        }
      };

      rec.onend = () => {
        clearSilenceTimer();
        const transcript = [mediaState.speechFinal, mediaState.speechInterim].filter(Boolean).join(" ").trim();
        mediaState.recording = false;
        mediaState.recognition = null;
        window.quadrisOnEvent({ type: "recording", active: false });
        if (mediaState.speechErrorHandled) {
          if (mediaState.wakeEnabled) mediaState.wakeRestartTimer = setTimeout(startBrowserWakeCycle, 450);
          return;
        }
        if (transcript) {
          window.quadrisOnEvent({ type: "stt_text", text: transcript, auto_send: true });
        } else {
          window.quadrisOnEvent({
            type: "chat_message",
            sender: "Quadris",
            text: "No speech was detected. Click Mic and speak clearly.",
            is_error: true,
          });
          window.quadrisOnEvent({ type: "status", status: "Ready" });
        }
        if (mediaState.wakeEnabled) {
          mediaState.wakeRestartTimer = setTimeout(startBrowserWakeCycle, 550);
        }
      };

      try {
        rec.start();
      } catch (err) {
        mediaState.recording = false;
        mediaState.recognition = null;
        window.quadrisOnEvent({ type: "recording", active: false });
        window.quadrisOnEvent({
          type: "chat_message",
          sender: "Quadris",
          text: "Could not start microphone: " + (err && err.message ? err.message : err),
          is_error: true,
        });
        window.quadrisOnEvent({ type: "status", status: "Error" });
        return { ok: false, recording: false };
      }

      window.quadrisOnEvent({ type: "recording", active: true });
      window.quadrisOnEvent({ type: "status", status: "Listening" });
      return { ok: true, recording: true };
    }

    function stopAllMedia() {
      clearSilenceTimer();
      stopWakeRecognitionOnly();
      mediaState.wakeEnabled = false;
      updateWakeBtnUi();
      mediaState.speechErrorHandled = true;
      mediaState.recording = false;
      if (mediaState.recognition) {
        try {
          mediaState.recognition.abort();
        } catch (_) {}
        mediaState.recognition = null;
      }
      clearLocalConfirms();
      window.quadrisOnEvent({ type: "recording", active: false });
    }

    return {
      toggleMic,
      toggleWakeWord,
      setWakeEnabledState,
      setSpeechLanguageMode,
      stopAllMedia,
    };
  }

  function normalizeMultilingualCommandJs(rawText) {
    let cleaned = String(rawText || "").trim();
    if (!cleaned) return "";
    const appPairs = [
      ["క్రోమ్", "chrome"], ["గూగుల్ క్రోమ్", "chrome"], ["యూట్యూబ్", "youtube"],
      ["స్పాటిఫై", "spotify"], ["జీమెయిల్", "gmail"], ["మెయిల్", "mail"],
      ["ఇమెయిల్", "email"], ["వాట్సాప్", "whatsapp"], ["నోట్‌ప్యాడ్", "notepad"],
      ["నోట్ ప్యాడ్", "notepad"], ["నోట్స్", "notes"], ["నోట్", "note"],
      ["కాలిక్యులేటర్", "calculator"], ["పాట", "song"],
      ["क्रोम", "chrome"], ["गूगल क्रोम", "chrome"], ["यूट्यूब", "youtube"],
      ["स्पॉटिफाई", "spotify"], ["स्पॉटीफाई", "spotify"], ["जीमेल", "gmail"],
      ["मेल", "mail"], ["ईमेल", "email"], ["व्हाट्सएप", "whatsapp"],
      ["नोटपैड", "notepad"], ["नोट्स", "notes"], ["नोट", "note"],
      ["कैलकुलेटर", "calculator"], ["गाना", "song"],
    ];
    const actPairs = [
      ["ఓపెన్ చేసి", "open and"], ["తెరిచి", "open and"], ["ఓపెన్ చేయ్", "open"],
      ["ఓపెన్ చేయి", "open"], ["ఓపెన్ చెయ్యి", "open"], ["తెరువు", "open"],
      ["సెర్చ్ చేయి", "search"], ["సెర్చ్ చెయ్యి", "search"], ["వెతుకు", "search"],
      ["ప్లే చేయి", "play"], ["ప్లే చెయ్యి", "play"], ["రాయి", "write"],
      ["खोलकर", "open and"], ["खोलो और", "open and"], ["खोलो", "open"],
      ["खोलिए", "open"], ["खोल दे", "open"], ["ओपन करो", "open"],
      ["सर्च करो", "search"], ["ढूंढो", "search"], ["चलाओ", "play"],
      ["बजाओ", "play"], ["प्ले करो", "play"], ["लिखो", "write"],
      ["बनाओ", "create"], ["और", "and"],
    ];
    cleaned = cleaned.replace("\u200c", "").replace("\u200d", "");
    for (const [src, dst] of appPairs) cleaned = cleaned.split(src).join(" " + dst + " ");
    for (const [src, dst] of actPairs) cleaned = cleaned.split(src).join(" " + dst + " ");
    cleaned = cleaned.replace(/(?:లోన|లో|పై|में|पर)(?=\s|$)/g, " lo ").replace(/\s+/g, " ").trim();
    const fillerRe = /^(?:hey\s+(?:qadris|quadris)|qadris|quadris|bro|anna|bhai|yaar|mama|dost|please|plz|zara|konchem|ek\s+bar)\b[\s,:-]*/i;
    while (cleaned) {
      const next = cleaned.replace(fillerRe, "").trim();
      if (next === cleaned) break;
      cleaned = next;
    }
    const noteM = cleaned.match(/^(?:(?:open\s+)?(?:notepad|notes?(?:\s+app)?)\s+(?:lo|mein|pe|chesi|open\s+chesi|kholo|and|aur)?\s*)?(?:oka\s+|ek\s+)?note\s+(?:rayi|likho|banao|create\s+(?:cheyyi|karo)|save\s+(?:cheyyi|karo))\s*[:,-]?\s*(.+)$/i);
    if (noteM && noteM[1].trim()) return "create a note: " + noteM[1].trim();
    const mailM = cleaned.match(/^(?:(?:open\s+)?(?:gmail|mail|email)\s+(?:lo|pe|mein|chesi|open\s+chesi|kholo|khol\s+ke|and|aur)?\s*)?(?:(.+?)\s+(?:ki|ko|ke\s+liye)\s+)?(?:e?mail|mail)\s+(?:rayi|likho|bhejo|draft\s+(?:cheyyi|karo)|pampu)(?:\s+(?:about|regarding|saying|gurinchi|ke\s+baare\s+mein|:)\s*(.+))?[.!?]*$/i);
    if (mailM && mailM[2] && mailM[2].trim()) {
      const rec = (mailM[1] || "").trim();
      return "open gmail and draft a mail" + (rec ? " to " + rec : "") + " about " + mailM[2].trim();
    }
    const sitePatterns = [
      /^(?:open\s+|launch\s+)?(youtube|spotify|google|chrome|github|wikipedia|amazon|reddit)\s+(?:lo|lo\s+nundi|mein|me|par|pe|madhye|lo\s+poi|open\s+chesi|open\s+karke|khol\s+ke|kholo\s+aur)\s+(.+?)\s+(?:(search|play|find|listen|chalao|bajao|vetuku|pettu|chudu)(?:\s+(?:cheyyi|cheyi|chey|karo|kro))?)[.!?]*$/i,
      /^(?:open\s+)?([a-z0-9.\s]+?)\s+(?:open\s+)?(?:chesi|karke|kholo|open\s+karo)\s+(?:aur|and|tarvata|inkaa)?\s*(.+?)\s+(search|find|play|chalao|bajao|listen|chudu|pettu)\s*(?:cheyyi|cheyi|chey|karo|kro)?[.!?]*$/i,
      /^(?:open\s+)?([a-z0-9.\s]+?)\s+(?:lo|mein|me|par|pe|and|aur|chesi|karke)\s+(search|find|play|listen)\s+(?:for\s+)?(.+?)(?:\s+(?:cheyyi|cheyi|chey|karo|kro|pettu|chudu))?[.!?]*$/i,
      /^(?:(?:open|launch)\s+)?(youtube|spotify|google|chrome|github|wikipedia|amazon|reddit)\s+(?:(?:open|kholo)\s+)?(?:aur|and|then)?\s*(search|play|find|listen(?:\s+to)?)\s+(?:for\s+)?(.+?)(?:\s+(?:cheyyi|cheyi|chey|karo|kro|chalao|pettu))?[.!?]*$/i,
    ];
    for (let idx = 0; idx < sitePatterns.length; idx++) {
      const m = cleaned.match(sitePatterns[idx]);
      if (!m) continue;
      let site = "";
      let verb = "search";
      let q = "";
      if (idx <= 1) {
        site = m[1].trim();
        q = m[2].trim();
        verb = /^(?:play|chalao|bajao|listen)/i.test(m[3].trim()) ? "play" : "search";
      } else {
        site = m[1].trim();
        verb = /^(?:play|listen)/i.test(m[2].trim()) ? "play" : "search";
        q = m[3].trim();
      }
      if (site && q) return "open " + site + " and " + verb + " " + q;
    }
    const genSearch = cleaned.match(/^(.+?)\s+(?:gurinchi|ke\s+baare\s+mein|ka\s+meaning)?\s*(?:google\s+(?:lo|pe|mein)\s+)?search\s+(?:cheyyi|cheyi|chey|karo|kro)[.!?]*$/i);
    if (genSearch && genSearch[1].trim()) return "google " + genSearch[1].trim();
    const openTrailing = cleaned.match(/^(.+?)\s+(?:open(?:\s+(?:cheyyi|cheyi|chey|chesi|karo|kardena|kar\s+do|kiyo|kijiye))?|kholo|kholiye|khol\s+do|teruvu|chalu\s+karo)[.!?]*$/i);
    if (openTrailing && openTrailing[1].trim()) {
      const tgt = openTrailing[1].trim().replace(/\s+(?:ni|nu|ko|app)$/i, "").trim();
      if (tgt) return "open " + tgt;
    }
    return cleaned.replace(/\s+(?:cheyyi|cheyi|chey|karo|kro|please)$/i, "").trim() || cleaned;
  }

  const browserMedia = createBrowserMediaController();

  const ACCESS_SALT = "quadris-v1-access-salt";
  const ACCESS_SHA256_HEX = "d4a2b1f9e3b3907d0e947893aad36e4132b2c279e03868fd7989ea08423453fa";
  const PREVIEW_STORAGE_KEY = "quadris_preview_state_v2";
  const PREVIEW_UNLOCK_KEY = "quadris_unlocked_v1";
  const VERCEL_STORAGE_KEY = "quadris_vercel_state_v1";
  const DEVICE_PROFILE_KEY = "quadris_device_profile_v1";
  const DEVICE_CHECKED_KEY = "quadris_device_checked_v1";
  const DEFAULT_MOBILE_APPS_TEXT =
    "Phone=tel:\nMessages=sms:\nMail=mailto:\nWhatsApp=https://wa.me/\nYouTube=https://www.youtube.com\nInstagram=https://www.instagram.com\nSpotify=https://open.spotify.com\nMaps=https://maps.google.com\nGmail=https://mail.google.com\nTelegram=https://t.me/";
  const ALLOWED_MOBILE_SCHEMES = new Set([
    "http",
    "https",
    "tel",
    "sms",
    "mailto",
    "whatsapp",
    "tg",
    "spotify",
    "instagram",
    "youtube",
    "twitter",
    "uber",
    "phonepe",
    "paytmmp",
  ]);

  function hasAndroidBridge() {
    return Boolean(window.QuadrisAndroid && typeof window.QuadrisAndroid.scanInstalledApps === "function");
  }

  function parseAndroidJson(raw) {
    try {
      return raw ? JSON.parse(String(raw)) : null;
    } catch (_) {
      return null;
    }
  }

  function tryDraftEmailInAndroid(rawUrl) {
    if (!hasAndroidBridge() || typeof window.QuadrisAndroid.draftEmailIntent !== "function") {
      return false;
    }
    const raw = String(rawUrl || "").trim();
    let to = "";
    let subject = "";
    let body = "";
    if (/^mailto:/i.test(raw)) {
      const noScheme = raw.slice(7);
      const qIdx = noScheme.indexOf("?");
      to = decodeURIComponent(qIdx >= 0 ? noScheme.slice(0, qIdx) : noScheme);
      if (qIdx >= 0) {
        const params = new URLSearchParams(noScheme.slice(qIdx + 1));
        subject = params.get("subject") || "";
        body = params.get("body") || "";
      }
    } else if (/^https:\/\/mail\.google\.com\/mail\//i.test(raw)) {
      try {
        const u = new URL(raw);
        to = u.searchParams.get("to") || "";
        subject = u.searchParams.get("su") || "";
        body = u.searchParams.get("body") || "";
      } catch (_) {
        return false;
      }
    } else {
      return false;
    }
    const res = parseAndroidJson(window.QuadrisAndroid.draftEmailIntent(to, subject, body));
    return Boolean(res && res.ok);
  }

  function shouldTryAndroidNativeAppFirst(target) {
    const clean = String(target || "").trim().replace(/^["']|["']$/g, "");
    if (!clean) return false;
    if (/^https?:\/\//i.test(clean)) return false;
    if (/^[a-z0-9-]+(?:\.[a-z0-9-]+)+(?::\d{1,5})?(?:\/\S*)?$/i.test(clean)) return false;
    return true;
  }

  function tryOpenAndroidApp(target) {
    if (!hasAndroidBridge() || typeof window.QuadrisAndroid.openInstalledApp !== "function") {
      return null;
    }
    if (!shouldTryAndroidNativeAppFirst(target)) {
      return null;
    }
    const res = parseAndroidJson(window.QuadrisAndroid.openInstalledApp(String(target || "").trim()));
    return res && res.ok ? res : null;
  }

  function extractMemoryFactsJs(rawText) {
    const cleaned = String(rawText || "").trim();
    if (!cleaned || /\b(password|passwd|api[_-]?key|secret|token|pin|otp|cvv)\b/i.test(cleaned)) {
      return [];
    }
    const stopNames = new Set([
      "this", "that", "my", "the", "and", "here", "is", "are", "mail", "email",
      "send", "draft", "write", "open", "gmail", "to", "about", "for", "with", "his", "her", "their", "id"
    ]);
    const facts = new Map();
    const emailRe = /[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/g;
    const relRe = /\bmy\s+(friend|best\s+friend|boss|manager|mom|mother|dad|father|brother|sister|wife|husband|partner|teacher|sir|madam|colleague|client)\b(?:\s+([A-Za-z]{2,24}))?/gi;
    let m;
    while ((m = emailRe.exec(cleaned)) !== null) {
      const email = m[0].trim();
      const prefix = cleaned.slice(Math.max(0, m.index - 70), m.index).trim();
      let matchedRel = null;
      let rm;
      relRe.lastIndex = 0;
      while ((rm = relRe.exec(prefix)) !== null) matchedRel = rm;
      if (matchedRel) {
        const rel = matchedRel[1].trim().toLowerCase().replace(/\s+/g, " ");
        let personName = (matchedRel[2] || "").trim();
        if (stopNames.has(personName.toLowerCase())) personName = "";
        const relKey = "contact:my " + rel;
        const relLabel = "My " + rel.charAt(0).toUpperCase() + rel.slice(1) + (personName ? " (" + personName + ")" : "");
        facts.set(relKey, { key: relKey, label: relLabel, value: email });
        if (personName) {
          const nk = "contact:" + personName.toLowerCase();
          facts.set(nk, { key: nk, label: personName, value: email });
        }
        continue;
      }
      if (/(?:this\s+is\s+my|my\s+own|my)\s+(?:e?mail|mail)(?:\s+id)?(?:\s+is|:)?\s*$/i.test(prefix)) {
        facts.set("my_email", { key: "my_email", label: "My Email", value: email });
        continue;
      }
      const named = prefix.match(/\b([A-Za-z]{2,24})(?:'s)?\s+(?:e?mail|mail)(?:\s+id)?(?:\s+is|:)?\s*$/i);
      if (named && !stopNames.has(named[1].toLowerCase())) {
        const person = named[1].trim();
        facts.set("contact:" + person.toLowerCase(), { key: "contact:" + person.toLowerCase(), label: person, value: email });
      }
    }
    const phoneRe = /(?<!\d)(?:\+?\d{1,3}[\s-]?)?(?:\d[\s-]?){9,12}\d(?!\d)/g;
    let pm;
    while ((pm = phoneRe.exec(cleaned)) !== null) {
      const rawPhone = pm[0].trim();
      const plus = rawPhone.startsWith("+") ? "+" : "";
      const digits = rawPhone.replace(/\D/g, "");
      if (digits.length < 10 || digits.length > 15) continue;
      const phone = plus + digits;
      const prefix = cleaned.slice(Math.max(0, pm.index - 70), pm.index).trim();
      let matchedRel = null;
      let rm;
      relRe.lastIndex = 0;
      while ((rm = relRe.exec(prefix)) !== null) matchedRel = rm;
      if (matchedRel) {
        const rel = matchedRel[1].trim().toLowerCase().replace(/\s+/g, " ");
        let personName = (matchedRel[2] || "").trim();
        if (stopNames.has(personName.toLowerCase()) || /^(phone|number|mobile|contact|whatsapp)$/i.test(personName)) personName = "";
        const relKey = "phone:my " + rel;
        const relLabel = "My " + rel.charAt(0).toUpperCase() + rel.slice(1) + " Phone" + (personName ? " (" + personName + ")" : "");
        facts.set(relKey, { key: relKey, label: relLabel, value: phone });
        if (personName) facts.set("phone:" + personName.toLowerCase(), { key: "phone:" + personName.toLowerCase(), label: personName + " Phone", value: phone });
        continue;
      }
      if (/(?:this\s+is\s+my|my\s+own|my)\s+(?:phone|mobile|whatsapp|contact)?\s*(?:number|num|no)?(?:\s+is|:)?\s*$/i.test(prefix)) {
        facts.set("my_phone", { key: "my_phone", label: "My Phone Number", value: phone });
        continue;
      }
      const namedP = prefix.match(/\b([A-Za-z]{2,24})(?:'s)?\s+(?:phone|mobile|whatsapp|contact)?\s*(?:number|num|no)(?:\s+is|:)?\s*$/i);
      if (namedP && !stopNames.has(namedP[1].toLowerCase())) {
        const person = namedP[1].trim();
        facts.set("phone:" + person.toLowerCase(), { key: "phone:" + person.toLowerCase(), label: person + " Phone", value: phone });
        continue;
      }
      if (/\b(?:remember|save|store|keep|note|forever|whatsapp|number|phone|mobile|contact)\b/i.test(cleaned)) {
        facts.set("phone:saved", { key: "phone:saved", label: "Saved Phone Number", value: phone });
      }
    }
    const nameMatch = cleaned.match(/\bmy\s+name\s+is\s+([A-Za-z][A-Za-z\s]{1,30}?)(?:[.!,\n]|$)/i);
    if (nameMatch) {
      const uname = nameMatch[1].replace(/\s+/g, " ").trim();
      if (uname && !stopNames.has(uname.toLowerCase())) {
        facts.set("user_name", { key: "user_name", label: "User Name", value: uname });
      }
    }
    const remMatch = cleaned.match(/\b(?:remember|note\s+down|keep\s+in\s+mind|store\s+(?:this|that)|save\s+(?:this|that)|from\s+now\s+on|next\s+time)(?:\s+(?:this|that|it|forever|always))?[\s,:]+(.+)$/i);
    if (remMatch && remMatch[1] && remMatch[1].trim()) {
      let val = remMatch[1].trim().slice(0, 220);
      if (/^(?:forever|always|in\s+the\s+app|this\s+forever|this\s+forever\s+in\s+the\s+app)$/i.test(val)) val = cleaned.slice(0, 220);
      const slug = val.slice(0, 40).toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "") || "note";
      facts.set("fact:" + slug, { key: "fact:" + slug, label: "Remembered", value: val });
    } else if (/\bremember\b.*\bforever\b/i.test(cleaned)) {
      const slug = cleaned.slice(0, 40).toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "") || "note";
      facts.set("fact:" + slug, { key: "fact:" + slug, label: "Remembered", value: cleaned.slice(0, 220) });
    }
    const lessonMatch = cleaned.match(/\b(?:you\s+made\s+a\s+mistake|that\s+was\s+(?:wrong|a\s+mistake)|learn\s+from\s+(?:this|your\s+mistake)|don't\s+do|do\s+not\s+do|never\s+do|instead\s+of)\b(.+)$/i);
    if (lessonMatch && cleaned.length <= 260) {
      const lval = cleaned.slice(0, 220);
      const lslug = lval.slice(0, 40).toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "") || "lesson";
      facts.set("lesson:" + lslug, { key: "lesson:" + lslug, label: "Lesson Learned", value: lval });
    }
    return Array.from(facts.values());
  }

  function mergeMemoryFactsJs(existingList, newFacts) {
    const map = new Map();
    for (const item of Array.isArray(existingList) ? existingList : []) {
      if (item && item.key && item.value) map.set(String(item.key), { ...item });
    }
    for (const item of Array.isArray(newFacts) ? newFacts : []) {
      if (item && item.key && item.value) {
        map.set(String(item.key), { key: String(item.key), label: String(item.label || item.key), value: String(item.value), updated_at: new Date().toISOString() });
      }
    }
    return Array.from(map.values());
  }

  function resolveRecipientFromMemoryJs(hint, facts) {
    const clean = String(hint || "").trim().toLowerCase().replace(/[.,!?"']+$/g, "");
    if (!clean) return "";
    if (/^[^\s,;]+@[^\s,;]+\.[^\s,;]{2,}$/.test(clean)) return clean;
    const emailFacts = (Array.isArray(facts) ? facts : []).filter(
      (item) => item && /^[^\s,;]+@[^\s,;]+\.[^\s,;]{2,}$/.test(String(item.value || "").trim())
    );
    if (emailFacts.length === 0) return "";
    if (clean === "me" || clean === "myself" || clean === "my mail" || clean === "my email") {
      const mine = emailFacts.find((item) => item.key === "my_email");
      if (mine) return String(mine.value).trim();
    }
    const stripped = clean.startsWith("my ") ? clean.slice(3).trim() : clean;
    const directKeys = new Set(["contact:" + clean, "contact:my " + stripped, "contact:" + stripped]);
    for (const item of emailFacts) {
      if (directKeys.has(String(item.key || "").toLowerCase())) return String(item.value).trim();
    }
    for (const item of emailFacts) {
      const lbl = String(item.label || "").toLowerCase();
      const k = String(item.key || "").toLowerCase();
      if (stripped && (lbl.includes(stripped) || k.includes(stripped))) return String(item.value).trim();
    }
    return "";
  }

  function createSessionStoreHelpers(state, persistFn) {
    function ensureInitialized() {
      if (!Array.isArray(state.memoryFacts)) state.memoryFacts = [];
      if (!Array.isArray(state.sessions) || state.sessions.length === 0) {
        const now = new Date().toISOString();
        const legacyMsgs = Array.isArray(state.history) ? state.history : [];
        const firstUser = legacyMsgs.find((m) => m && m.role === "user");
        const autoTitle = firstUser ? String(firstUser.content || "").trim().split(/\s+/).slice(0, 6).join(" ").slice(0, 48) || "New Chat" : "New Chat";
        const id = "chat-" + Date.now().toString(36);
        state.sessions = [{ id, title: autoTitle, created_at: now, updated_at: now, messages: legacyMsgs }];
        state.activeSessionId = id;
      }
      if (!state.activeSessionId || !state.sessions.some((s) => s.id === state.activeSessionId)) {
        state.activeSessionId = state.sessions[0].id;
      }
    }

    function activeSession() {
      ensureInitialized();
      return state.sessions.find((s) => s.id === state.activeSessionId) || state.sessions[0];
    }

    function appendMessages(msgs) {
      ensureInitialized();
      const session = activeSession();
      const now = new Date().toISOString();
      if (state.settings.save_history_enabled) {
        for (const msg of msgs) {
          session.messages.push(msg);
          if (msg.role === "user" && session.title === "New Chat") {
            session.title = String(msg.content || "").trim().split(/\s+/).slice(0, 6).join(" ").slice(0, 48) || "New Chat";
          }
        }
        session.updated_at = now;
      }
      persistFn();
    }

    function syncAndroidMemory(factsList) {
      if (hasAndroidBridge() && typeof window.QuadrisAndroid.syncMemoryFacts === "function") {
        try {
          window.QuadrisAndroid.syncMemoryFacts(JSON.stringify(factsList || []));
        } catch (_) {}
      }
    }

    function learnFromText(rawText) {
      const learned = extractMemoryFactsJs(rawText);
      if (learned.length > 0 && state.settings.save_history_enabled) {
        state.memoryFacts = mergeMemoryFactsJs(state.memoryFacts, learned);
        syncAndroidMemory(state.memoryFacts);
        persistFn();
      }
      return learned;
    }

    function buildPastChatSummaries() {
      ensureInitialized();
      return state.sessions
        .filter((s) => s.id !== state.activeSessionId && Array.isArray(s.messages) && s.messages.length > 0)
        .slice(0, 12)
        .map((s) => ({
          id: s.id,
          title: s.title,
          summary: s.messages
            .slice(-8)
            .map((m) => `${m.role}: ${String(m.content || "").trim().slice(0, 140)}`)
            .join(" | "),
        }));
    }

    return {
      ensureInitialized,
      activeSession,
      appendMessages,
      learnFromText,
      buildPastChatSummaries,
      listChats() {
        ensureInitialized();
        return state.sessions
          .slice()
          .sort((a, b) => String(b.updated_at || "").localeCompare(String(a.updated_at || "")))
          .map((s) => ({
            id: s.id,
            title: s.title,
            created_at: s.created_at,
            updated_at: s.updated_at,
            message_count: Array.isArray(s.messages) ? s.messages.length : 0,
          }));
      },
      createNewChat(title = "New Chat") {
        ensureInitialized();
        const now = new Date().toISOString();
        const id = "chat-" + Date.now().toString(36) + "-" + Math.random().toString(36).slice(2, 6);
        const cleanTitle = String(title || "New Chat").trim().slice(0, 80) || "New Chat";
        const entry = { id, title: cleanTitle, created_at: now, updated_at: now, messages: [] };
        state.sessions.unshift(entry);
        state.activeSessionId = id;
        persistFn();
        return { ok: true, session_id: id, title: cleanTitle, messages: [] };
      },
      switchChat(sessionId) {
        ensureInitialized();
        const found = state.sessions.find((s) => s.id === sessionId);
        if (!found) return { ok: false, error: "Chat session not found." };
        state.activeSessionId = found.id;
        persistFn();
        return { ok: true, session_id: found.id, title: found.title, messages: found.messages || [] };
      },
      renameChat(sessionId, newTitle) {
        ensureInitialized();
        const clean = String(newTitle || "").trim().slice(0, 80);
        if (!clean) return { ok: false, error: "Chat title cannot be empty." };
        const found = state.sessions.find((s) => s.id === sessionId);
        if (!found) return { ok: false, error: "Chat session not found." };
        found.title = clean;
        found.updated_at = new Date().toISOString();
        persistFn();
        return { ok: true };
      },
      deleteChat(sessionId) {
        ensureInitialized();
        const idx = state.sessions.findIndex((s) => s.id === sessionId);
        if (idx < 0) return { ok: false, error: "Chat session not found." };
        state.sessions.splice(idx, 1);
        let switchedMsgs = null;
        if (state.activeSessionId === sessionId) {
          if (state.sessions.length > 0) {
            state.activeSessionId = state.sessions[0].id;
            switchedMsgs = state.sessions[0].messages || [];
          } else {
            const now = new Date().toISOString();
            const id = "chat-" + Date.now().toString(36);
            state.sessions = [{ id, title: "New Chat", created_at: now, updated_at: now, messages: [] }];
            state.activeSessionId = id;
            switchedMsgs = [];
          }
        }
        persistFn();
        return { ok: true, active_session_id: state.activeSessionId, messages: switchedMsgs };
      },
      rewindFromUserIndex(userMsgIndex) {
        ensureInitialized();
        const session = activeSession();
        const msgs = Array.isArray(session.messages) ? session.messages : [];
        const targetIdx = Number(userMsgIndex);
        if (!Number.isInteger(targetIdx) || targetIdx < 0) {
          return { ok: false, error: "Invalid message index." };
        }
        let seen = 0;
        let cutAt = -1;
        for (let i = 0; i < msgs.length; i++) {
          if (msgs[i] && msgs[i].role === "user") {
            if (seen === targetIdx) {
              cutAt = i;
              break;
            }
            seen += 1;
          }
        }
        if (cutAt >= 0) {
          session.messages = msgs.slice(0, cutAt);
          session.updated_at = new Date().toISOString();
          persistFn();
        }
        return { ok: true, messages: session.messages || [] };
      },
    };
  }

  function parseOfflineDraftEmailCommand(cleaned, memoryFacts = []) {
    const m = String(cleaned || "").match(
      /^(?:open\s+(?:gmail|mail|email)\s+(?:and\s+)?)?(?:draft|compose|write|send)\s+(?:an?\s+)?(?:e?mail|mail|message)(?:\s+(?:to|for)\s+(.+?))?(?:\s+(about|subject|regarding|saying|body|message|content|text|with(?:\s+text)?|:)\s+(.+))?[.!?]*$/i
    );
    if (!m) return null;
    const rawRec = (m[1] || "").trim().replace(/[.,]+$/, "");
    const sep = (m[2] || "").trim().toLowerCase();
    let body = (m[3] || "").trim();
    if ((sep === "about" || sep === "regarding") && /^that\s+/i.test(body)) {
      body = body.slice(5).trim();
    }
    const to = /^[^\s,;]+@[^\s,;]+$/.test(rawRec)
      ? rawRec
      : resolveRecipientFromMemoryJs(rawRec, memoryFacts);
    const subject = (sep === "about" || sep === "regarding") && body ? body.slice(0, 60).replace(/\.$/, "") : "Draft";
    if (!to && !body && !rawRec) {
      return { to: "", subject: "Draft", body: "" };
    }
    return { to, subject, body };
  }

  function parseOfflineCreateNoteCommand(cleaned) {
    const m = String(cleaned || "").match(
      /^(?:open\s+(?:notepad|notes?(?:\s+app)?)\s+(?:and\s+)?)?(?:create|write|make|save|add)\s+(?:a\s+)?(?:note|list)(?:\s+(?:named|titled|called)\s+([^:\-]+?))?(?:\s*[:\-]\s*|\s+(?:about|for|saying|with)\s+)(.+)$/i
    );
    if (!m || !m[2] || !m[2].trim()) return null;
    return {
      title: (m[1] || "").trim() || "Quadris Note",
      content: m[2].trim(),
    };
  }

  function isScanAppsCommand(cleaned) {
    return /^(?:scan|list|check|show)\s+(?:all\s+)?(?:my\s+)?(?:installed\s+)?(?:apps|applications|programs|devices)[.!?]*$/i.test(
      String(cleaned || "").trim()
    );
  }

  function openMobileOrWebTarget(rawUrl) {
    const target = String(rawUrl || "").trim();
    if (!target || /\s/.test(target)) return false;
    if (tryDraftEmailInAndroid(target)) {
      return true;
    }
    const colonIdx = target.indexOf(":");
    if (colonIdx <= 0) return false;
    const scheme = target.slice(0, colonIdx).toLowerCase();
    if (!ALLOWED_MOBILE_SCHEMES.has(scheme)) return false;
    if (scheme === "http" || scheme === "https") {
      const opened = window.open(target, "_blank", "noopener,noreferrer");
      if (!opened) {
        window.location.assign(target);
      }
      return true;
    }
    window.location.assign(target);
    return true;
  }

  function loadDeviceProfile() {
    try {
      const raw = localStorage.getItem(DEVICE_PROFILE_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch (_) {
      return null;
    }
  }

  function formatDeviceSummaryText(profile) {
    if (!profile) return "No device check run yet. Click Check Devices to scan permissions & audio hardware.";
    const lines = [];
    lines.push(`Checked: ${String(profile.checkedAt || "").slice(0, 19).replace("T", " ")}`);
    lines.push(`Platform: ${profile.platform || "Unknown"} · Touch: ${profile.touch ? "Yes" : "No"} · Screen: ${profile.screen || "-"}`);
    lines.push(`Mic Permission: ${profile.micPermission || "unknown"} · Microphones: ${profile.micCount || 0} · Speakers: ${profile.speakerCount || 0}`);
    if (profile.deviceNames && profile.deviceNames.length > 0) {
      lines.push(`Audio Devices: ${profile.deviceNames.join(", ")}`);
    }
    lines.push(`Speech Input: ${profile.speechSupported ? "Available" : "Unavailable"} · Notifications: ${profile.notifications || "unsupported"}`);
    if (profile.network) lines.push(`Network: ${profile.network}`);
    if (profile.battery) lines.push(`Battery: ${profile.battery}`);
    if (profile.installedApps && profile.installedApps.length > 0) {
      const appNames = profile.installedApps.slice(0, 25).map((item) => item.name).filter(Boolean);
      const extraCount = Math.max(0, (profile.installedAppCount || profile.installedApps.length) - appNames.length);
      lines.push(
        `Installed Android Apps (${profile.installedAppCount || profile.installedApps.length}): ` +
        appNames.join(", ") +
        (extraCount > 0 ? ` (+${extraCount} more)` : "")
      );
    }
    lines.push(
      profile.androidAppMode
        ? "Mobile App Mode: Android APK native PackageManager + Intents enabled."
        : "Mobile App Mode: browser links enabled (custom apps editable below)."
    );
    return lines.join("\n");
  }

  function refreshDeviceSummaryBox() {
    if (!deviceSummaryBox) return;
    deviceSummaryBox.textContent = formatDeviceSummaryText(loadDeviceProfile());
  }

  async function runMobileDeviceCheck(logFn) {
    const profile = {
      checkedAt: new Date().toISOString(),
      platform: (navigator.userAgentData && navigator.userAgentData.platform) || navigator.platform || "Web",
      touch: (navigator.maxTouchPoints || 0) > 0,
      screen: `${window.screen ? window.screen.width : 0}x${window.screen ? window.screen.height : 0}`,
      speechSupported: Boolean(window.SpeechRecognition || window.webkitSpeechRecognition),
      micPermission: "unavailable",
      micCount: 0,
      speakerCount: 0,
      deviceNames: [],
      installedAppCount: 0,
      installedApps: [],
      androidAppMode: hasAndroidBridge(),
      notifications: "Notification" in window ? Notification.permission : "unsupported",
      network: navigator.onLine
        ? navigator.connection && navigator.connection.effectiveType
          ? "online (" + navigator.connection.effectiveType + ")"
          : "online"
        : "offline",
      battery: "",
    };

    if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
      try {
        const probeStream = await navigator.mediaDevices.getUserMedia({ audio: true });
        profile.micPermission = "granted";
        for (const track of probeStream.getTracks()) track.stop();
      } catch (err) {
        profile.micPermission = err && err.name === "NotAllowedError" ? "denied" : "unavailable";
      }
    }

    if (navigator.mediaDevices && navigator.mediaDevices.enumerateDevices) {
      try {
        const devices = await navigator.mediaDevices.enumerateDevices();
        const names = [];
        for (const dev of devices) {
          if (dev.kind === "audioinput") profile.micCount += 1;
          if (dev.kind === "audiooutput") profile.speakerCount += 1;
          if ((dev.kind === "audioinput" || dev.kind === "audiooutput") && dev.label) {
            names.push(dev.label);
          }
        }
        profile.deviceNames = names.slice(0, 6);
      } catch (_) {}
    }

    if ("Notification" in window && Notification.permission === "default" && typeof Notification.requestPermission === "function") {
      try {
        profile.notifications = await Notification.requestPermission();
      } catch (_) {}
    }

    if (typeof navigator.getBattery === "function") {
      try {
        const bat = await navigator.getBattery();
        profile.battery = `${Math.round((bat.level || 0) * 100)}%${bat.charging ? " (charging)" : ""}`;
      } catch (_) {}
    }

    if (hasAndroidBridge()) {
      const scan = parseAndroidJson(window.QuadrisAndroid.scanInstalledApps());
      if (scan && scan.ok && Array.isArray(scan.apps)) {
        profile.installedApps = scan.apps.slice(0, 500);
        profile.installedAppCount = Number(scan.count || scan.apps.length || 0);
      }
    }

    try {
      localStorage.setItem(DEVICE_PROFILE_KEY, JSON.stringify(profile));
      localStorage.setItem(DEVICE_CHECKED_KEY, "true");
    } catch (_) {}
    refreshDeviceSummaryBox();

    let summaryLine =
      `Device check complete: ${profile.platform}, Touch=${profile.touch ? "Yes" : "No"}, ` +
      `Mic=${profile.micPermission} (${profile.micCount} input, ${profile.speakerCount} output). `;
    if (profile.androidAppMode) {
      const previewNames = profile.installedApps.slice(0, 20).map((item) => item.name).filter(Boolean);
      const remainder = Math.max(0, profile.installedAppCount - previewNames.length);
      summaryLine +=
        `These are the total ${profile.installedAppCount} installed apps on your device: ` +
        (previewNames.length > 0 ? previewNames.join(", ") : "None detected") +
        (remainder > 0 ? ` (and ${remainder} more).` : ".");
    } else {
      summaryLine += "Note: browsers cannot list private installed phone apps, so built-in and custom mobile app links are enabled.";
    }

    if (typeof logFn === "function") {
      logFn("device_check", "ok", summaryLine);
    }
    return { profile, summaryLine };
  }

  function shareOrDownloadNote(title, content) {
    const cleanTitle = String(title || "Quadris Note").trim() || "Quadris Note";
    const cleanBody = String(content || "").trim();
    if (!cleanBody) return;
    if (hasAndroidBridge() && typeof window.QuadrisAndroid.createNoteIntent === "function") {
      const res = parseAndroidJson(window.QuadrisAndroid.createNoteIntent(cleanTitle, cleanBody));
      if (res && res.ok) {
        return;
      }
    }
    if (navigator.share) {
      navigator.share({ title: cleanTitle, text: `${cleanTitle}\n\n${cleanBody}` }).catch(() => {});
      return;
    }
    try {
      const safeName = cleanTitle.replace(/[^A-Za-z0-9._-]+/g, "_").replace(/^[._]+|[._]+$/g, "") || "quadris_note";
      const blob = new Blob([`${cleanTitle}\n\n${cleanBody}\n`], { type: "text/plain;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = safeName + ".txt";
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    } catch (_) {}
  }

  function showDevicePromptIfFirstVisit() {
    if (hasPyWebView() || hasAndroidBridge() || !deviceCheckModal) return;
    try {
      if (localStorage.getItem(DEVICE_CHECKED_KEY)) return;
    } catch (_) {}
    if (!authGate.classList.contains("hidden")) return;
    deviceCheckModal.classList.remove("hidden");
  }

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
        cloud_model: "",
        router_model: "",
        allowed_folders: ["~/Desktop", "~/Documents", "~/Downloads"],
        allowed_apps_text: "Notepad=notepad.exe\nCalculator=calc.exe\nChrome=chrome.exe",
        allowed_mobile_apps_text: DEFAULT_MOBILE_APPS_TEXT,
        speech_language: "auto",
        history_limit: 20,
        cloud_request_limit: 1000,
        save_history_enabled: true,
      },
      sessions: [],
      activeSessionId: null,
      memoryFacts: [],
      routines: [],
      reminders: [],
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
          sessions: Array.isArray(parsed.sessions) ? parsed.sessions : [],
          activeSessionId: parsed.activeSessionId || null,
          memoryFacts: Array.isArray(parsed.memoryFacts) ? parsed.memoryFacts : [],
          routines: Array.isArray(parsed.routines) ? parsed.routines : [],
          reminders: Array.isArray(parsed.reminders) ? parsed.reminders : [],
          actionLog: Array.isArray(parsed.actionLog) ? parsed.actionLog : [],
        };
      } catch (_) {
        return structuredClone(defaults);
      }
    }

    const state = loadStored();
    state.unlocked = localStorage.getItem(PREVIEW_UNLOCK_KEY) === "true";
    state.timers = [];

    function persist() {
      try {
        localStorage.setItem(
          PREVIEW_STORAGE_KEY,
          JSON.stringify({
            settings: state.settings,
            sessions: state.sessions,
            activeSessionId: state.activeSessionId,
            memoryFacts: state.memoryFacts,
            routines: state.routines || [],
            reminders: state.reminders || [],
            actionLog: state.actionLog,
          })
        );
      } catch (_) {}
    }

    const store = createSessionStoreHelpers(state, persist);
    store.ensureInitialized();

    function mergeSharedAndroidBarMessages() {
      if (!hasAndroidBridge() || typeof window.QuadrisAndroid.getSharedChatHistory !== "function") {
        return false;
      }
      const shared = parseAndroidJson(window.QuadrisAndroid.getSharedChatHistory());
      if (!Array.isArray(shared) || shared.length === 0) return false;
      const active = store.activeSession();
      const existingKeys = new Set(
        (active.messages || []).map((m) => `${m.role}|${m.timestamp || ""}|${String(m.content || "").trim()}`)
      );
      const fresh = [];
      for (const msg of shared) {
        if (!msg || !msg.content || (msg.role !== "user" && msg.role !== "assistant")) continue;
        const ts = String(msg.timestamp || "");
        const key = `${msg.role}|${ts}|${String(msg.content).trim()}`;
        if (existingKeys.has(key)) continue;
        existingKeys.add(key);
        fresh.push({ timestamp: ts || new Date().toISOString(), role: msg.role, content: String(msg.content) });
      }
      if (fresh.length === 0) return false;
      store.appendMessages(fresh);
      return true;
    }

    mergeSharedAndroidBarMessages();
    window.quadrisSyncSharedBarChat = () => {
      if (mergeSharedAndroidBarMessages() && state.unlocked) {
        renderHistory(store.activeSession().messages || []);
        scheduleQuietCloudSync();
      }
    };

    function modelLabel() {
      if (state.settings.ai_provider === "ollama") {
        return "Ollama (" + (state.settings.ollama_model || "not set") + ")";
      }
      if (state.settings.ai_provider === "cloud") {
        return state.settings.cloud_model ? "Cloud (" + state.settings.cloud_model + ")" : "Multi-Model Nemotron Router";
      }
      return "Offline Rules";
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

    return {
      async get_initial_state() {
        const active = store.activeSession();
        return {
          unlocked: state.unlocked,
          model_label: modelLabel(),
          cloud_active: state.settings.ai_provider === "cloud",
          status: "Ready",
          speech_language: state.settings.speech_language || "auto",
          save_history_enabled: state.settings.save_history_enabled,
          action_log: state.unlocked ? state.actionLog : [],
          active_session_id: state.unlocked ? active.id : null,
          active_messages: state.unlocked ? active.messages || [] : [],
        };
      },
      async unlock_app(password) {
        const digest = sha256Hex(ACCESS_SALT + ":" + String(password || ""));
        if (digest !== ACCESS_SHA256_HEX) {
          return { ok: false, message: "Incorrect password." };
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
      async resolve_confirmation() {
        return { ok: true };
      },
      async send_message(text) {
        if (!state.unlocked) return { ok: false, error: "Locked. Enter your password first." };
        const rawInput = String(text || "").trim();
        const priorMessages = (store.activeSession().messages || []).slice();
        const retryResolved = resolveRetryCommandJs(rawInput, priorMessages, state.lastCommand);
        if (isRetryCommandJs(rawInput) && !retryResolved) {
          const noTaskMsg = "There is no previous failed or recent command to repeat yet. Tell me what task to run.";
          store.appendMessages([
            { timestamp: new Date().toISOString(), role: "user", content: rawInput },
            { timestamp: new Date().toISOString(), role: "assistant", content: noTaskMsg },
          ]);
          setTaskSteps(rawInput, [{ label: "Step 1: Check previous command", status: "error", detail: noTaskMsg }]);
          window.quadrisOnEvent({ type: "busy", busy: false });
          window.quadrisOnEvent({ type: "chat_message", sender: "Quadris", text: noTaskMsg, is_error: true });
          window.quadrisOnEvent({ type: "status", status: "Ready" });
          return { ok: true };
        }
        const effectiveInput = retryResolved || rawInput;
        if (!isRetryCommandJs(effectiveInput)) {
          state.lastCommand = effectiveInput;
        }
        const learnedNow = store.learnFromText(effectiveInput);
        store.appendMessages([{ timestamp: new Date().toISOString(), role: "user", content: rawInput }]);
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
          telegram: "https://t.me/",
          phone: "tel:",
          dialer: "tel:",
          call: "tel:",
          messages: "sms:",
          sms: "sms:",
          mail: "mailto:",
          email: "mailto:",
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

        function matchCustomMobileApp(target) {
          const lookup = target.trim().replace(/^["']|["']$/g, "").replace(/\s+app$/i, "").toLowerCase();
          const lines = String(state.settings.allowed_mobile_apps_text || DEFAULT_MOBILE_APPS_TEXT).split(/\r?\n/);
          for (const line of lines) {
            const idx = line.indexOf("=");
            if (idx <= 0) continue;
            const appName = line.slice(0, idx).trim();
            const rawTarget = line.slice(idx + 1).trim();
            if (appName.toLowerCase() === lookup && rawTarget) {
              return { name: appName, url: rawTarget };
            }
          }
          return null;
        }

        function matchPreviewWebsite(target) {
          let s = target.trim().replace(/^["']|["']$/g, "");
          s = s.replace(/^the\s+/i, "").replace(/\s+(?:website|site|page|app)$/i, "").trim();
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

        function matchPreviewSiteSearch(rawText) {
          const endpoints = {
            spotify: (q) => "https://open.spotify.com/search/" + encodeURIComponent(q),
            youtube: (q) => "https://www.youtube.com/results?search_query=" + encodeURIComponent(q),
            google: (q) => "https://www.google.com/search?q=" + encodeURIComponent(q),
            chrome: (q) => "https://www.google.com/search?q=" + encodeURIComponent(q),
            github: (q) => "https://github.com/search?q=" + encodeURIComponent(q),
            wikipedia: (q) => "https://en.wikipedia.org/w/index.php?search=" + encodeURIComponent(q),
            reddit: (q) => "https://www.reddit.com/search/?q=" + encodeURIComponent(q),
            amazon: (q) => "https://www.amazon.in/s?k=" + encodeURIComponent(q),
          };
          const patterns = [
            /^(?:open|launch|go\s+to|visit)\s+([a-z0-9.\s]+?)\s+(?:and|then)\s+(?:search(?:\s+for)?|find|look\s+up|play|listen\s+to)\s+(.+?)[.!?]*$/i,
            /^(?:search(?:\s+(?:on|in))?|play(?:\s+(?:on|in))?|listen(?:\s+to)?(?:\s+(?:on|in))?)\s+(spotify|youtube|google|github|wikipedia|reddit|amazon)\s+(?:for\s+)?(.+?)[.!?]*$/i,
          ];
          for (const re of patterns) {
            const m = rawText.match(re);
            if (!m) continue;
            const site = m[1]
              .trim()
              .replace(/^the\s+/i, "")
              .replace(/\s+(?:website|site|app)$/i, "")
              .replace(/\.(?:com|org|in)$/i, "")
              .toLowerCase();
            const q = m[2].trim();
            if (endpoints[site] && q) return endpoints[site](q);
          }
          const rev = rawText.match(
            /^(?:search(?:\s+for)?|find|play|listen\s+to)\s+(.+?)\s+(?:on|in)\s+(spotify|youtube|google|github|wikipedia|reddit|amazon)[.!?]*$/i
          );
          if (rev && rev[1].trim()) {
            const fn = endpoints[rev[2].trim().toLowerCase()];
            if (fn) return fn(rev[1].trim());
          }
          return null;
        }

        const timer = setTimeout(async () => {
          const cleaned = stripPolite(normalizeMultilingualCommandJs(effectiveInput));
          const lower = cleaned.toLowerCase();
          const offlineKnowledge = answerQuadrisQuestionOfflineJs(cleaned);
          let reply = "";
          let isError = false;

          const siteSearchUrl = matchPreviewSiteSearch(cleaned);
          const draftEmailReq = parseOfflineDraftEmailCommand(cleaned, state.memoryFacts);
          const createNoteReq = parseOfflineCreateNoteCommand(cleaned);
          const visitMatch = cleaned.match(/^(?:go\s+to|visit|browse(?:\s+to)?)\s+(.+?)[.!?]*$/i);
          const openMatch = cleaned.match(/^(?:open|launch|start)(?:\s+up)?\s+(.+?)[.!?]*$/i);
          const webMatch = cleaned.match(/^(?:web\s+search(?:\s+for)?|search\s+(?:the\s+web|online)(?:\s+for)?|google)\s+(.+?)[.!?]*$/i);
          const fileMatch = cleaned.match(/^(?:search\s+files(?:\s+for)?|find\s+files?(?:\s+named)?)\s+(.+?)[.!?]*$/i);
          const folderMatch = cleaned.match(/^(?:create|make)(?:\s+a)?\s+(?:folder|directory)(?:\s+at|\s+named)?\s+(.+?)[.!?]*$/i);

          const greetingStripped = cleaned.replace(/^(?:hi+|hello+|helo+|hey+|yo|namaste)(?:\s+(?:quadris|bro))?[\s,!?.]+/i, "").trim();

          if (/^(?:hi+|hello+|helo+|hey+|yo|namaste|good\s+(?:morning|afternoon|evening|night))(?:[\s,!?.]+(?:quadris|bro|there|assistant|mate|buddy|friend|sir))?[\s,!?.]*$/i.test(cleaned)) {
            reply = "Hello! How can I help you today?";
          } else if (/^(?:how\s+are\s+you|how\s+r\s+u|whats\s+up|what's\s+up)(?:[\s,!?.]+(?:quadris|bro))?[?!.,\s]*$/i.test(greetingStripped || cleaned)) {
            reply = "Doing well and ready to help. What do you need?";
          } else if (/^(?:who\s+are\s+you|what\s+is\s+your\s+name)[?!.,\s]*$/i.test(greetingStripped || cleaned)) {
            reply = "I am Quadris, your assistant.";
          } else if (/^(?:what\s+can\s+you\s+do|help|commands)[?!.,\s]*$/i.test(greetingStripped || cleaned)) {
            reply = "I can answer questions, open apps and websites, draft emails, create notes, search the web, and manage device tasks.";
          } else if (/^(?:thanks|thank\s+you|thx)[!.,?\s]*$/i.test(cleaned)) {
            reply = "You are welcome.";
          } else if (offlineKnowledge) {
            reply = offlineKnowledge;
          } else if (parseSaveRoutineJs(cleaned)) {
            const rt = parseSaveRoutineJs(cleaned);
            state.routines = (state.routines || []).filter((r) => r.id !== rt.id);
            state.routines.push(rt);
            persist();
            reply = "Saved routine '" + rt.name + "' (" + rt.steps.length + " step(s)): " + rt.steps.join(", ");
            window.quadrisOnEvent({ type: "routines_updated", routines: state.routines });
          } else if (parseReminderJs(cleaned)) {
            const rem = parseReminderJs(cleaned);
            state.reminders = state.reminders || [];
            state.reminders.push(rem);
            persist();
            reply = "Reminder set: '" + rem.title + "' at " + rem.due_at.slice(0, 16).replace("T", " ") + ".";
            window.quadrisOnEvent({ type: "reminders_updated", reminders: state.reminders });
          } else if (parseRunRoutineJs(cleaned)) {
            const reqName = parseRunRoutineJs(cleaned).toLowerCase();
            const found = (state.routines || []).find(
              (r) => String(r.name || "").toLowerCase() === reqName || String(r.name || "").toLowerCase().includes(reqName)
            );
            if (!found) {
              reply = "No saved routine matched '" + reqName + "'.";
              isError = true;
            } else {
              reply = "Running routine '" + found.name + "' (" + found.steps.length + " step(s)).";
              setTimeout(() => runRoutineStepsSequential(found.steps), 250);
            }
          } else if (hasAndroidBridge() && isMultiStepAndroidTaskJs(cleaned) && typeof window.QuadrisAndroid.runMobileTask === "function") {
            const androidRun = parseAndroidJson(window.QuadrisAndroid.runMobileTask(effectiveInput));
            if (androidRun && androidRun.ok) {
              pushLog("mobile_task", "ok", androidRun.message || "Started Android task: " + effectiveInput);
              reply = androidRun.message || "Running task on your Android screen: " + effectiveInput;
            } else {
              pushLog("mobile_task", "error", (androidRun && androidRun.error) || "Could not start Android task.");
              reply = (androidRun && androidRun.error) || "Could not start Android task.";
              isError = true;
            }
          } else if (isScanAppsCommand(cleaned)) {
            const scanResult = await runMobileDeviceCheck(pushLog);
            reply = scanResult.summaryLine;
          } else if (draftEmailReq) {
            if (hasAndroidBridge() && typeof window.QuadrisAndroid.draftEmailIntent === "function") {
              const androidDraft = parseAndroidJson(
                window.QuadrisAndroid.draftEmailIntent(
                  draftEmailReq.to,
                  draftEmailReq.subject,
                  draftEmailReq.body
                )
              );
              if (androidDraft && androidDraft.ok) {
                pushLog("draft_email", "ok", androidDraft.message || "Opened Android email draft.");
                reply = androidDraft.message || "Opened pre-filled email draft on your device.";
              } else {
                pushLog("draft_email", "error", (androidDraft && androidDraft.error) || "Could not open email app.");
                reply = (androidDraft && androidDraft.error) || "Could not open an email app on this device.";
                isError = true;
              }
            } else {
              const draftUrl =
                "https://mail.google.com/mail/?view=cm&fs=1&to=" +
                encodeURIComponent(draftEmailReq.to) +
                "&su=" +
                encodeURIComponent(draftEmailReq.subject) +
                "&body=" +
                encodeURIComponent(draftEmailReq.body);
              openMobileOrWebTarget(draftUrl);
              pushLog("draft_email", "ok", "Opened Gmail compose link.");
              reply = "Opened pre-filled email draft in Gmail.";
            }
            setTaskSteps(text, [
              { label: "Step 1: Parse email recipient, subject, and body", status: isError ? "error" : "done", detail: text },
              { label: "Step 2: Open Gmail / mail draft", status: isError ? "error" : "done", detail: reply },
            ]);
          } else if (createNoteReq) {
            shareOrDownloadNote(createNoteReq.title, createNoteReq.content);
            pushLog("create_note", "ok", "Created note '" + createNoteReq.title + "'");
            reply = "Created note '" + createNoteReq.title + "':\n\n" + createNoteReq.content;
            setTaskSteps(text, [
              { label: "Step 1: Extract note title and items", status: "done", detail: createNoteReq.title },
              { label: "Step 2: Save or share note", status: "done", detail: createNoteReq.content },
            ]);
          } else if (siteSearchUrl) {
            openMobileOrWebTarget(siteSearchUrl);
            pushLog("open_website", "ok", "Opened " + siteSearchUrl);
            reply = "Opened " + siteSearchUrl + ".";
            setTaskSteps(text, [
              { label: "Step 1: Build site search URL", status: "done", detail: siteSearchUrl },
              { label: "Step 2: Open target in app/browser", status: "done", detail: reply },
            ]);
          } else if (visitMatch && matchPreviewWebsite(visitMatch[1])) {
            const url = matchPreviewWebsite(visitMatch[1]);
            openMobileOrWebTarget(url);
            pushLog("open_website", "ok", "Opened " + url);
            reply = "Opened " + url + ".";
            setTaskSteps(text, [{ label: "Step 1: Open website", status: "done", detail: url }]);
          } else if (openMatch) {
            const target = openMatch[1].trim();
            const androidApp = tryOpenAndroidApp(target);
            const mobileApp = androidApp ? null : matchCustomMobileApp(target);
            const appName = androidApp || mobileApp ? null : matchPreviewApp(target);
            const siteUrl = androidApp || mobileApp || appName ? null : matchPreviewWebsite(target);
            if (androidApp) {
              pushLog("open_mobile_app", "ok", "Opened " + androidApp.app + " (" + androidApp.packageName + ")");
              setTaskSteps(text, [{ label: "Step 1: Launch Android app " + androidApp.app, status: "done", detail: androidApp.packageName }]);
              reply = "Opened " + androidApp.app + " on your device.";
            } else if (mobileApp) {
              const allowBrowser = isExplicitBrowserRequestJs(text) || (await askLocalConfirm("Allow opening browser for " + mobileApp.name + "?\n\n" + mobileApp.url));
              if (allowBrowser && openMobileOrWebTarget(mobileApp.url)) {
                pushLog("open_mobile_app", "ok", "Opened " + mobileApp.name + " (" + mobileApp.url + ")");
                reply = "Opening " + mobileApp.name + " (" + mobileApp.url + ").";
              } else {
                pushLog("open_mobile_app", "cancelled", "Blocked browser launch without permission.");
                reply = "Cancelled opening browser for " + mobileApp.name + ".";
              }
            } else if (appName) {
              pushLog("open_application", "ok", "Verified desktop app: " + appName + " (desktop mode launches app).");
              reply = appName + " runs when launched from desktop python main.py.";
            } else if (siteUrl) {
              const allowSite = isExplicitBrowserRequestJs(text) || (await askLocalConfirm("Allow opening browser for:\n\n" + siteUrl));
              if (allowSite && openMobileOrWebTarget(siteUrl)) {
                pushLog("open_website", "ok", "Opened " + siteUrl);
                reply = "Opened " + siteUrl + ".";
              } else {
                pushLog("open_website", "cancelled", "Blocked browser launch without permission.");
                reply = "Cancelled opening browser for " + siteUrl + ".";
              }
            } else {
              pushLog("open_application", "blocked", "Blocked unapproved target: " + target);
              reply = "'" + target + "' is not configured in Mobile App Links, desktop apps, or valid websites.";
              isError = true;
            }
            setTaskSteps(text, [{ label: "Step 1: Open " + target, status: isError ? "error" : "done", detail: reply }]);
          } else if (webMatch) {
            const q = webMatch[1].trim();
            const url = "https://www.google.com/search?q=" + encodeURIComponent(q);
            window.open(url, "_blank", "noopener,noreferrer");
            pushLog("web_search", "ok", "Searched web for '" + q + "'.");
            reply = "Opened web search for '" + q + "'.";
          } else if (fileMatch) {
            pushLog("search_files", "ok", "Checked allowed folders.");
            reply = "File search runs locally in desktop mode.";
          } else if (folderMatch || lower.includes("create_folder")) {
            const folderPath = folderMatch ? folderMatch[1].trim() : "Documents/QuadrisDemo";
            const ok = await askLocalConfirm("Allow Quadris to create folder?\n\nPath: " + folderPath);
            if (!ok) {
              pushLog("create_folder", "cancelled", "Cancelled by user.");
              reply = "Cancelled folder creation.";
            } else {
              pushLog("create_folder", "ok", "Confirmed folder action for " + folderPath);
              reply = "Confirmed folder '" + folderPath + "' (disk writes run in desktop mode).";
            }
          } else if (learnedNow.length > 0) {
            const summary = learnedNow.map((f) => `${f.label}: ${f.value}`).join(", ");
            pushLog("memory_save", "ok", "Remembered: " + summary);
            reply = "Remembered across chats: " + summary + ".";
          } else {
            const reason = lastPingError ? " (" + lastPingError + ")" : "";
            if (hasAndroidBridge()) {
              reply =
                "Cloud AI server is not connected yet. Open Settings -> Mobile Apps & Detected Devices, paste your Vercel URL into Android Cloud Server URL, and tap Save. Meanwhile direct commands like 'open WhatsApp', 'open Spotify and play Kalyani', 'scan installed apps', 'draft mail...', and 'create a note: ...' work offline.";
            } else if (window.location && window.location.protocol === "https:") {
              reply =
                "Cloud AI backend could not be reached" +
                reason +
                ". Verify your Vercel deployment has /api/ping working (Root Directory empty) and reload.";
            } else {
              reply =
                "Python backend not connected" +
                reason +
                ". Start python3 main.py --web --port 8091 and reload.";
            }
            isError = true;
          }

          if (!siteSearchUrl && !draftEmailReq && !createNoteReq && !(visitMatch && matchPreviewWebsite(visitMatch[1])) && !openMatch) {
            setTaskSteps(text, [{
              label: "Step 1: " + (isError ? "Command blocked or backend disconnected" : "Complete request"),
              status: isError ? "error" : "done",
              detail: reply,
            }]);
          }

          store.appendMessages([{ timestamp: new Date().toISOString(), role: "assistant", content: reply }]);
          window.quadrisOnEvent({ type: "busy", busy: false });
          window.quadrisOnEvent({ type: "chat_message", sender: "Quadris", text: reply, is_error: isError });
          window.quadrisOnEvent({ type: "status", status: isError ? "Error" : "Ready" });
        }, 200);
        state.timers.push(timer);
        return { ok: true };
      },
      async toggle_microphone() {
        if (!state.unlocked) return { ok: false, error: "Locked." };
        return browserMedia.toggleMic();
      },
      async stop_all() {
        for (const t of state.timers) clearTimeout(t);
        state.timers = [];
        browserMedia.stopAllMedia();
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
          cloud_active: state.settings.ai_provider === "cloud",
          save_history_enabled: state.settings.save_history_enabled,
        });
        return { ok: true };
      },
      async get_saved_history() {
        return state.unlocked ? store.activeSession().messages || [] : [];
      },
      async list_chats() {
        return state.unlocked ? store.listChats() : [];
      },
      async create_new_chat(title = "New Chat") {
        if (!state.unlocked) return { ok: false, error: "Locked." };
        return store.createNewChat(title);
      },
      async switch_chat(sessionId) {
        if (!state.unlocked) return { ok: false, error: "Locked." };
        return store.switchChat(sessionId);
      },
      async rename_chat(sessionId, newTitle) {
        if (!state.unlocked) return { ok: false, error: "Locked." };
        return store.renameChat(sessionId, newTitle);
      },
      async delete_chat(sessionId) {
        if (!state.unlocked) return { ok: false, error: "Locked." };
        return store.deleteChat(sessionId);
      },
      async get_memories() {
        return state.unlocked ? state.memoryFacts || [] : [];
      },
      async delete_memory(key) {
        if (!state.unlocked) return { ok: false };
        state.memoryFacts = (state.memoryFacts || []).filter((item) => item.key !== key);
        persist();
        return { ok: true };
      },
      async list_routines() {
        return state.unlocked ? state.routines || [] : [];
      },
      async save_routine(name, steps) {
        if (!state.unlocked) return { ok: false, error: "Locked." };
        const cleanName = String(name || "").trim();
        const stepArr = Array.isArray(steps)
          ? steps.map((s) => String(s).trim()).filter(Boolean)
          : String(steps || "").split(/[;\n]/).map((s) => s.trim()).filter(Boolean);
        if (!cleanName || stepArr.length === 0) return { ok: false, error: "Name and steps are required." };
        const id = cleanName.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "").slice(0, 48) || "routine";
        const entry = { id, name: cleanName, steps: stepArr.slice(0, 12), updated_at: new Date().toISOString() };
        state.routines = (state.routines || []).filter((r) => r.id !== id);
        state.routines.push(entry);
        persist();
        return { ok: true, routine: entry, routines: state.routines };
      },
      async delete_routine(id) {
        if (!state.unlocked) return { ok: false };
        state.routines = (state.routines || []).filter((r) => r.id !== id);
        persist();
        return { ok: true, routines: state.routines };
      },
      async list_reminders() {
        return state.unlocked ? state.reminders || [] : [];
      },
      async add_reminder(title, dueAt) {
        if (!state.unlocked) return { ok: false, error: "Locked." };
        const cleanTitle = String(title || "").trim();
        const cleanDue = String(dueAt || "").trim();
        if (!cleanTitle || !cleanDue) return { ok: false, error: "Title and time are required." };
        const entry = {
          id: "rem_" + Date.now().toString(36) + Math.random().toString(36).slice(2, 6),
          title: cleanTitle.slice(0, 160),
          due_at: new Date(cleanDue).toISOString(),
          done: false,
          updated_at: new Date().toISOString(),
        };
        state.reminders = state.reminders || [];
        state.reminders.push(entry);
        persist();
        return { ok: true, reminder: entry, reminders: state.reminders };
      },
      async complete_reminder(id, done = true) {
        if (!state.unlocked) return { ok: false };
        state.reminders = (state.reminders || []).map((r) =>
          r.id === id ? { ...r, done: Boolean(done), updated_at: new Date().toISOString() } : r
        );
        persist();
        return { ok: true, reminders: state.reminders };
      },
      async delete_reminder(id) {
        if (!state.unlocked) return { ok: false };
        state.reminders = (state.reminders || []).filter((r) => r.id !== id);
        persist();
        return { ok: true, reminders: state.reminders };
      },
      async rewind_chat_from_message(userMsgIndex) {
        if (!state.unlocked) return { ok: false, error: "Locked." };
        return store.rewindFromUserIndex(userMsgIndex);
      },
      async request_delete_history() {
        if (!state.unlocked) return { ok: false };
        const ok = await askLocalConfirm("Delete all messages in current chat?");
        if (!ok) return { ok: false };
        const active = store.activeSession();
        const count = (active.messages || []).length;
        active.messages = [];
        persist();
        window.quadrisOnEvent({
          type: "chat_message",
          sender: "Quadris",
          text: "Deleted " + count + " saved message(s).",
          is_error: false,
        });
        return { ok: true };
      },
      async get_settings() {
        const used = (store.activeSession().messages || []).length;
        const hLimit = Math.max(1, Number(state.settings.history_limit || 20));
        const hUsedPct = Math.min(100, Number(((used / hLimit) * 100).toFixed(1)));
        const hRemPct = Number(Math.max(0, 100 - hUsedPct).toFixed(1));
        const cLimit = Math.max(1, Number(state.settings.cloud_request_limit || 1000));
        return {
          ...state.settings,
          usage_limits: {
            cloud: {
              used: 0,
              limit: cLimit,
              remaining: cLimit,
              used_pct: 0,
              remaining_pct: 100,
              total_units: 0,
              source: "local_budget",
            },
            history: {
              used,
              limit: hLimit,
              remaining: Math.max(0, hLimit - used),
              used_pct: hUsedPct,
              remaining_pct: hRemPct,
            },
          },
        };
      },
      async reset_cloud_usage() {
        return { ok: true, usage_limits: (await this.get_settings()).usage_limits };
      },
      async test_connection(payload) {
        if (payload.ai_provider === "ollama" && !String(payload.ollama_model || "").trim()) {
          return { ok: false, message: "Enter an Ollama model name first." };
        }
        if (payload.ai_provider === "cloud") {
          return { ok: false, message: "Connect Python backend (python3 main.py --web --port 8091) to test Cloud AI." };
        }
        if (payload.ai_provider === "mock") {
          return { ok: true, message: "Offline rules mode is ready." };
        }
        return { ok: true, message: "Validated " + payload.ollama_model + "." };
      },
      async save_settings_form(payload) {
        if (!Array.isArray(payload.allowed_folders) || payload.allowed_folders.length === 0) {
          return { ok: false, message: "Enter at least one allowed folder." };
        }
        const { session_api_key: _ak, session_supabase_key: _sk, ...safePayload } = payload;
        Object.assign(state.settings, safePayload);
        persist();
        window.quadrisOnEvent({
          type: "state",
          model_label: modelLabel(),
          cloud_active: state.settings.ai_provider === "cloud",
          save_history_enabled: state.settings.save_history_enabled,
        });
        return { ok: true };
      },
      async sync_with_cloud() {
        return { ok: false, error: "Connect Python backend or Vercel site to sync with Supabase." };
      },
    };
  }

  function createPythonWebBridge(apiBase = "") {
    let eventSource = null;
    let eventsReadyPromise = null;

    function ensureEvents() {
      if (eventSource && eventSource.readyState !== EventSource.CLOSED) {
        return eventsReadyPromise || Promise.resolve();
      }
      eventSource = new EventSource(apiBase + "/api/events");
      eventsReadyPromise = new Promise((resolve) => {
        let settled = false;
        const finish = () => {
          if (!settled) {
            settled = true;
            resolve();
          }
        };
        const timer = setTimeout(finish, 500);
        eventSource.onopen = () => {
          clearTimeout(timer);
          finish();
        };
        eventSource.onmessage = (evt) => {
          if (!evt.data) return;
          try {
            window.quadrisOnEvent(JSON.parse(evt.data));
          } catch (_) {}
        };
        eventSource.onerror = () => {
          clearTimeout(timer);
          finish();
          if (eventSource && eventSource.readyState === EventSource.CLOSED) {
            eventSource = null;
            eventsReadyPromise = null;
          }
        };
      });
      return eventsReadyPromise;
    }

    async function callRpc(method, args = []) {
      try {
        const resp = await fetch(apiBase + "/api/call", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ method, args }),
        });
        let payload = null;
        try {
          payload = await resp.json();
        } catch (_) {
          return { ok: false, error: "Invalid server response (HTTP " + resp.status + ")." };
        }
        if (!resp.ok || !payload || !payload.ok) {
          return { ok: false, error: (payload && payload.error) || "Request failed (HTTP " + resp.status + ")." };
        }
        return payload.result;
      } catch (err) {
        return {
          ok: false,
          error: "Could not reach Python backend: " + (err && err.message ? err.message : "connection error"),
        };
      }
    }

    return {
      connectEvents: ensureEvents,
      async get_initial_state() {
        await ensureEvents();
        return callRpc("get_initial_state");
      },
      async unlock_app(password) {
        await ensureEvents();
        return callRpc("unlock_app", [password]);
      },
      async lock_app() {
        browserMedia.stopAllMedia();
        return callRpc("lock_app");
      },
      async resolve_confirmation(confirmId, approved) {
        return callRpc("resolve_confirmation", [confirmId, approved]);
      },
      async send_message(text) {
        await ensureEvents();
        return callRpc("send_message", [text]);
      },
      async toggle_microphone() {
        if (window.SpeechRecognition || window.webkitSpeechRecognition) {
          return browserMedia.toggleMic();
        }
        return callRpc("toggle_microphone");
      },
      async stop_all() {
        browserMedia.stopAllMedia();
        return callRpc("stop_all");
      },
      async set_save_history(enabled) {
        return callRpc("set_save_history", [enabled]);
      },
      async get_saved_history() {
        return callRpc("get_saved_history");
      },
      async list_chats() {
        return callRpc("list_chats");
      },
      async create_new_chat(title = "New Chat") {
        return callRpc("create_new_chat", [title]);
      },
      async switch_chat(sessionId) {
        return callRpc("switch_chat", [sessionId]);
      },
      async rename_chat(sessionId, newTitle) {
        return callRpc("rename_chat", [sessionId, newTitle]);
      },
      async delete_chat(sessionId) {
        return callRpc("delete_chat", [sessionId]);
      },
      async get_memories() {
        return callRpc("get_memories");
      },
      async delete_memory(key) {
        return callRpc("delete_memory", [key]);
      },
      async rewind_chat_from_message(userMsgIndex) {
        return callRpc("rewind_chat_from_message", [userMsgIndex]);
      },
      async request_delete_history() {
        return callRpc("request_delete_history");
      },
      async get_settings() {
        return callRpc("get_settings");
      },
      async reset_cloud_usage() {
        return callRpc("reset_cloud_usage");
      },
      async test_connection(payload) {
        return callRpc("test_connection", [payload]);
      },
      async save_settings_form(payload) {
        return callRpc("save_settings_form", [payload]);
      },
      async sync_with_cloud(creds = {}) {
        return callRpc("sync_with_cloud", [creds]);
      },
      async list_routines() {
        return callRpc("list_routines");
      },
      async save_routine(name, steps) {
        return callRpc("save_routine", [name, steps]);
      },
      async delete_routine(id) {
        return callRpc("delete_routine", [id]);
      },
      async list_reminders() {
        return callRpc("list_reminders");
      },
      async add_reminder(title, dueAt) {
        return callRpc("add_reminder", [title, dueAt]);
      },
      async complete_reminder(id, done = true) {
        return callRpc("complete_reminder", [id, done]);
      },
      async delete_reminder(id) {
        return callRpc("delete_reminder", [id]);
      },
    };
  }

  function createVercelWebBridge(apiBase, pingInfo) {
    const defaults = {
      settings: {
        ai_provider: pingInfo && pingInfo.cloud_key_configured ? "cloud" : "mock",
        ollama_model: "",
        cloud_model: (pingInfo && pingInfo.default_cloud_model) || "",
        router_model: (pingInfo && pingInfo.router_model) || "",
        allowed_folders: ["~/Desktop", "~/Documents", "~/Downloads"],
        allowed_apps_text: "Notepad=notepad.exe\nCalculator=calc.exe\nChrome=chrome.exe",
        allowed_mobile_apps_text: DEFAULT_MOBILE_APPS_TEXT,
        speech_language: "auto",
        history_limit: 20,
        cloud_request_limit: 1000,
        save_history_enabled: true,
      },
      history: [],
      sessions: [],
      activeSessionId: null,
      memoryFacts: [],
      routines: [],
      reminders: [],
      actionLog: [],
      cloudUsage: { requests_used: 0, total_units: 0 },
    };

    function loadStored() {
      try {
        const raw = localStorage.getItem(VERCEL_STORAGE_KEY);
        if (!raw) return structuredClone(defaults);
        const parsed = JSON.parse(raw);
        return {
          settings: { ...defaults.settings, ...(parsed.settings || {}) },
          history: Array.isArray(parsed.history) ? parsed.history : [],
          sessions: Array.isArray(parsed.sessions) ? parsed.sessions : [],
          activeSessionId: parsed.activeSessionId || null,
          memoryFacts: Array.isArray(parsed.memoryFacts) ? parsed.memoryFacts : [],
          routines: Array.isArray(parsed.routines) ? parsed.routines : [],
          reminders: Array.isArray(parsed.reminders) ? parsed.reminders : [],
          actionLog: Array.isArray(parsed.actionLog) ? parsed.actionLog : [],
          cloudUsage: { ...defaults.cloudUsage, ...(parsed.cloudUsage || {}) },
        };
      } catch (_) {
        return structuredClone(defaults);
      }
    }

    const state = loadStored();
    state.unlocked = localStorage.getItem(PREVIEW_UNLOCK_KEY) === "true";

    function persist() {
      try {
        localStorage.setItem(
          VERCEL_STORAGE_KEY,
          JSON.stringify({
            settings: state.settings,
            sessions: state.sessions,
            activeSessionId: state.activeSessionId,
            memoryFacts: state.memoryFacts,
            routines: state.routines || [],
            reminders: state.reminders || [],
            actionLog: state.actionLog,
            cloudUsage: state.cloudUsage,
          })
        );
      } catch (_) {}
    }

    const store = createSessionStoreHelpers(state, persist);
    store.ensureInitialized();

    function mergeSharedAndroidBarMessages() {
      if (!hasAndroidBridge() || typeof window.QuadrisAndroid.getSharedChatHistory !== "function") {
        return false;
      }
      const shared = parseAndroidJson(window.QuadrisAndroid.getSharedChatHistory());
      if (!Array.isArray(shared) || shared.length === 0) return false;
      const active = store.activeSession();
      const existingKeys = new Set(
        (active.messages || []).map((m) => `${m.role}|${m.timestamp || ""}|${String(m.content || "").trim()}`)
      );
      const fresh = [];
      for (const msg of shared) {
        if (!msg || !msg.content || (msg.role !== "user" && msg.role !== "assistant")) continue;
        const ts = String(msg.timestamp || "");
        const key = `${msg.role}|${ts}|${String(msg.content).trim()}`;
        if (existingKeys.has(key)) continue;
        existingKeys.add(key);
        fresh.push({ timestamp: ts || new Date().toISOString(), role: msg.role, content: String(msg.content) });
      }
      if (fresh.length === 0) return false;
      store.appendMessages(fresh);
      return true;
    }

    mergeSharedAndroidBarMessages();
    window.quadrisSyncSharedBarChat = () => {
      if (mergeSharedAndroidBarMessages() && state.unlocked) {
        renderHistory(store.activeSession().messages || []);
        scheduleQuietCloudSync();
      }
    };

    function modelLabel() {
      if (state.settings.ai_provider === "cloud") {
        return state.settings.cloud_model ? "Cloud (" + state.settings.cloud_model + ")" : "Multi-Model Nemotron Router";
      }
      return "Offline Rules";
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

    async function callVercelRpc(method, args = []) {
      try {
        const resp = await fetch(apiBase + "/api/call", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ method, args }),
        });
        let payload = null;
        try {
          payload = await resp.json();
        } catch (_) {
          return { ok: false, error: "Invalid server response (HTTP " + resp.status + ")." };
        }
        if (!resp.ok || !payload || !payload.ok) {
          return { ok: false, error: (payload && payload.error) || "Request failed (HTTP " + resp.status + ")." };
        }
        return payload.result;
      } catch (err) {
        return {
          ok: false,
          error: "Could not reach Vercel API: " + (err && err.message ? err.message : "connection error"),
        };
      }
    }

    function buildUsageLimits() {
      const hLimit = Math.max(1, Number(state.settings.history_limit || 20));
      const hUsed = Math.min(hLimit, (store.activeSession().messages || []).length);
      const hUsedPct = Math.min(100, Number(((hUsed / hLimit) * 100).toFixed(1)));
      const hRemPct = Number(Math.max(0, 100 - hUsedPct).toFixed(1));
      const cLimit = Math.max(1, Number(state.settings.cloud_request_limit || 1000));
      const cUsed = Number(state.cloudUsage.requests_used || 0);
      const cUsedPct = Math.min(100, Number(((cUsed / cLimit) * 100).toFixed(1)));
      const cRemPct = Number(Math.max(0, 100 - cUsedPct).toFixed(1));
      return {
        cloud: {
          used: cUsed,
          limit: cLimit,
          remaining: Math.max(0, cLimit - cUsed),
          used_pct: cUsedPct,
          remaining_pct: cRemPct,
          total_units: Number(state.cloudUsage.total_units || 0),
          source: "local_budget",
        },
        history: {
          used: hUsed,
          limit: hLimit,
          remaining: Math.max(0, hLimit - hUsed),
          used_pct: hUsedPct,
          remaining_pct: hRemPct,
        },
      };
    }

    return {
      async get_initial_state() {
        const active = store.activeSession();
        return {
          unlocked: state.unlocked,
          model_label: modelLabel(),
          cloud_active: state.settings.ai_provider === "cloud",
          status: "Ready",
          speech_language: state.settings.speech_language || "auto",
          save_history_enabled: state.settings.save_history_enabled,
          action_log: state.unlocked ? state.actionLog : [],
          active_session_id: state.unlocked ? active.id : null,
          active_messages: state.unlocked ? active.messages || [] : [],
        };
      },
      async unlock_app(password) {
        const res = await callVercelRpc("unlock_app", [password]);
        if (res && res.ok) {
          state.unlocked = true;
          try {
            localStorage.setItem(PREVIEW_UNLOCK_KEY, "true");
          } catch (_) {}
          window.quadrisOnEvent({ type: "auth", unlocked: true });
          window.quadrisOnEvent({ type: "action_log", entries: state.actionLog });
        }
        return res;
      },
      async lock_app() {
        browserMedia.stopAllMedia();
        state.unlocked = false;
        try {
          localStorage.removeItem(PREVIEW_UNLOCK_KEY);
        } catch (_) {}
        window.quadrisOnEvent({ type: "auth", unlocked: false });
        return { ok: true, unlocked: false };
      },
      async resolve_confirmation() {
        return { ok: true };
      },
      async send_message(text) {
        if (!state.unlocked) return { ok: false, error: "Locked. Enter your password first." };
        const rawInput = String(text || "").trim();
        const priorMessages = (store.activeSession().messages || []).slice();
        const retryResolved = resolveRetryCommandJs(rawInput, priorMessages, state.lastCommand);
        if (isRetryCommandJs(rawInput) && !retryResolved) {
          const noTaskMsg = "There is no previous command in this chat yet. Tell me what task you want me to run.";
          store.appendMessages([
            { timestamp: new Date().toISOString(), role: "user", content: rawInput },
            { timestamp: new Date().toISOString(), role: "assistant", content: noTaskMsg },
          ]);
          setTaskSteps(rawInput, [{ label: "Step 1: Check previous task", status: "error", detail: noTaskMsg }]);
          window.quadrisOnEvent({ type: "busy", busy: false });
          window.quadrisOnEvent({ type: "chat_message", sender: "Quadris", text: noTaskMsg, is_error: true });
          window.quadrisOnEvent({ type: "status", status: "Ready" });
          return { ok: true };
        }
        const effectiveText = retryResolved || rawInput;
        if (!isRetryCommandJs(effectiveText)) {
          state.lastCommand = effectiveText;
        }
        const rawTrimmed = normalizeMultilingualCommandJs(effectiveText);
        store.learnFromText(effectiveText);
        if (hasAndroidBridge()) {
          if (isScanAppsCommand(rawTrimmed)) {
            const scanResult = await runMobileDeviceCheck(pushLog);
            setTaskSteps(effectiveText, [{ label: "Step 1: Scan installed device apps", status: "done", detail: scanResult.summaryLine }]);
            store.appendMessages([
              { timestamp: new Date().toISOString(), role: "user", content: rawInput },
              { timestamp: new Date().toISOString(), role: "assistant", content: scanResult.summaryLine },
            ]);
            window.quadrisOnEvent({ type: "busy", busy: false });
            window.quadrisOnEvent({ type: "chat_message", sender: "Quadris", text: scanResult.summaryLine, is_error: false });
            window.quadrisOnEvent({ type: "status", status: "Ready" });
            return { ok: true };
          }
          if (isMultiStepAndroidTaskJs(rawTrimmed) && typeof window.QuadrisAndroid.runMobileTask === "function") {
            const runRes = parseAndroidJson(window.QuadrisAndroid.runMobileTask(effectiveText));
            const okRun = Boolean(runRes && runRes.ok);
            const runReply = (runRes && (runRes.message || runRes.error)) || (okRun ? "Running Android task." : "Android task failed.");
            pushLog("mobile_task", okRun ? "ok" : "error", runReply);
            setTaskSteps(effectiveText, [{ label: "Step 1: Run Android app task", status: okRun ? "done" : "error", detail: runReply }]);
            store.appendMessages([
              { timestamp: new Date().toISOString(), role: "user", content: rawInput },
              { timestamp: new Date().toISOString(), role: "assistant", content: runReply },
            ]);
            window.quadrisOnEvent({ type: "busy", busy: false });
            window.quadrisOnEvent({ type: "chat_message", sender: "Quadris", text: runReply, is_error: !okRun });
            window.quadrisOnEvent({ type: "status", status: okRun ? "Ready" : "Error" });
            return { ok: true };
          }
          const directOpenMatch = rawTrimmed.match(/^(?:open|launch|start)(?:\s+up)?\s+(.+?)[.!?]*$/i);
          if (directOpenMatch && !/\s+(?:and|then)\s+(?:search|find|play|listen|draft|compose|write|create|make|click|tap|type|edit)\b/i.test(rawTrimmed)) {
            const androidApp = tryOpenAndroidApp(directOpenMatch[1].trim());
            if (androidApp) {
              const openedReply = "Opened " + androidApp.app + " on your device.";
              pushLog("open_mobile_app", "ok", "Opened " + androidApp.app + " (" + androidApp.packageName + ")");
              setTaskSteps(effectiveText, [{ label: "Step 1: Launch Android app " + androidApp.app, status: "done", detail: androidApp.packageName }]);
              store.appendMessages([
                { timestamp: new Date().toISOString(), role: "user", content: rawInput },
                { timestamp: new Date().toISOString(), role: "assistant", content: openedReply },
              ]);
              window.quadrisOnEvent({ type: "busy", busy: false });
              window.quadrisOnEvent({ type: "chat_message", sender: "Quadris", text: openedReply, is_error: false });
              window.quadrisOnEvent({ type: "status", status: "Ready" });
              return { ok: true };
            }
          }
        }
        const hLimit = Math.max(1, Number(state.settings.history_limit || 20));
        const recentHistory = priorMessages
          .slice(-hLimit)
          .map((item) => ({ role: item.role, content: item.content }));
        const vercelSettings = { ...state.settings, routines: state.routines || [], reminders: state.reminders || [] };
        if (isAndroidPermGateMode()) {
          refreshAndroidPermissionsSnapshot();
          vercelSettings.device_mode = currentDeviceMode;
        }
        if (isScreenQuestionJs(effectiveText)) {
          if (hasAndroidBridge() && typeof window.QuadrisAndroid.captureScreenContext === "function") {
            const cap = parseAndroidJson(window.QuadrisAndroid.captureScreenContext());
            if (!cap || !cap.ok) {
              const capErr = (cap && cap.error) || "Grant the one-time Accessibility permission in Menu -> Devices so I can see your screen.";
              store.appendMessages([
                { timestamp: new Date().toISOString(), role: "user", content: rawInput },
                { timestamp: new Date().toISOString(), role: "assistant", content: capErr },
              ]);
              setTaskSteps(effectiveText, [{ label: "Step 1: Read screen context", status: "error", detail: capErr }]);
              window.quadrisOnEvent({ type: "busy", busy: false });
              window.quadrisOnEvent({ type: "chat_message", sender: "Quadris", text: capErr, is_error: true });
              window.quadrisOnEvent({ type: "status", status: "Ready" });
              return { ok: true };
            }
            vercelSettings.screen_context = cap;
          } else {
            const webMsg = "Web browsers block permanent screen access. Open the downloaded Quadris Android APK or Windows app, grant permission once during setup, and I can see your screen anytime without asking again.";
            store.appendMessages([
              { timestamp: new Date().toISOString(), role: "user", content: rawInput },
              { timestamp: new Date().toISOString(), role: "assistant", content: webMsg },
            ]);
            setTaskSteps(effectiveText, [{ label: "Step 1: Check screen capability", status: "blocked", detail: webMsg }]);
            window.quadrisOnEvent({ type: "busy", busy: false });
            window.quadrisOnEvent({ type: "chat_message", sender: "Quadris", text: webMsg, is_error: false });
            window.quadrisOnEvent({ type: "status", status: "Ready" });
            return { ok: true };
          }
        }
        const res = await callVercelRpc("send_message", [
          effectiveText,
          recentHistory,
          vercelSettings,
          state.memoryFacts || [],
          store.buildPastChatSummaries(),
        ]);
        window.quadrisOnEvent({ type: "busy", busy: false });

        if (!res || !res.ok) {
          const errText = (res && (res.error || res.message)) || "Request failed.";
          store.appendMessages([
            { timestamp: new Date().toISOString(), role: "user", content: rawInput },
            { timestamp: new Date().toISOString(), role: "assistant", content: errText },
          ]);
          setTaskSteps(effectiveText, [{ label: "Step 1: Cloud request failed", status: "error", detail: errText }]);
          window.quadrisOnEvent({ type: "chat_message", sender: "Quadris", text: errText, is_error: true });
          window.quadrisOnEvent({ type: "status", status: "Error" });
          return { ok: true };
        }

        if (Array.isArray(res.learned_facts) && res.learned_facts.length > 0 && state.settings.save_history_enabled) {
          state.memoryFacts = mergeMemoryFactsJs(state.memoryFacts, res.learned_facts);
          if (hasAndroidBridge() && typeof window.QuadrisAndroid.syncMemoryFacts === "function") {
            try {
              window.QuadrisAndroid.syncMemoryFacts(JSON.stringify(state.memoryFacts));
            } catch (_) {}
          }
          persist();
        }

        if (Array.isArray(res.tool_events) && res.tool_events.length > 0) {
          const steps = res.tool_events.map((evt, idx) => ({
            label: "Step " + (idx + 1) + ": " + (evt.tool || "action"),
            status: evt.status === "blocked" ? "blocked" : evt.status === "error" ? "error" : "done",
            detail: evt.detail || "",
          }));
          setTaskSteps(text, steps);
        } else {
          setTaskSteps(text, [{ label: "Step 1: Respond to request", status: "done", detail: String(res.reply || "").slice(0, 140) }]);
        }
        if (Array.isArray(res.tool_events)) {
          for (const evt of res.tool_events) {
            pushLog(evt.tool || "tool", evt.status || "ok", evt.detail || "");
          }
        }
        if (res.usage && Number(res.usage.requests_used || 0) > 0) {
          state.cloudUsage.requests_used = Number(state.cloudUsage.requests_used || 0) + Number(res.usage.requests_used || 1);
          state.cloudUsage.total_units = Number(state.cloudUsage.total_units || 0) + Number(res.usage.total_units || 0);
        }
        if (Array.isArray(res.action_urls)) {
          for (const actionUrl of res.action_urls) {
            const isBrowserUrl = /^https?:\/\//i.test(String(actionUrl || "").trim());
            if (isBrowserUrl && !isExplicitBrowserRequestJs(effectiveText)) {
              const allowBrowser = await askLocalConfirm("Allow opening browser for:\n\n" + actionUrl);
              if (!allowBrowser) {
                pushLog("open_website", "cancelled", "Blocked browser launch without permission.");
                continue;
              }
            }
            openMobileOrWebTarget(actionUrl);
          }
        }
        if (Array.isArray(res.created_notes)) {
          for (const note of res.created_notes) {
            shareOrDownloadNote(note.title, note.content);
          }
        }
        if (res.routine_saved && res.routine_saved.id) {
          state.routines = (state.routines || []).filter((r) => r.id !== res.routine_saved.id);
          state.routines.push(res.routine_saved);
          persist();
          window.quadrisOnEvent({ type: "routines_updated", routines: state.routines });
        }
        if (res.created_reminder && res.created_reminder.id) {
          state.reminders = state.reminders || [];
          state.reminders.push(res.created_reminder);
          persist();
          window.quadrisOnEvent({ type: "reminders_updated", reminders: state.reminders });
        }
        if (Array.isArray(res.run_routine_steps) && res.run_routine_steps.length > 0) {
          setTimeout(() => runRoutineStepsSequential(res.run_routine_steps), 250);
        }
        if (res.open_modal === "routines" && routinesModal) {
          setTimeout(async () => {
            await renderRoutinesModalContent();
            routinesModal.classList.remove("hidden");
          }, 120);
        }
        const replyText = String(res.reply || "");
        const replyDiagrams = Array.isArray(res.diagrams) ? res.diagrams : [];
        store.appendMessages([
          { timestamp: new Date().toISOString(), role: "user", content: rawInput },
          { timestamp: new Date().toISOString(), role: "assistant", content: replyText },
        ]);
        window.quadrisOnEvent({
          type: "chat_message",
          sender: "Quadris",
          text: replyText,
          is_error: false,
          diagrams: replyDiagrams,
        });
        window.quadrisOnEvent({ type: "status", status: "Ready" });
        scheduleQuietCloudSync();
        return { ok: true };
      },
      async toggle_microphone() {
        if (!state.unlocked) return { ok: false, error: "Locked." };
        return browserMedia.toggleMic();
      },
      async stop_all() {
        browserMedia.stopAllMedia();
        window.quadrisOnEvent({ type: "confirm_close" });
        window.quadrisOnEvent({ type: "busy", busy: false });
        window.quadrisOnEvent({ type: "status", status: "Ready" });
        return { ok: true };
      },
      async set_save_history(enabled) {
        state.settings.save_history_enabled = Boolean(enabled);
        persist();
        return { ok: true };
      },
      async get_saved_history() {
        return state.unlocked ? store.activeSession().messages || [] : [];
      },
      async list_chats() {
        return state.unlocked ? store.listChats() : [];
      },
      async create_new_chat(title = "New Chat") {
        if (!state.unlocked) return { ok: false, error: "Locked." };
        return store.createNewChat(title);
      },
      async switch_chat(sessionId) {
        if (!state.unlocked) return { ok: false, error: "Locked." };
        return store.switchChat(sessionId);
      },
      async rename_chat(sessionId, newTitle) {
        if (!state.unlocked) return { ok: false, error: "Locked." };
        return store.renameChat(sessionId, newTitle);
      },
      async delete_chat(sessionId) {
        if (!state.unlocked) return { ok: false, error: "Locked." };
        return store.deleteChat(sessionId);
      },
      async get_memories() {
        return state.unlocked ? state.memoryFacts || [] : [];
      },
      async delete_memory(key) {
        if (!state.unlocked) return { ok: false };
        state.memoryFacts = (state.memoryFacts || []).filter((item) => item.key !== key);
        persist();
        return { ok: true };
      },
      async list_routines() {
        return state.unlocked ? state.routines || [] : [];
      },
      async save_routine(name, steps) {
        if (!state.unlocked) return { ok: false, error: "Locked." };
        const cleanName = String(name || "").trim();
        const stepArr = Array.isArray(steps)
          ? steps.map((s) => String(s).trim()).filter(Boolean)
          : String(steps || "").split(/[;\n]/).map((s) => s.trim()).filter(Boolean);
        if (!cleanName || stepArr.length === 0) return { ok: false, error: "Name and steps are required." };
        const id = cleanName.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "").slice(0, 48) || "routine";
        const entry = { id, name: cleanName, steps: stepArr.slice(0, 12), updated_at: new Date().toISOString() };
        state.routines = (state.routines || []).filter((r) => r.id !== id);
        state.routines.push(entry);
        persist();
        scheduleQuietCloudSync();
        return { ok: true, routine: entry, routines: state.routines };
      },
      async delete_routine(id) {
        if (!state.unlocked) return { ok: false };
        state.routines = (state.routines || []).filter((r) => r.id !== id);
        persist();
        scheduleQuietCloudSync();
        return { ok: true, routines: state.routines };
      },
      async list_reminders() {
        return state.unlocked ? state.reminders || [] : [];
      },
      async add_reminder(title, dueAt) {
        if (!state.unlocked) return { ok: false, error: "Locked." };
        const cleanTitle = String(title || "").trim();
        const cleanDue = String(dueAt || "").trim();
        if (!cleanTitle || !cleanDue) return { ok: false, error: "Title and time are required." };
        const entry = {
          id: "rem_" + Date.now().toString(36) + Math.random().toString(36).slice(2, 6),
          title: cleanTitle.slice(0, 160),
          due_at: new Date(cleanDue).toISOString(),
          done: false,
          updated_at: new Date().toISOString(),
        };
        state.reminders = state.reminders || [];
        state.reminders.push(entry);
        persist();
        scheduleQuietCloudSync();
        return { ok: true, reminder: entry, reminders: state.reminders };
      },
      async complete_reminder(id, done = true) {
        if (!state.unlocked) return { ok: false };
        state.reminders = (state.reminders || []).map((r) =>
          r.id === id ? { ...r, done: Boolean(done), updated_at: new Date().toISOString() } : r
        );
        persist();
        scheduleQuietCloudSync();
        return { ok: true, reminders: state.reminders };
      },
      async delete_reminder(id) {
        if (!state.unlocked) return { ok: false };
        state.reminders = (state.reminders || []).filter((r) => r.id !== id);
        persist();
        scheduleQuietCloudSync();
        return { ok: true, reminders: state.reminders };
      },
      async rewind_chat_from_message(userMsgIndex) {
        if (!state.unlocked) return { ok: false, error: "Locked." };
        return store.rewindFromUserIndex(userMsgIndex);
      },
      async request_delete_history() {
        const ok = await askLocalConfirm("Delete all messages in current chat?");
        if (!ok) return { ok: false };
        const active = store.activeSession();
        const count = (active.messages || []).length;
        active.messages = [];
        persist();
        window.quadrisOnEvent({
          type: "chat_message",
          sender: "Quadris",
          text: "Deleted " + count + " saved message(s).",
          is_error: false,
        });
        return { ok: true };
      },
      async get_settings() {
        return {
          ...state.settings,
          cloud_key_configured: Boolean(pingInfo && pingInfo.cloud_key_configured) || Boolean(state.settings.session_api_key),
          supabase_configured: Boolean(pingInfo && pingInfo.supabase_configured) || Boolean(state.settings.supabase_url && sessionSupabaseKey),
          usage_limits: buildUsageLimits(),
        };
      },
      async reset_cloud_usage() {
        state.cloudUsage = { requests_used: 0, total_units: 0 };
        persist();
        return { ok: true, usage_limits: buildUsageLimits() };
      },
      async test_connection(payload) {
        return callVercelRpc("test_connection", [payload]);
      },
      async save_settings_form(payload) {
        const { session_api_key: _ak, session_supabase_key: _sk, ...safePayload } = payload;
        Object.assign(state.settings, safePayload);
        persist();
        window.quadrisOnEvent({
          type: "state",
          model_label: modelLabel(),
          cloud_active: state.settings.ai_provider === "cloud",
          save_history_enabled: state.settings.save_history_enabled,
        });
        return { ok: true };
      },
      async sync_with_cloud(creds = {}) {
        const effectiveCreds = {
          supabase_url: creds.supabase_url || state.settings.supabase_url || "",
          supabase_key: creds.supabase_key || sessionSupabaseKey || "",
          supabase_sync_id: creds.supabase_sync_id || state.settings.supabase_sync_id || "quadris_primary",
        };
        const res = await callVercelRpc(
          "sync_with_cloud",
          [
            {
              sessions: state.sessions || [],
              memory_facts: state.memoryFacts || [],
              routines: state.routines || [],
              reminders: state.reminders || [],
            },
            effectiveCreds,
          ]
        );
        if (!res || !res.ok) {
          return res || { ok: false, error: "Supabase sync failed." };
        }
        if (Array.isArray(res.sessions) && res.sessions.length > 0) {
          state.sessions = res.sessions;
          if (!state.sessions.some((s) => s.id === state.activeSessionId)) {
            state.activeSessionId = state.sessions[0].id;
          }
        }
        if (Array.isArray(res.memory_facts)) {
          state.memoryFacts = res.memory_facts;
        }
        if (Array.isArray(res.routines)) {
          state.routines = res.routines;
        }
        if (Array.isArray(res.reminders)) {
          state.reminders = res.reminders;
        }
        persist();
        return { ok: true, ...res };
      },
      logDeviceScan(tool, status, detail) {
        pushLog(tool, status, detail);
      },
    };
  }

  const previewBridge = createPreviewBridge();
  let pythonWebBridge = null;
  let vercelWebBridge = null;

  function hasPyWebView() {
    return Boolean(window.pywebview && window.pywebview.api);
  }

  function api() {
    if (hasPyWebView()) return window.pywebview.api;
    if (pythonWebBridge) return pythonWebBridge;
    if (vercelWebBridge) return vercelWebBridge;
    return previewBridge;
  }

  const DEFAULT_WINDOWS_PERM_ITEMS = [
    {
      key: "microphone",
      title: "Microphone & Voice",
      description: "Allow push-to-talk and hands-free voice commands.",
      granted: false,
    },
    {
      key: "cursor_accessibility",
      title: "Cursor & UI Accessibility",
      description: "Allow visible cursor movement, clicks, and typing in apps when you ask.",
      granted: false,
    },
    {
      key: "screen_fallback",
      title: "See Screen & Screenshots",
      description: "Allow reading active screen controls and RAM-only screenshots on non-password screens.",
      granted: false,
    },
    {
      key: "floating_bar",
      title: "Floating Bottom Command Bar",
      description: "Allow an always-on-top bottom command bar across desktop windows.",
      granted: false,
    },
    {
      key: "apps_folders",
      title: "Installed Apps & Allowed Folders",
      description: "Allow scanning installed apps and creating files inside allowed folders.",
      granted: false,
    },
    {
      key: "notifications",
      title: "Reminder Alerts & Notifications",
      description: "Allow scheduled reminder notifications and status alerts.",
      granted: false,
    },
  ];

  function isAndroidPermGateMode() {
    return hasAndroidBridge() && typeof window.QuadrisAndroid.getAllPermissionsStatus === "function";
  }

  function refreshAndroidPermissionsSnapshot() {
    if (!isAndroidPermGateMode()) return null;
    const st = parseAndroidJson(window.QuadrisAndroid.getAllPermissionsStatus());
    if (!st || !st.ok) return null;
    const prevMode = currentDeviceMode;
    const nextMode = st.mode === "unlimited" || st.allGranted ? "unlimited" : "limited";
    currentDeviceMode = nextMode;
    androidPermissionsAccepted = Boolean(st.accepted);
    androidPermissionItems = Array.isArray(st.items) ? st.items : [];
    if (prevMode === "limited" && nextMode === "unlimited" && lastUnlockedState && vercelWebBridge) {
      if (typeof window.quadrisOnEvent === "function") {
        window.quadrisOnEvent({
          type: "chat_message",
          sender: "Quadris",
          text: "All permissions granted — upgraded from Limited Mode to Unlimited Mode! I now have full cursor, screen, and screenshot access.",
          is_error: false,
        });
      }
    }
    return st;
  }

  function getActivePermissionItems() {
    if (isAndroidPermGateMode()) {
      return androidPermissionItems;
    }
    return Array.isArray(desktopPermissionItems) && desktopPermissionItems.length > 0
      ? desktopPermissionItems
      : DEFAULT_WINDOWS_PERM_ITEMS;
  }

  function updateWindowsPermProgress() {
    if (!winPermList || !winPermProgress || !winPermContinueBtn) return;
    const checks = Array.from(winPermList.querySelectorAll(".win-perm-check"));
    const grantedCount = checks.filter((box) => box.checked).length;
    const total = checks.length || (isAndroidPermGateMode() ? 5 : DEFAULT_WINDOWS_PERM_ITEMS.length);
    if (isAndroidPermGateMode()) {
      winPermProgress.textContent = grantedCount + " / " + total + " permissions granted" + (grantedCount < total ? " (Android board? Tap Continue below.)" : "");
      winPermContinueBtn.disabled = false;
      winPermContinueBtn.textContent = grantedCount < total ? "Continue (Limited Mode)" : "Allow All & Continue";
      return;
    }
    winPermProgress.textContent = grantedCount + " / " + total + " permissions granted";
    winPermContinueBtn.disabled = grantedCount < total;
    winPermContinueBtn.textContent = "Allow All & Continue";
  }

  async function openWindowsSettingsShortcut(permKey) {
    if (!permKey) return;
    if (isAndroidPermGateMode()) {
      if (permKey === "microphone" || permKey === "notifications") {
        if (typeof window.QuadrisAndroid.requestAllRuntimePermissions === "function") {
          window.QuadrisAndroid.requestAllRuntimePermissions();
        }
        return;
      }
      if (permKey === "overlay" && typeof window.QuadrisAndroid.requestOverlayPermission === "function") {
        window.QuadrisAndroid.requestOverlayPermission();
        return;
      }
      if (permKey === "screen_cursor" && typeof window.QuadrisAndroid.openAccessibilitySettings === "function") {
        window.QuadrisAndroid.openAccessibilitySettings();
        return;
      }
      return;
    }
    if (typeof api().open_windows_permission_settings !== "function") return;
    try {
      const res = await api().open_windows_permission_settings(permKey);
      if (winPermError && winPermGate && !winPermGate.classList.contains("hidden")) {
        winPermError.textContent = res && res.ok ? "" : ((res && res.message) || "Could not open Windows Settings.");
      } else if (res && res.message) {
        setSettingsFeedback(res.message, res.ok ? "ok" : "error");
      }
    } catch (_) {}
  }

  function renderWindowsPermissionsList() {
    if (!winPermList) return;
    if (isAndroidPermGateMode()) {
      refreshAndroidPermissionsSnapshot();
    }
    if (winPermTitle) {
      winPermTitle.textContent = isAndroidPermGateMode() ? "All Permissions Setup (One Time)" : "Windows Permissions Required";
    }
    winPermList.innerHTML = "";
    const items = getActivePermissionItems();
    const androidMode = isAndroidPermGateMode();
    for (const item of items) {
      const row = document.createElement("div");
      row.className = "win-perm-row";

      const label = document.createElement("label");
      label.className = "win-perm-label";

      const box = document.createElement("input");
      box.type = "checkbox";
      box.className = "win-perm-check";
      box.dataset.permKey = String(item.key || "");
      box.checked = Boolean(item.granted);
      if (androidMode) {
        box.disabled = true;
      } else {
        box.addEventListener("change", () => {
          if (winPermError) winPermError.textContent = "";
          updateWindowsPermProgress();
        });
      }

      const meta = document.createElement("div");
      meta.className = "win-perm-meta";
      const titleEl = document.createElement("span");
      titleEl.className = "win-perm-title";
      titleEl.textContent = String(item.title || item.key || "");
      const descEl = document.createElement("span");
      descEl.className = "win-perm-desc";
      descEl.textContent = String(item.description || "");
      meta.appendChild(titleEl);
      meta.appendChild(descEl);
      label.appendChild(box);
      label.appendChild(meta);

      const settingsBtnEl = document.createElement("button");
      settingsBtnEl.type = "button";
      settingsBtnEl.className = "outline-btn mini-btn";
      if (androidMode) {
        settingsBtnEl.textContent = item.granted ? "Allowed" : "Allow";
        settingsBtnEl.disabled = Boolean(item.granted);
      } else {
        settingsBtnEl.textContent = "Settings";
      }
      settingsBtnEl.addEventListener("click", () => {
        openWindowsSettingsShortcut(String(item.key || ""));
      });

      row.appendChild(label);
      row.appendChild(settingsBtnEl);
      winPermList.appendChild(row);
    }
    if (winPermAcceptAllBtn) {
      winPermAcceptAllBtn.textContent = androidMode ? "Allow Mic & Alerts" : "Accept All";
    }
    updateWindowsPermProgress();
  }

  async function refreshWindowsControlStatus() {
    if (!windowsControlSection || !windowsControlStatus) return;
    const showWindows = desktopPermissionsRequired || hasPyWebView();
    windowsControlSection.classList.toggle("hidden", !showWindows);
    if (!showWindows) return;
    const items = getActivePermissionItems();
    const acceptedCount = items.filter((item) => Boolean(item.granted)).length;
    let stateLabel = desktopPermissionsAccepted
      ? "All " + items.length + " Windows permissions accepted."
      : acceptedCount + " / " + items.length + " Windows permissions accepted (approval required).";
    if (typeof api().get_windows_control_status === "function") {
      try {
        const winStatus = await api().get_windows_control_status();
        if (winStatus && winStatus.message) {
          stateLabel += " " + winStatus.message;
        }
      } catch (_) {}
    }
    if (winStartupToggle && typeof api().get_windows_startup_status === "function") {
      try {
        const st = await api().get_windows_startup_status();
        winStartupToggle.checked = Boolean(st && st.enabled);
      } catch (_) {}
    }
    windowsControlStatus.textContent = stateLabel;
  }

  function syncWindowsPermissionsGate() {
    if (!winPermGate) return;
    let mustShow = false;
    if (isAndroidPermGateMode()) {
      const st = refreshAndroidPermissionsSnapshot();
      mustShow = Boolean(lastUnlockedState && st && !st.accepted);
    } else {
      mustShow = desktopPermissionsRequired && !desktopPermissionsAccepted;
    }
    if (mustShow) {
      renderWindowsPermissionsList();
      winPermGate.classList.remove("hidden");
      appShell.classList.add("app-locked");
    } else {
      winPermGate.classList.add("hidden");
      if (lastUnlockedState) {
        appShell.classList.remove("app-locked");
      }
    }
    refreshWindowsControlStatus();
  }

  window.quadrisRefreshPermissions = () => {
    if (!isAndroidPermGateMode()) return;
    const st = refreshAndroidPermissionsSnapshot();
    if (lastUnlockedState && st && st.allGranted && !st.accepted && typeof window.QuadrisAndroid.completeAndroidPermissionsSetup === "function") {
      const done = parseAndroidJson(window.QuadrisAndroid.completeAndroidPermissionsSetup());
      if (done && done.accepted) {
        androidPermissionsAccepted = true;
      }
    }
    syncWindowsPermissionsGate();
    refreshAndroidControlStatus();
  };

  function setAuthUnlocked(unlocked) {
    lastUnlockedState = Boolean(unlocked);
    if (hasAndroidBridge() && typeof window.QuadrisAndroid.setUnlockState === "function") {
      try {
        window.QuadrisAndroid.setUnlockState(Boolean(unlocked));
      } catch (_) {}
    }
    if (unlocked) {
      authGate.classList.add("hidden");
      let gatePending = desktopPermissionsRequired && !desktopPermissionsAccepted;
      if (isAndroidPermGateMode()) {
        const st = refreshAndroidPermissionsSnapshot();
        gatePending = Boolean(st && !st.accepted);
      }
      if (!gatePending) {
        appShell.classList.remove("app-locked");
        chatInput.focus();
        showDevicePromptIfFirstVisit();
      } else {
        appShell.classList.add("app-locked");
      }
      authError.textContent = "";
      authPasswordInput.value = "";
    } else {
      authGate.classList.remove("hidden");
      appShell.classList.add("app-locked");
      authPasswordInput.focus();
    }
    syncWindowsPermissionsGate();
  }

  function setStatus(status) {
    const normalized = String(status || "Ready").toLowerCase();
    statusText.textContent = status;
    statusPill.className = "status-pill status-" + normalized;
  }

  function setBusy(busy) {
    isBusy = Boolean(busy);
    sendBtn.disabled = isBusy;
  }

  let userMessageCounter = 0;

  function openInlineMessageEditor(row, bubble, currentText, userMsgIndex) {
    if (isBusy || row.querySelector(".msg-edit-box")) return;
    bubble.classList.add("hidden");

    const box = document.createElement("div");
    box.className = "msg-edit-box";

    const editor = document.createElement("textarea");
    editor.className = "msg-edit-input";
    editor.rows = Math.min(4, Math.max(2, String(currentText || "").split("\n").length));
    editor.value = currentText;

    const actions = document.createElement("div");
    actions.className = "msg-edit-actions";

    const cancelBtn = document.createElement("button");
    cancelBtn.type = "button";
    cancelBtn.className = "outline-btn mini-btn";
    cancelBtn.textContent = "Cancel";

    const saveBtn = document.createElement("button");
    saveBtn.type = "button";
    saveBtn.className = "primary-btn mini-btn";
    saveBtn.textContent = "Save";

    const closeEditor = () => {
      box.remove();
      bubble.classList.remove("hidden");
    };

    const submitEdit = async () => {
      const updatedText = editor.value.trim();
      if (!updatedText || isBusy) {
        closeEditor();
        return;
      }
      if (updatedText === String(currentText || "").trim()) {
        closeEditor();
        return;
      }
      await ensurePythonWebConnected();
      const res = await api().rewind_chat_from_message(userMsgIndex);
      if (!res || res.ok === false) {
        closeEditor();
        appendMessage("Quadris", (res && res.error) || "Could not edit message.", true);
        return;
      }
      replaceChatStreamMessages(res.messages || []);
      await sendTextToQuadris(updatedText);
    };

    cancelBtn.addEventListener("click", closeEditor);
    saveBtn.addEventListener("click", submitEdit);
    editor.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        submitEdit();
      } else if (e.key === "Escape") {
        e.preventDefault();
        closeEditor();
      }
    });

    actions.appendChild(cancelBtn);
    actions.appendChild(saveBtn);
    box.appendChild(editor);
    box.appendChild(actions);
    row.appendChild(box);
    editor.focus();
    editor.setSelectionRange(editor.value.length, editor.value.length);
  }

  function triggerBlobDownload(blob, filename) {
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1200);
  }

  function sanitizeDiagramFilename(title, ext) {
    const base = String(title || "quadris-diagram")
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "")
      .slice(0, 48);
    return (base || "quadris-diagram") + "." + ext;
  }

  function createDiagramCard(diagram) {
    const svgText = String((diagram && diagram.svg) || "").trim();
    if (!svgText || !svgText.toLowerCase().includes("<svg")) return null;
    const title = String((diagram && diagram.title) || "Quadris Diagram").trim() || "Quadris Diagram";

    const card = document.createElement("div");
    card.className = "diagram-card";

    const head = document.createElement("div");
    head.className = "diagram-head";
    head.textContent = title;

    const dataUri = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svgText);
    const img = document.createElement("img");
    img.className = "diagram-preview";
    img.alt = title;
    img.src = dataUri;

    const actions = document.createElement("div");
    actions.className = "diagram-actions";

    const svgBtn = document.createElement("button");
    svgBtn.type = "button";
    svgBtn.className = "outline-btn diagram-btn";
    svgBtn.textContent = "Download SVG";
    svgBtn.addEventListener("click", () => {
      const blob = new Blob([svgText], { type: "image/svg+xml;charset=utf-8" });
      triggerBlobDownload(blob, sanitizeDiagramFilename(title, "svg"));
    });

    const pngBtn = document.createElement("button");
    pngBtn.type = "button";
    pngBtn.className = "outline-btn diagram-btn";
    pngBtn.textContent = "Download PNG";
    pngBtn.addEventListener("click", () => {
      const loader = new Image();
      loader.onload = () => {
        const w = Math.max(800, loader.naturalWidth || 800);
        const h = Math.max(380, loader.naturalHeight || 460);
        const canvas = document.createElement("canvas");
        canvas.width = w * 2;
        canvas.height = h * 2;
        const ctx = canvas.getContext("2d");
        if (!ctx) return;
        ctx.scale(2, 2);
        ctx.drawImage(loader, 0, 0, w, h);
        canvas.toBlob((blob) => {
          if (blob) triggerBlobDownload(blob, sanitizeDiagramFilename(title, "png"));
        }, "image/png");
      };
      loader.src = dataUri;
    });

    actions.appendChild(svgBtn);
    actions.appendChild(pngBtn);
    card.appendChild(head);
    card.appendChild(img);
    card.appendChild(actions);
    return card;
  }

  function appendMessage(sender, text, isError = false, diagrams = []) {
    if (emptyState) {
      emptyState.classList.add("hidden");
    }
    const row = document.createElement("div");
    const roleClass = sender === "You" ? "user" : isError ? "assistant error" : "assistant";
    row.className = "msg-row " + roleClass;

    const label = document.createElement("div");
    label.className = "msg-sender";
    label.textContent = sender === "You" ? "You" : "Quadris";

    const bubble = document.createElement("div");
    bubble.className = "msg-bubble";
    bubble.textContent = text;
    if (sender !== "You" && Array.isArray(diagrams) && diagrams.length > 0) {
      for (const diag of diagrams) {
        const card = createDiagramCard(diag);
        if (card) bubble.appendChild(card);
      }
    }

    if (sender === "You") {
      const msgUserIndex = userMessageCounter;
      userMessageCounter += 1;
      bubble.title = "Long-press or right-click to edit";
      let pressTimer = null;
      let startX = 0;
      let startY = 0;

      bubble.addEventListener("pointerdown", (e) => {
        if (isBusy) return;
        startX = Number(e.clientX || 0);
        startY = Number(e.clientY || 0);
        if (pressTimer) clearTimeout(pressTimer);
        pressTimer = setTimeout(() => {
          pressTimer = null;
          openInlineMessageEditor(row, bubble, text, msgUserIndex);
        }, 520);
      });
      bubble.addEventListener("pointermove", (e) => {
        if (!pressTimer) return;
        if (Math.abs(Number(e.clientX || 0) - startX) > 10 || Math.abs(Number(e.clientY || 0) - startY) > 10) {
          clearTimeout(pressTimer);
          pressTimer = null;
        }
      });
      bubble.addEventListener("pointerup", () => {
        if (pressTimer) {
          clearTimeout(pressTimer);
          pressTimer = null;
        }
      });
      bubble.addEventListener("pointercancel", () => {
        if (pressTimer) {
          clearTimeout(pressTimer);
          pressTimer = null;
        }
      });
      bubble.addEventListener("contextmenu", (e) => {
        e.preventDefault();
        openInlineMessageEditor(row, bubble, text, msgUserIndex);
      });
    }

    row.appendChild(label);
    row.appendChild(bubble);
    chatStream.appendChild(row);
    chatStream.scrollTop = chatStream.scrollHeight;
  }

  function replaceChatStreamMessages(messages) {
    userMessageCounter = 0;
    Array.from(chatStream.querySelectorAll(".msg-row")).forEach((node) => node.remove());
    const list = Array.isArray(messages) ? messages : [];
    if (list.length === 0) {
      if (emptyState) emptyState.classList.remove("hidden");
      return;
    }
    if (emptyState) emptyState.classList.add("hidden");
    for (const item of list) {
      if (!item || typeof item !== "object") continue;
      const role = String(item.role || "").toLowerCase();
      if (role === "tool" || role === "system") continue;
      const contentText = String(item.content || "");
      if (!contentText.trim()) continue;
      const sender = role === "user" ? "You" : "Quadris";
      appendMessage(sender, contentText, false);
    }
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

  let latestTaskGoal = "";
  let latestTaskSteps = [];

  function planStepsForCommand(rawText) {
    const cleaned = String(rawText || "").trim();
    if (!cleaned) return [];
    if (parseOfflineDraftEmailCommand(cleaned)) {
      return [
        { label: "Step 1: Extract email recipient, subject, and body", status: "running", detail: cleaned },
        { label: "Step 2: Open pre-filled Gmail / email compose", status: "pending", detail: "Waiting for step 1" },
      ];
    }
    if (parseOfflineCreateNoteCommand(cleaned)) {
      return [
        { label: "Step 1: Parse note title and content", status: "running", detail: cleaned },
        { label: "Step 2: Save or share note", status: "pending", detail: "Waiting for step 1" },
      ];
    }
    if (/^(?:open|launch|go\s+to)\s+.+?\s+(?:and|then)\s+(?:play|search|find|listen)/i.test(cleaned)) {
      return [
        { label: "Step 1: Resolve target app or site search URL", status: "running", detail: cleaned },
        { label: "Step 2: Launch target query cleanly", status: "pending", detail: "Waiting for step 1" },
      ];
    }
    if (/^(?:open|launch|start)(?:\s+up)?\s+(.+)$/i.test(cleaned) && !/\s+(?:and|then)\s+/i.test(cleaned)) {
      return [
        { label: "Step 1: Validate and open requested app or website", status: "running", detail: cleaned },
      ];
    }
    return [
      { label: "Step 1: Analyze command", status: "running", detail: cleaned },
      { label: "Step 2: Execute approved action or reply", status: "pending", detail: "Pending completion" },
    ];
  }

  function renderStepsModalContent() {
    if (!stepsSummary || !stepsList) return;
    const count = latestTaskSteps.length;
    stepsSummary.textContent = count > 0
      ? `Command: ${latestTaskGoal || "(current)"}\nTotal Steps: ${count}`
      : "No task steps recorded yet. Run a command first.";
    stepsList.textContent = "";
    if (count === 0) {
      const empty = document.createElement("div");
      empty.className = "log-empty";
      empty.textContent = "Run any command and click Steps to inspect exact steps.";
      stepsList.appendChild(empty);
      return;
    }
    for (const step of latestTaskSteps) {
      const row = document.createElement("div");
      row.className = "step-row";

      const top = document.createElement("div");
      top.className = "step-row-top";

      const title = document.createElement("span");
      title.textContent = String(step.label || "Step");

      const badge = document.createElement("span");
      const st = String(step.status || "pending").toLowerCase();
      badge.className = "log-badge log-" + (st === "done" ? "ok" : st === "error" ? "error" : st === "blocked" ? "blocked" : "info");
      badge.textContent = st;

      top.appendChild(title);
      top.appendChild(badge);
      row.appendChild(top);

      if (step.detail) {
        const detail = document.createElement("div");
        detail.className = "step-row-detail";
        detail.textContent = String(step.detail);
        row.appendChild(detail);
      }
      stepsList.appendChild(row);
    }
  }

  function setTaskSteps(goal, steps) {
    latestTaskGoal = String(goal || "");
    latestTaskSteps = Array.isArray(steps) ? steps : [];
    if (stepsBtn) {
      stepsBtn.textContent = "Steps (" + latestTaskSteps.length + ")";
    }
    if (stepsModal && !stepsModal.classList.contains("hidden")) {
      renderStepsModalContent();
    }
  }

  async function sendTextToQuadris(rawText) {
    if (isBusy) return;
    const text = String(rawText || "").trim();
    if (!text) return;

    await ensurePythonWebConnected();
    appendMessage("You", text);
    setTaskSteps(text, planStepsForCommand(text));
    setBusy(true);
    setStatus("Thinking");

    try {
      const result = await api().send_message(text);
      if (result && result.ok === false) {
        const errText = result.error || "Request failed.";
        if (/locked/i.test(errText)) {
          setAuthUnlocked(false);
        }
        appendMessage("Quadris", errText, true);
        setBusy(false);
        setStatus("Error");
      }
    } catch (err) {
      appendMessage("Quadris", "Could not send message: " + (err && err.message ? err.message : err), true);
      setBusy(false);
      setStatus("Error");
    }
  }

  async function sendCurrentMessage() {
    if (isBusy) return;
    const text = chatInput.value.trim();
    if (!text) return;
    chatInput.value = "";
    await sendTextToQuadris(text);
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
      if (confirmId < 0) {
        const resolver = localPendingConfirms.get(confirmId);
        if (resolver) {
          localPendingConfirms.delete(confirmId);
          resolver(Boolean(approved));
        }
        return;
      }
      try {
        await api().resolve_confirmation(confirmId, Boolean(approved));
      } catch (_) {}
    }
  }

  window.quadrisOnEvent = function (event) {
    if (!event || typeof event !== "object") return;
    switch (event.type) {
      case "auth":
        setAuthUnlocked(Boolean(event.unlocked));
        break;
      case "desktop_permissions":
        desktopPermissionsRequired = Boolean(event.required);
        desktopPermissionsAccepted = Boolean(event.accepted);
        if (Array.isArray(event.items)) {
          desktopPermissionItems = event.items;
        }
        syncWindowsPermissionsGate();
        break;
      case "wake_word":
        if (event.command) {
          appendMessage("You", String(event.command), false);
        }
        break;
      case "status":
        setStatus(event.status || "Ready");
        break;
      case "busy":
        setBusy(Boolean(event.busy));
        break;
      case "chat_message": {
        const sender = event.sender || "Quadris";
        const msgText = event.text || "";
        const isErr = Boolean(event.is_error);
        const diagrams = Array.isArray(event.diagrams) ? event.diagrams : [];
        appendMessage(sender, msgText, isErr, diagrams);
        if (sender !== "You" && !isErr && msgText.trim()) {
          talkBack.speak(msgText, () => {
            if (conversationModeEnabled && !isBusy && authGate.classList.contains("hidden")) {
              setTimeout(() => {
                if (conversationModeEnabled && !isBusy && micBtn && !micBtn.classList.contains("recording")) {
                  micBtn.click();
                }
              }, 260);
            }
          });
        }
        break;
      }
      case "voice_interrupt":
        talkBack.stop();
        conversationModeEnabled = false;
        if (convModeToggle) convModeToggle.checked = false;
        try {
          localStorage.setItem(CONV_MODE_STORAGE_KEY, "false");
        } catch (_) {}
        break;
      case "action_log":
        renderActionLog(event.entries || []);
        break;
      case "task_steps":
        setTaskSteps(event.goal || latestTaskGoal, event.steps || []);
        break;
      case "recording":
        if (event.active && recordingBannerText) {
          recordingBannerText.textContent = "Listening — speak now (auto-sends after 5s pause)";
        }
        recordingBanner.classList.toggle("hidden", !event.active);
        micBtn.classList.toggle("recording", Boolean(event.active));
        micBtn.setAttribute("aria-pressed", String(Boolean(event.active)));
        break;
      case "recording_text":
        if (recordingBannerText) {
          recordingBannerText.textContent = 'Listening: "' + String(event.text || "") + '"';
        }
        break;
      case "open_url":
        if (event.url) {
          openMobileOrWebTarget(event.url);
        }
        break;
      case "note_created":
        shareOrDownloadNote(event.title, event.content);
        break;
      case "routines_updated":
      case "reminders_updated":
        if (routinesModal && !routinesModal.classList.contains("hidden")) {
          renderRoutinesModalContent();
        }
        break;
      case "stt_text": {
        const existing = chatInput.value.trim();
        const incoming = String(event.text || "").trim();
        if (isVoiceInterruptCommandJs(incoming)) {
          talkBack.stop();
          conversationModeEnabled = false;
          if (convModeToggle) convModeToggle.checked = false;
          try {
            localStorage.setItem(CONV_MODE_STORAGE_KEY, "false");
          } catch (_) {}
          try {
            api().stop_all();
          } catch (_) {}
          break;
        }
        chatInput.value = existing ? existing + " " + incoming : incoming;
        chatInput.focus();
        if (event.auto_send && chatInput.value.trim() && !isBusy) {
          sendCurrentMessage();
        }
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
        if (event.model_label) modelPill.textContent = String(event.model_label);
        if (cloudWarningPill && typeof event.cloud_active === "boolean") {
          cloudWarningPill.classList.toggle("hidden", !event.cloud_active);
        }
        if (saveHistoryToggle && typeof event.save_history_enabled === "boolean") {
          saveHistoryToggle.checked = event.save_history_enabled;
        }
        if (event.speech_language) {
          browserMedia.setSpeechLanguageMode(event.speech_language);
        }
        break;
      default:
        break;
    }
  };

  authForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    await ensurePythonWebConnected();
    try {
      const res = await api().unlock_app(authPasswordInput.value);
      if (!res || !res.ok) {
        authError.textContent = (res && (res.message || res.error)) || "Incorrect password.";
        authPasswordInput.select();
        return;
      }
      setAuthUnlocked(true);
      await applyInitialStateFromBridge();
    } catch (err) {
      authError.textContent = "Could not verify password: " + (err && err.message ? err.message : err);
    }
  });

  if (topMoreBtn && topMoreMenu) {
    topMoreBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      const willOpen = topMoreMenu.classList.contains("hidden");
      topMoreMenu.classList.toggle("hidden", !willOpen);
      topMoreBtn.setAttribute("aria-expanded", String(willOpen));
    });

    document.addEventListener("click", (e) => {
      if (topMoreMenu.classList.contains("hidden")) return;
      if (!topMoreMenu.contains(e.target) && e.target !== topMoreBtn) {
        closeTopMenu();
      }
    });
  }

  if (downloadAppBtn) {
    downloadAppBtn.addEventListener("click", () => {
      closeTopMenu();
    });
  }

  if (lockBtn) {
    lockBtn.addEventListener("click", async () => {
      closeTopMenu();
      talkBack.stop();
      try {
        await api().lock_app();
      } catch (_) {
        setAuthUnlocked(false);
      }
    });
  }

  logsToggleBtn.addEventListener("click", () => {
    closeTopMenu();
    logPanel.classList.toggle("open");
  });

  logsCloseBtn.addEventListener("click", () => {
    logPanel.classList.remove("open");
  });

  window.addEventListener("orientationchange", () => {
    if (logPanel) logPanel.classList.remove("open");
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
    talkBack.stop();
    try {
      await api().toggle_microphone();
    } catch (err) {
      appendMessage("Quadris", "Microphone error: " + (err && err.message ? err.message : err), true);
    }
  });

  if (wakeBtn) {
    wakeBtn.addEventListener("click", async () => {
      await browserMedia.toggleWakeWord();
    });
  }

  stopBtn.addEventListener("click", async () => {
    talkBack.stop();
    conversationModeEnabled = false;
    if (convModeToggle) convModeToggle.checked = false;
    try {
      localStorage.setItem(CONV_MODE_STORAGE_KEY, "false");
    } catch (_) {}
    activeConfirmId = null;
    confirmModal.classList.add("hidden");
    try {
      await api().stop_all();
    } catch (_) {
      setBusy(false);
      setStatus("Ready");
    }
  });

  confirmNoBtn.addEventListener("click", () => resolveConfirm(false));
  confirmYesBtn.addEventListener("click", () => resolveConfirm(true));

  if (saveHistoryToggle) {
    saveHistoryToggle.addEventListener("change", async () => {
      try {
        await api().set_save_history(saveHistoryToggle.checked);
      } catch (_) {}
    });
  }

  if (voiceReplyToggle) {
    voiceReplyToggle.checked = voiceReplyEnabled;
    voiceReplyToggle.addEventListener("change", () => {
      talkBack.setEnabled(voiceReplyToggle.checked);
      if (voiceReplyToggle.checked) {
        talkBack.speak("Voice talk-back is enabled.");
      }
    });
  }

  if (convModeToggle) {
    convModeToggle.addEventListener("change", () => {
      conversationModeEnabled = Boolean(convModeToggle.checked);
      try {
        localStorage.setItem(CONV_MODE_STORAGE_KEY, conversationModeEnabled ? "true" : "false");
      } catch (_) {}
      if (conversationModeEnabled) {
        talkBack.setEnabled(true);
        talkBack.speak("Conversation mode enabled. Say stop or wait anytime to interrupt.");
      } else {
        talkBack.stop();
      }
    });
  }

  if (setVoiceReply) {
    setVoiceReply.checked = voiceReplyEnabled;
    setVoiceReply.addEventListener("change", () => {
      talkBack.setEnabled(setVoiceReply.checked);
    });
  }

  let activeHistorySessionId = null;

  async function handleCreateNewChat(closeModalAfter = false) {
    await ensurePythonWebConnected();
    try {
      const res = await api().create_new_chat("New Chat");
      if (res && res.ok === false) {
        appendMessage("Quadris", res.error || "Could not create new chat.", true);
        return;
      }
      activeHistorySessionId = (res && res.session_id) || activeHistorySessionId;
      replaceChatStreamMessages((res && res.messages) || []);
      setStatus("Ready");
      if (closeModalAfter) {
        historyModal.classList.add("hidden");
      } else {
        await renderHistoryModalContent();
      }
      chatInput.focus();
    } catch (err) {
      appendMessage("Quadris", "Could not create new chat: " + (err && err.message ? err.message : err), true);
    }
  }

  async function renderHistoryModalContent() {
    await ensurePythonWebConnected();
    const initial = await api().get_initial_state();
    if (initial && initial.active_session_id) {
      activeHistorySessionId = initial.active_session_id;
    }
    const sessions = await api().list_chats();
    const memories = await api().get_memories();
    if (sessions && sessions.ok === false) {
      appendMessage("Quadris", sessions.error || "Could not load history.", true);
      return;
    }
    historyList.textContent = "";
    const sessionItems = Array.isArray(sessions) ? sessions : [];
    if (sessionItems.length === 0) {
      const empty = document.createElement("div");
      empty.className = "log-empty";
      empty.textContent = "No chats yet. Tap '+ Add a New Chat' to start.";
      historyList.appendChild(empty);
    } else {
      for (const session of sessionItems) {
        const card = document.createElement("div");
        const isActive = activeHistorySessionId && session.id === activeHistorySessionId;
        card.className = "history-session-card" + (isActive ? " history-session-active" : "");

        const topRow = document.createElement("div");
        topRow.className = "history-session-top";

        const titleEl = document.createElement("div");
        titleEl.className = "history-session-title";
        titleEl.textContent = String(session.title || "New Chat");

        const topBtns = document.createElement("div");
        topBtns.className = "test-row";

        const openBtn = document.createElement("button");
        openBtn.type = "button";
        openBtn.className = "primary-btn mini-btn";
        openBtn.textContent = isActive ? "Active" : "Open";

        const menuBtn = document.createElement("button");
        menuBtn.type = "button";
        menuBtn.className = "outline-btn mini-btn";
        menuBtn.textContent = "...";
        menuBtn.setAttribute("aria-label", "Chat options");

        topBtns.appendChild(openBtn);
        topBtns.appendChild(menuBtn);
        topRow.appendChild(titleEl);
        topRow.appendChild(topBtns);

        const metaEl = document.createElement("div");
        metaEl.className = "history-session-meta";
        const count = Number(session.message_count || 0);
        const stamp = String(session.updated_at || session.created_at || "").slice(0, 16).replace("T", " ");
        metaEl.textContent = `${count} message(s)${stamp ? " | " + stamp : ""}${isActive ? " | Active" : ""}`;

        const actionBar = document.createElement("div");
        actionBar.className = "history-action-toggle hidden";

        const editBtn = document.createElement("button");
        editBtn.type = "button";
        editBtn.className = "outline-btn mini-btn";
        editBtn.textContent = "Edit Name";

        const deleteBtn = document.createElement("button");
        deleteBtn.type = "button";
        deleteBtn.className = "outline-btn mini-btn";
        deleteBtn.textContent = "Delete";

        const addNewBtn = document.createElement("button");
        addNewBtn.type = "button";
        addNewBtn.className = "outline-btn mini-btn";
        addNewBtn.textContent = "Add a New Chat";

        actionBar.appendChild(editBtn);
        actionBar.appendChild(deleteBtn);
        actionBar.appendChild(addNewBtn);

        const renameRow = document.createElement("div");
        renameRow.className = "history-rename-row hidden";
        const renameInput = document.createElement("input");
        renameInput.type = "text";
        renameInput.className = "history-rename-input";
        renameInput.value = String(session.title || "New Chat");
        const saveNameBtn = document.createElement("button");
        saveNameBtn.type = "button";
        saveNameBtn.className = "primary-btn mini-btn";
        saveNameBtn.textContent = "Save";
        renameRow.appendChild(renameInput);
        renameRow.appendChild(saveNameBtn);

        let pressTimer = null;
        let longPressed = false;
        let startX = 0;
        let startY = 0;
        const openThisChat = async () => {
          const switched = await api().switch_chat(session.id);
          if (switched && switched.ok) {
            activeHistorySessionId = switched.session_id || session.id;
            replaceChatStreamMessages(switched.messages || []);
            historyModal.classList.add("hidden");
            chatInput.focus();
          }
        };
        const toggleActions = () => {
          actionBar.classList.toggle("hidden");
        };

        card.addEventListener("pointerdown", (e) => {
          if (e.target.closest("button") || e.target.closest("input")) return;
          longPressed = false;
          startX = Number(e.clientX || 0);
          startY = Number(e.clientY || 0);
          if (pressTimer) clearTimeout(pressTimer);
          pressTimer = setTimeout(() => {
            longPressed = true;
            actionBar.classList.remove("hidden");
          }, 520);
        });
        card.addEventListener("pointermove", (e) => {
          if (!pressTimer) return;
          if (Math.abs(Number(e.clientX || 0) - startX) > 10 || Math.abs(Number(e.clientY || 0) - startY) > 10) {
            clearTimeout(pressTimer);
            pressTimer = null;
          }
        });
        card.addEventListener("pointerup", () => {
          if (pressTimer) {
            clearTimeout(pressTimer);
            pressTimer = null;
          }
        });
        card.addEventListener("pointercancel", () => {
          if (pressTimer) {
            clearTimeout(pressTimer);
            pressTimer = null;
          }
        });
        card.addEventListener("contextmenu", (e) => {
          e.preventDefault();
          longPressed = true;
          actionBar.classList.remove("hidden");
        });

        openBtn.addEventListener("click", async (e) => {
          e.stopPropagation();
          await openThisChat();
        });

        menuBtn.addEventListener("click", (e) => {
          e.stopPropagation();
          toggleActions();
        });

        card.addEventListener("click", async (e) => {
          if (longPressed || e.target.closest("button") || e.target.closest("input")) {
            longPressed = false;
            return;
          }
          await openThisChat();
        });

        editBtn.addEventListener("click", (e) => {
          e.stopPropagation();
          renameRow.classList.toggle("hidden");
          if (!renameRow.classList.contains("hidden")) {
            renameInput.focus();
            renameInput.select();
          }
        });

        saveNameBtn.addEventListener("click", async (e) => {
          e.stopPropagation();
          const newTitle = renameInput.value.trim();
          if (!newTitle) return;
          const res = await api().rename_chat(session.id, newTitle);
          if (res && res.ok) {
            await renderHistoryModalContent();
          }
        });

        renameInput.addEventListener("keydown", async (e) => {
          if (e.key === "Enter") {
            e.preventDefault();
            saveNameBtn.click();
          }
        });

        deleteBtn.addEventListener("click", async (e) => {
          e.stopPropagation();
          const res = await api().delete_chat(session.id);
          if (res && res.ok) {
            if (Array.isArray(res.messages)) {
              activeHistorySessionId = res.active_session_id || null;
              replaceChatStreamMessages(res.messages);
            }
            await renderHistoryModalContent();
          }
        });

        addNewBtn.addEventListener("click", async (e) => {
          e.stopPropagation();
          await handleCreateNewChat(true);
        });

        card.appendChild(topRow);
        card.appendChild(metaEl);
        card.appendChild(actionBar);
        card.appendChild(renameRow);
        historyList.appendChild(card);
      }
    }

    if (memoryFactsList) {
      memoryFactsList.textContent = "";
      const factItems = Array.isArray(memories) ? memories : [];
      if (factItems.length === 0) {
        const emptyMem = document.createElement("div");
        emptyMem.className = "log-empty";
        emptyMem.textContent = "No saved cross-chat facts yet. Tell Quadris your email, friend's email, or a rule to remember.";
        memoryFactsList.appendChild(emptyMem);
      } else {
        for (const fact of factItems) {
          const row = document.createElement("div");
          row.className = "memory-row";
          const txt = document.createElement("span");
          txt.textContent = `${fact.label || fact.key}: ${fact.value || ""}`;
          const delMemBtn = document.createElement("button");
          delMemBtn.type = "button";
          delMemBtn.className = "outline-btn mini-btn";
          delMemBtn.textContent = "Forget";
          delMemBtn.addEventListener("click", async () => {
            await api().delete_memory(fact.key);
            await renderHistoryModalContent();
          });
          row.appendChild(txt);
          row.appendChild(delMemBtn);
          memoryFactsList.appendChild(row);
        }
      }
    }
  }

  if (newChatBtn) {
    newChatBtn.addEventListener("click", async () => {
      closeTopMenu();
      await handleCreateNewChat(true);
    });
  }

  if (historyNewChatBtn) {
    historyNewChatBtn.addEventListener("click", async () => {
      await handleCreateNewChat(true);
    });
  }

  viewHistoryBtn.addEventListener("click", async () => {
    closeTopMenu();
    try {
      await renderHistoryModalContent();
      historyModal.classList.remove("hidden");
    } catch (err) {
      appendMessage("Quadris", "Could not load history: " + (err && err.message ? err.message : err), true);
    }
  });

  historyCloseBtn.addEventListener("click", () => historyModal.classList.add("hidden"));

  if (stepsBtn && stepsModal) {
    stepsBtn.addEventListener("click", () => {
      closeTopMenu();
      renderStepsModalContent();
      stepsModal.classList.remove("hidden");
    });
  }

  if (stepsCloseBtn && stepsModal) {
    stepsCloseBtn.addEventListener("click", () => stepsModal.classList.add("hidden"));
  }

  async function runRoutineStepsSequential(steps) {
    const queue = Array.isArray(steps) ? steps.slice(0, 12) : [];
    for (const cmd of queue) {
      while (isBusy) {
        await new Promise((r) => setTimeout(r, 250));
      }
      await sendTextToQuadris(cmd);
    }
  }

  async function renderRoutinesModalContent() {
    if (!routinesList || !remindersList) return;
    await ensurePythonWebConnected();
    const routines = (typeof api().list_routines === "function" ? await api().list_routines() : []) || [];
    const reminders = (typeof api().list_reminders === "function" ? await api().list_reminders() : []) || [];

    routinesList.textContent = "";
    if (!Array.isArray(routines) || routines.length === 0) {
      const empty = document.createElement("div");
      empty.className = "log-empty";
      empty.textContent = "No quick routines saved yet.";
      routinesList.appendChild(empty);
    } else {
      for (const rt of routines) {
        const row = document.createElement("div");
        row.className = "memory-row";
        const info = document.createElement("span");
        info.textContent = `${rt.name}: ${(rt.steps || []).join(" -> ")}`;
        const actions = document.createElement("div");
        actions.className = "test-row";
        const runBtn = document.createElement("button");
        runBtn.type = "button";
        runBtn.className = "primary-btn mini-btn";
        runBtn.textContent = "Run";
        runBtn.addEventListener("click", () => {
          if (routinesModal) routinesModal.classList.add("hidden");
          runRoutineStepsSequential(rt.steps || []);
        });
        const delBtn = document.createElement("button");
        delBtn.type = "button";
        delBtn.className = "outline-btn mini-btn";
        delBtn.textContent = "Delete";
        delBtn.addEventListener("click", async () => {
          await api().delete_routine(rt.id);
          await renderRoutinesModalContent();
        });
        actions.appendChild(runBtn);
        actions.appendChild(delBtn);
        row.appendChild(info);
        row.appendChild(actions);
        routinesList.appendChild(row);
      }
    }

    remindersList.textContent = "";
    if (!Array.isArray(reminders) || reminders.length === 0) {
      const empty = document.createElement("div");
      empty.className = "log-empty";
      empty.textContent = "No reminders scheduled yet.";
      remindersList.appendChild(empty);
    } else {
      for (const rem of reminders) {
        const row = document.createElement("div");
        row.className = "memory-row";
        const dueLabel = String(rem.due_at || "").slice(0, 16).replace("T", " ");
        const info = document.createElement("span");
        info.textContent = `${rem.done ? "[Done] " : ""}${rem.title} · ${dueLabel}`;
        const actions = document.createElement("div");
        actions.className = "test-row";
        if (!rem.done) {
          const doneBtn = document.createElement("button");
          doneBtn.type = "button";
          doneBtn.className = "outline-btn mini-btn";
          doneBtn.textContent = "Done";
          doneBtn.addEventListener("click", async () => {
            await api().complete_reminder(rem.id, true);
            await renderRoutinesModalContent();
          });
          actions.appendChild(doneBtn);
        }
        const delBtn = document.createElement("button");
        delBtn.type = "button";
        delBtn.className = "outline-btn mini-btn";
        delBtn.textContent = "Delete";
        delBtn.addEventListener("click", async () => {
          await api().delete_reminder(rem.id);
          await renderRoutinesModalContent();
        });
        actions.appendChild(delBtn);
        row.appendChild(info);
        row.appendChild(actions);
        remindersList.appendChild(row);
      }
    }
  }

  if (routinesBtn && routinesModal) {
    routinesBtn.addEventListener("click", async () => {
      closeTopMenu();
      await renderRoutinesModalContent();
      routinesModal.classList.remove("hidden");
    });
  }

  if (dailyBriefBtn) {
    dailyBriefBtn.addEventListener("click", () => {
      closeTopMenu();
      chatInput.value = "Give me today's brief";
      sendCurrentMessage();
    });
  }

  if (explainClipboardBtn) {
    explainClipboardBtn.addEventListener("click", async () => {
      closeTopMenu();
      if (hasPyWebView() && typeof api().explain_current_context === "function") {
        const res = await api().explain_current_context("clipboard", "auto");
        appendMessage(
          "Quadris",
          (res && (res.explanation || res.error)) || "Clipboard is empty.",
          !(res && res.ok)
        );
        return;
      }
      let clip = "";
      if (hasAndroidBridge() && typeof window.QuadrisAndroid.readClipboardText === "function") {
        const parsed = parseAndroidJson(window.QuadrisAndroid.readClipboardText());
        if (parsed && parsed.ok) clip = String(parsed.text || "");
      } else if (navigator.clipboard && typeof navigator.clipboard.readText === "function") {
        try {
          clip = String((await navigator.clipboard.readText()) || "");
        } catch (_) {}
      }
      if (!clip.trim()) {
        appendMessage("Quadris", "Copy some text first, then tap Explain Copied.", true);
        return;
      }
      chatInput.value = "Explain this in simple words: " + clip.slice(0, 1200);
      sendCurrentMessage();
    });
  }

  if (routinesCloseBtn && routinesModal) {
    routinesCloseBtn.addEventListener("click", () => routinesModal.classList.add("hidden"));
  }

  if (notifPermBtn) {
    notifPermBtn.addEventListener("click", async () => {
      if (hasAndroidBridge() && typeof window.QuadrisAndroid.showNotification === "function") {
        window.QuadrisAndroid.showNotification("Quadris Alerts", "Reminder alerts are enabled.");
        return;
      }
      if (typeof window.Notification !== "undefined") {
        await window.Notification.requestPermission();
      }
    });
  }

  if (routineAddForm) {
    routineAddForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const name = routineNameInput ? routineNameInput.value.trim() : "";
      const steps = routineStepsInput ? routineStepsInput.value.trim() : "";
      if (!name || !steps) return;
      await api().save_routine(name, steps);
      if (routineNameInput) routineNameInput.value = "";
      if (routineStepsInput) routineStepsInput.value = "";
      await renderRoutinesModalContent();
    });
  }

  if (reminderAddForm) {
    reminderAddForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const title = reminderTitleInput ? reminderTitleInput.value.trim() : "";
      const due = reminderDueInput ? reminderDueInput.value.trim() : "";
      if (!title || !due) return;
      await api().add_reminder(title, new Date(due).toISOString());
      if (reminderTitleInput) reminderTitleInput.value = "";
      if (reminderDueInput) reminderDueInput.value = "";
      await renderRoutinesModalContent();
    });
  }

  async function checkDueReminders() {
    if (!api() || typeof api().list_reminders !== "function") return;
    if (appShell.classList.contains("app-locked")) return;
    try {
      const reminders = await api().list_reminders();
      if (!Array.isArray(reminders)) return;
      const nowMs = Date.now();
      for (const rem of reminders) {
        if (!rem || rem.done) continue;
        const dueMs = Date.parse(String(rem.due_at || ""));
        if (!Number.isFinite(dueMs) || dueMs > nowMs) continue;
        await api().complete_reminder(rem.id, true);
        const msg = "Reminder: " + String(rem.title || "");
        window.quadrisOnEvent({ type: "chat_message", sender: "Quadris", text: msg, is_error: false });
        showReminderAlert("Quadris Reminder", String(rem.title || ""));
        if (routinesModal && !routinesModal.classList.contains("hidden")) {
          await renderRoutinesModalContent();
        }
      }
    } catch (_) {}
  }

  setInterval(checkDueReminders, 15000);

  if (deleteHistoryBtn) {
    deleteHistoryBtn.addEventListener("click", async () => {
      closeTopMenu();
      try {
        const res = await api().request_delete_history();
        if (res && res.ok) {
          replaceChatStreamMessages([]);
        }
      } catch (err) {
        appendMessage("Quadris", "Could not clear history: " + (err && err.message ? err.message : err), true);
      }
    });
  }

  function updateProviderFieldsVisibility() {
    const mode = setProvider ? setProvider.value : "mock";
    if (cloudFieldsGroup) cloudFieldsGroup.classList.toggle("hidden", mode !== "cloud");
    if (ollamaFieldsGroup) ollamaFieldsGroup.classList.toggle("hidden", mode !== "ollama");
  }

  if (setProvider) {
    setProvider.addEventListener("change", updateProviderFieldsVisibility);
  }

  function setSettingsFeedback(message, statusType) {
    settingsStatus.textContent = message || "";
    settingsStatus.classList.remove("is-ok", "is-error");
    if (statusType === "ok") settingsStatus.classList.add("is-ok");
    if (statusType === "error") settingsStatus.classList.add("is-error");
  }

  let currentUsageLimits = {
    cloud: { used: 0, limit: 1000, remaining: 1000, used_pct: 0, remaining_pct: 100, total_units: 0, source: "local_budget" },
    history: { used: 0, limit: 20, remaining: 20, used_pct: 0, remaining_pct: 100 },
  };

  function computeLimitSummary(used, limit) {
    const safeLimit = Math.max(1, Number(limit) || 1);
    const safeUsed = Math.max(0, Number(used) || 0);
    const usedPct = Math.min(100, Number(((safeUsed / safeLimit) * 100).toFixed(1)));
    const remaining = Math.max(0, safeLimit - safeUsed);
    const remainingPct = Number(Math.max(0, 100 - usedPct).toFixed(1));
    return { used: safeUsed, limit: safeLimit, remaining, used_pct: usedPct, remaining_pct: remainingPct };
  }

  function applyUsageBarStyle(barEl, usedPct) {
    if (!barEl) return;
    barEl.style.width = usedPct + "%";
    barEl.classList.remove("is-warning", "is-full");
    if (usedPct >= 95) {
      barEl.classList.add("is-full");
    } else if (usedPct >= 75) {
      barEl.classList.add("is-warning");
    }
  }

  function renderUsageLimits() {
    const cloudDraftLimit =
      currentUsageLimits.cloud.source === "provider_headers"
        ? currentUsageLimits.cloud.limit
        : Number(setCloudLimit && setCloudLimit.value) || currentUsageLimits.cloud.limit || 1000;
    const cloudStats = computeLimitSummary(currentUsageLimits.cloud.used, cloudDraftLimit);
    if (cloudUsageText) {
      cloudUsageText.textContent =
        `${cloudStats.used} / ${cloudStats.limit} requests · ` +
        `${cloudStats.used_pct.toFixed(1)}% over · ${cloudStats.remaining_pct.toFixed(1)}% remaining (${cloudStats.remaining} left)`;
    }
    applyUsageBarStyle(cloudUsageBar, cloudStats.used_pct);
    if (cloudUsageNote) {
      const units = Number(currentUsageLimits.cloud.total_units || 0);
      const unitInfo = units > 0 ? ` · ${units} usage units recorded` : "";
      cloudUsageNote.textContent =
        currentUsageLimits.cloud.source === "provider_headers"
          ? `Reported by API provider rate-limit headers${unitInfo}.`
          : `Tracked locally against your request limit${unitInfo}.`;
    }

    const historyDraftLimit = Number(setHistoryLimit && setHistoryLimit.value) || currentUsageLimits.history.limit || 20;
    const historyStats = computeLimitSummary(currentUsageLimits.history.used, historyDraftLimit);
    if (historyUsageText) {
      historyUsageText.textContent =
        `${historyStats.used} / ${historyStats.limit} messages · ` +
        `${historyStats.used_pct.toFixed(1)}% over · ${historyStats.remaining_pct.toFixed(1)}% remaining (${historyStats.remaining} left)`;
    }
    applyUsageBarStyle(historyUsageBar, historyStats.used_pct);
  }

  function refreshAndroidControlStatus() {
    if (!androidControlStatus || !hasAndroidBridge() || typeof window.QuadrisAndroid.getDeviceControlStatus !== "function") {
      return;
    }
    const status = parseAndroidJson(window.QuadrisAndroid.getDeviceControlStatus());
    if (!status || !status.ok) return;
    browserMedia.setWakeEnabledState(Boolean(status.wakeEnabled));
    if (typeof status.voiceReplyEnabled === "boolean") {
      voiceReplyEnabled = status.voiceReplyEnabled;
      if (voiceReplyToggle) voiceReplyToggle.checked = voiceReplyEnabled;
      if (setVoiceReply) setVoiceReply.checked = voiceReplyEnabled;
    }
    androidControlStatus.textContent =
      `Display Over Apps: ${status.overlayGranted ? "Allowed" : "Needs Permission"}\n` +
      `Cursor Accessibility: ${status.accessibilityEnabled ? "Enabled" : "Off"}\n` +
      `Floating Bottom Bar: ${status.overlayRunning ? "Running" : "Stopped"}\n` +
      `Wake Word 'Quadris': ${status.wakeEnabled ? "On" : "Off"}\n` +
      `Voice Talk-Back: ${voiceReplyEnabled ? "On" : "Off"}`;
  }

  function populateSettingsForm(data) {
    setProvider.value = data.ai_provider || "mock";
    setOllamaModel.value = data.ollama_model || "";
    if (setCloudModel) setCloudModel.value = data.cloud_model || "";
    const setRouterModelEl = document.getElementById("set-router-model");
    if (setRouterModelEl) setRouterModelEl.value = data.router_model || "";
    if (setSpeechLanguage) {
      setSpeechLanguage.value = data.speech_language || "auto";
      browserMedia.setSpeechLanguageMode(setSpeechLanguage.value);
    }
    if (setSttModelSize) {
      setSttModelSize.value = data.stt_model_size || "base";
    }
    if (setCloudApiKey) setCloudApiKey.value = "";
    if (cloudKeyBadge) {
      cloudKeyBadge.classList.toggle("hidden", !Boolean(data.cloud_key_configured));
    }
    if (setCloudLimit) setCloudLimit.value = String(data.cloud_request_limit || 1000);
    if (setHistoryLimit) setHistoryLimit.value = String(data.history_limit || 20);
    if (data.usage_limits) {
      currentUsageLimits = data.usage_limits;
    }
    renderUsageLimits();
    setAllowedFolders.value = (data.allowed_folders || []).join("\n");
    setAllowedApps.value = data.allowed_apps_text || "";
    if (setMobileApps) {
      setMobileApps.value = data.allowed_mobile_apps_text || DEFAULT_MOBILE_APPS_TEXT;
    }
    supabaseConfiguredOnServer = Boolean(data.supabase_configured);
    if (setSupabaseUrl) {
      setSupabaseUrl.value = data.supabase_url || "";
    }
    if (setSupabaseSyncId) {
      setSupabaseSyncId.value = data.supabase_sync_id || "quadris_primary";
    }
    if (setSupabaseKey) {
      setSupabaseKey.value = "";
    }
    if (supabaseSyncStatus) {
      supabaseSyncStatus.textContent = supabaseConfiguredOnServer
        ? "Server Supabase ready."
        : (data.supabase_url && sessionSupabaseKey ? "Session Supabase ready." : "Enter URL/key or set Vercel env vars.");
      supabaseSyncStatus.classList.remove("is-ok", "is-error");
    }
    if (androidServerSection && setAndroidServerUrl) {
      const onAndroid = hasAndroidBridge() && typeof window.QuadrisAndroid.getServerUrl === "function";
      androidServerSection.classList.toggle("hidden", !onAndroid);
      if (onAndroid) {
        setAndroidServerUrl.value = window.QuadrisAndroid.getServerUrl() || "";
        refreshAndroidControlStatus();
      }
    }
    if (typeof data.desktop_permissions_required === "boolean") {
      desktopPermissionsRequired = data.desktop_permissions_required;
    }
    if (typeof data.desktop_permissions_accepted === "boolean") {
      desktopPermissionsAccepted = data.desktop_permissions_accepted;
    }
    if (Array.isArray(data.desktop_permission_items)) {
      desktopPermissionItems = data.desktop_permission_items;
    }
    refreshWindowsControlStatus();
    refreshDeviceSummaryBox();
    setSaveHistory.checked = Boolean(data.save_history_enabled);
    if (setVoiceReply) setVoiceReply.checked = voiceReplyEnabled;
    if (voiceReplyToggle) voiceReplyToggle.checked = voiceReplyEnabled;
    setSettingsFeedback("", null);
    updateProviderFieldsVisibility();
  }

  if (devicesBtn) {
    devicesBtn.addEventListener("click", () => {
      closeTopMenu();
      if (desktopPermissionsRequired || hasPyWebView() || isAndroidPermGateMode()) {
        if (winPermError) winPermError.textContent = "";
        renderWindowsPermissionsList();
        if (winPermGate) winPermGate.classList.remove("hidden");
        return;
      }
      if (deviceCheckModal) deviceCheckModal.classList.remove("hidden");
    });
  }

  if (winReviewPermsBtn) {
    winReviewPermsBtn.addEventListener("click", () => {
      if (winPermError) winPermError.textContent = "";
      renderWindowsPermissionsList();
      if (winPermGate) winPermGate.classList.remove("hidden");
    });
  }

  if (winStartBarBtn) {
    winStartBarBtn.addEventListener("click", async () => {
      if (typeof api().start_floating_bar !== "function") {
        setSettingsFeedback("Floating bottom bar is available in the Windows desktop app.", "error");
        return;
      }
      const res = await api().start_floating_bar();
      setSettingsFeedback(
        (res && res.message) || "Updated floating bottom bar.",
        res && res.ok ? "ok" : "error"
      );
    });
  }

  if (winStopBarBtn) {
    winStopBarBtn.addEventListener("click", async () => {
      if (typeof api().stop_floating_bar !== "function") return;
      const res = await api().stop_floating_bar();
      setSettingsFeedback(
        (res && res.message) || "Floating bottom bar hidden.",
        res && res.ok ? "ok" : "error"
      );
    });
  }

  if (winHideMainBtn) {
    winHideMainBtn.addEventListener("click", async () => {
      if (typeof api().hide_main_window !== "function") return;
      const res = await api().hide_main_window();
      if (res && res.message) setSettingsFeedback(res.message, res.ok ? "ok" : "error");
    });
  }

  if (winStartupToggle) {
    winStartupToggle.addEventListener("change", async () => {
      if (typeof api().set_windows_startup !== "function") return;
      const res = await api().set_windows_startup(Boolean(winStartupToggle.checked));
      if (!res || !res.ok) {
        winStartupToggle.checked = Boolean(res && res.enabled);
      }
      setSettingsFeedback(
        (res && res.message) || "Updated Windows startup preference.",
        res && res.ok ? "ok" : "error"
      );
    });
  }

  if (winTestCursorBtn) {
    winTestCursorBtn.addEventListener("click", async () => {
      if (typeof api().run_windows_cursor_test !== "function") {
        setSettingsFeedback("Cursor test is available on Windows desktop.", "error");
        return;
      }
      winTestCursorBtn.disabled = true;
      try {
        const res = await api().run_windows_cursor_test();
        setSettingsFeedback(
          (res && res.message) || "Cursor test finished.",
          res && res.ok ? "ok" : "error"
        );
      } catch (err) {
        setSettingsFeedback((err && err.message) || "Cursor test failed.", "error");
      } finally {
        winTestCursorBtn.disabled = false;
      }
    });
  }

  document.querySelectorAll("[data-win-setting]").forEach((btn) => {
    btn.addEventListener("click", () => {
      openWindowsSettingsShortcut(btn.getAttribute("data-win-setting") || "");
    });
  });

  if (winPermAcceptAllBtn) {
    winPermAcceptAllBtn.addEventListener("click", () => {
      if (isAndroidPermGateMode()) {
        if (typeof window.QuadrisAndroid.requestAllRuntimePermissions === "function") {
          window.QuadrisAndroid.requestAllRuntimePermissions();
        }
        renderWindowsPermissionsList();
        return;
      }
      if (!winPermList) return;
      winPermList.querySelectorAll(".win-perm-check").forEach((box) => {
        box.checked = true;
      });
      if (winPermError) winPermError.textContent = "";
      updateWindowsPermProgress();
    });
  }

  if (winPermContinueBtn) {
    winPermContinueBtn.addEventListener("click", async () => {
      if (isAndroidPermGateMode()) {
        const st = refreshAndroidPermissionsSnapshot();
        const useLimited = Boolean(st && !st.allGranted);
        const rawRes = useLimited && typeof window.QuadrisAndroid.completeAndroidPermissionsSetupLimited === "function"
          ? window.QuadrisAndroid.completeAndroidPermissionsSetupLimited()
          : window.QuadrisAndroid.completeAndroidPermissionsSetup();
        const res = parseAndroidJson(rawRes);
        if (!res || !res.accepted) {
          if (winPermError) {
            winPermError.textContent = (res && res.error) || "Could not finish permissions setup.";
          }
          renderWindowsPermissionsList();
          return;
        }
        androidPermissionsAccepted = true;
        syncWindowsPermissionsGate();
        appendMessage(
          "Quadris",
          res.limitedMode
            ? "Started in Board/Limited Mode (cursor & screenshots disabled while Accessibility is off). Chat, memory, voice, and direct app launching still work!"
            : "All Android permissions allowed once. Quadris can now use mic, floating bar, cursor, and see your screen.",
          false
        );
        return;
      }
      if (!winPermList) return;
      const grantedMap = {};
      winPermList.querySelectorAll(".win-perm-check").forEach((box) => {
        const key = box.dataset.permKey;
        if (key) grantedMap[key] = Boolean(box.checked);
      });
      winPermContinueBtn.disabled = true;
      if (winPermError) winPermError.textContent = "";
      try {
        const res = await api().accept_desktop_permissions(grantedMap);
        if (!res || res.ok === false) {
          if (winPermError) {
            winPermError.textContent = (res && res.error) || "Accept all required permissions to continue.";
          }
          updateWindowsPermProgress();
          return;
        }
        desktopPermissionsRequired = Boolean(res.required);
        desktopPermissionsAccepted = Boolean(res.accepted);
        if (Array.isArray(res.items)) {
          desktopPermissionItems = res.items;
        }
        syncWindowsPermissionsGate();
        if (lastUnlockedState) {
          await applyInitialStateFromBridge();
          appendMessage("Quadris", "All Windows permissions accepted. Quadris is ready.", false);
        }
      } catch (err) {
        if (winPermError) {
          winPermError.textContent = (err && err.message) || "Could not save permissions.";
        }
        updateWindowsPermProgress();
      }
    });
  }

  async function triggerDeviceCheckFromUi() {
    if (deviceCheckModal) deviceCheckModal.classList.add("hidden");
    const logHook = vercelWebBridge && typeof vercelWebBridge.logDeviceScan === "function"
      ? vercelWebBridge.logDeviceScan
      : null;
    const result = await runMobileDeviceCheck(logHook);
    appendMessage("Quadris", result.summaryLine, false);
  }

  if (deviceAllowBtn) {
    deviceAllowBtn.addEventListener("click", triggerDeviceCheckFromUi);
  }

  if (deviceSkipBtn) {
    deviceSkipBtn.addEventListener("click", () => {
      try {
        localStorage.setItem(DEVICE_CHECKED_KEY, "skipped");
      } catch (_) {}
      if (deviceCheckModal) deviceCheckModal.classList.add("hidden");
    });
  }

  if (rescanDevicesBtn) {
    rescanDevicesBtn.addEventListener("click", async () => {
      rescanDevicesBtn.disabled = true;
      try {
        await triggerDeviceCheckFromUi();
        setSettingsFeedback("Device check updated.", "ok");
      } finally {
        rescanDevicesBtn.disabled = false;
      }
    });
  }

  if (setCloudLimit) setCloudLimit.addEventListener("input", renderUsageLimits);
  if (setHistoryLimit) setHistoryLimit.addEventListener("input", renderUsageLimits);

  if (startFloatingBarBtn) {
    startFloatingBarBtn.addEventListener("click", () => {
      if (!hasAndroidBridge() || typeof window.QuadrisAndroid.startFloatingBar !== "function") return;
      const res = parseAndroidJson(window.QuadrisAndroid.startFloatingBar());
      setSettingsFeedback(
        (res && (res.message || res.error)) || "Updated floating bar.",
        res && res.ok ? "ok" : "error"
      );
      setTimeout(refreshAndroidControlStatus, 350);
    });
  }

  if (stopFloatingBarBtn) {
    stopFloatingBarBtn.addEventListener("click", () => {
      if (!hasAndroidBridge() || typeof window.QuadrisAndroid.stopFloatingBar !== "function") return;
      const res = parseAndroidJson(window.QuadrisAndroid.stopFloatingBar());
      setSettingsFeedback(
        (res && (res.message || res.error)) || "Stopped floating bar.",
        res && res.ok ? "ok" : "error"
      );
      setTimeout(refreshAndroidControlStatus, 250);
    });
  }

  if (androidOverlayPermBtn) {
    androidOverlayPermBtn.addEventListener("click", () => {
      if (!hasAndroidBridge() || typeof window.QuadrisAndroid.requestOverlayPermission !== "function") return;
      const res = parseAndroidJson(window.QuadrisAndroid.requestOverlayPermission());
      setSettingsFeedback(
        (res && (res.message || res.error)) || "Opened overlay permission screen.",
        res && res.ok ? "ok" : "error"
      );
    });
  }

  if (androidAccSettingsBtn) {
    androidAccSettingsBtn.addEventListener("click", () => {
      if (!hasAndroidBridge() || typeof window.QuadrisAndroid.openAccessibilitySettings !== "function") return;
      const res = parseAndroidJson(window.QuadrisAndroid.openAccessibilitySettings());
      setSettingsFeedback(
        (res && (res.message || res.error)) || "Opened accessibility settings.",
        res && res.ok ? "ok" : "error"
      );
    });
  }

  if (resetCloudUsageBtn) {
    resetCloudUsageBtn.addEventListener("click", async () => {
      resetCloudUsageBtn.disabled = true;
      await ensurePythonWebConnected();
      try {
        const res = await api().reset_cloud_usage();
        if (res && res.usage_limits) {
          currentUsageLimits = res.usage_limits;
          renderUsageLimits();
          setSettingsFeedback("Cloud API usage counter reset to 0%.", "ok");
        }
      } catch (err) {
        setSettingsFeedback("Could not reset counter: " + (err && err.message ? err.message : err), "error");
      } finally {
        resetCloudUsageBtn.disabled = false;
      }
    });
  }

  settingsBtn.addEventListener("click", async () => {
    closeTopMenu();
    await ensurePythonWebConnected();
    try {
      const data = await api().get_settings();
      if (data && data.ok === false) {
        if (/locked/i.test(String(data.error || ""))) setAuthUnlocked(false);
        appendMessage("Quadris", data.error || "Cannot open settings right now.", true);
        return;
      }
      populateSettingsForm(data || {});
      settingsModal.classList.remove("hidden");
    } catch (err) {
      appendMessage("Quadris", "Cannot open settings: " + (err && err.message ? err.message : err), true);
    }
  });

  function collectSettingsPayload() {
    const setRouterModelEl = document.getElementById("set-router-model");
    const payload = {
      ai_provider: setProvider.value,
      ollama_model: setOllamaModel.value,
      cloud_model: setCloudModel ? setCloudModel.value.trim() : "",
      router_model: setRouterModelEl ? setRouterModelEl.value.trim() : "",
      history_limit: Number(setHistoryLimit ? setHistoryLimit.value : 20),
      cloud_request_limit: Number(setCloudLimit ? setCloudLimit.value : 1000),
      allowed_folders: setAllowedFolders.value.split(/\r?\n/).map((s) => s.trim()).filter(Boolean),
      allowed_apps_text: setAllowedApps.value,
      allowed_mobile_apps_text: setMobileApps ? setMobileApps.value : DEFAULT_MOBILE_APPS_TEXT,
      speech_language: setSpeechLanguage ? setSpeechLanguage.value : "auto",
      stt_model_size: setSttModelSize ? setSttModelSize.value : "base",
      save_history_enabled: Boolean(setSaveHistory.checked),
    };
    const pastedKey = setCloudApiKey ? setCloudApiKey.value.trim() : "";
    if (pastedKey) {
      payload.session_api_key = pastedKey;
    }
    if (setSupabaseUrl) {
      let supaUrl = setSupabaseUrl.value.trim().replace(/\/+$/, "");
      if (supaUrl && !/^https?:\/\//i.test(supaUrl)) supaUrl = "https://" + supaUrl;
      payload.supabase_url = supaUrl;
    }
    if (setSupabaseSyncId) {
      payload.supabase_sync_id = setSupabaseSyncId.value.trim() || "quadris_primary";
    }
    const pastedSupaKey = setSupabaseKey ? setSupabaseKey.value.trim() : "";
    if (pastedSupaKey) {
      sessionSupabaseKey = pastedSupaKey;
      payload.session_supabase_key = pastedSupaKey;
    }
    return payload;
  }

  let syncDebounceTimer = null;

  async function runSupabaseSyncNow(isManual = false) {
    if (!api() || typeof api().sync_with_cloud !== "function") return;
    if (isManual && supabaseSyncStatus) {
      supabaseSyncStatus.textContent = "Syncing...";
      supabaseSyncStatus.classList.remove("is-ok", "is-error");
    }
    try {
      let supaUrl = setSupabaseUrl ? setSupabaseUrl.value.trim().replace(/\/+$/, "") : "";
      if (supaUrl && !/^https?:\/\//i.test(supaUrl)) supaUrl = "https://" + supaUrl;
      const creds = {
        supabase_url: supaUrl,
        supabase_key: (setSupabaseKey ? setSupabaseKey.value.trim() : "") || sessionSupabaseKey,
        supabase_sync_id: setSupabaseSyncId ? setSupabaseSyncId.value.trim() : "quadris_primary",
      };
      const res = await api().sync_with_cloud(creds);
      if (res && res.ok) {
        const sc = Array.isArray(res.sessions) ? res.sessions.length : 0;
        const fc = Array.isArray(res.memory_facts) ? res.memory_facts.length : 0;
        if (supabaseSyncStatus) {
          supabaseSyncStatus.textContent = `Synced (${sc} chats, ${fc} facts).`;
          supabaseSyncStatus.classList.add("is-ok");
          supabaseSyncStatus.classList.remove("is-error");
        }
        const initial = await api().get_initial_state();
        if (initial && initial.unlocked && Array.isArray(initial.active_messages)) {
          replaceChatStreamMessages(initial.active_messages);
        }
      } else if (isManual && supabaseSyncStatus) {
        supabaseSyncStatus.textContent = (res && res.error) || "Supabase sync failed.";
        supabaseSyncStatus.classList.add("is-error");
        supabaseSyncStatus.classList.remove("is-ok");
      }
    } catch (err) {
      if (isManual && supabaseSyncStatus) {
        supabaseSyncStatus.textContent = "Sync error: " + (err && err.message ? err.message : err);
        supabaseSyncStatus.classList.add("is-error");
      }
    }
  }

  function scheduleQuietCloudSync() {
    if (!supabaseConfiguredOnServer && !sessionSupabaseKey) return;
    if (syncDebounceTimer) clearTimeout(syncDebounceTimer);
    syncDebounceTimer = setTimeout(() => {
      runSupabaseSyncNow(false);
    }, 1200);
  }

  if (syncNowBtn) {
    syncNowBtn.addEventListener("click", async () => {
      syncNowBtn.disabled = true;
      try {
        await ensurePythonWebConnected();
        await runSupabaseSyncNow(true);
      } finally {
        syncNowBtn.disabled = false;
      }
    });
  }

  testConnBtn.addEventListener("click", async () => {
    testConnBtn.disabled = true;
    setSettingsFeedback("Testing...", null);
    await ensurePythonWebConnected();
    try {
      const res = await api().test_connection(collectSettingsPayload());
      const msg = (res && (res.message || res.error)) || "";
      setSettingsFeedback(msg, res && res.ok ? "ok" : "error");
    } catch (err) {
      setSettingsFeedback("Connection check failed: " + (err && err.message ? err.message : err), "error");
    } finally {
      testConnBtn.disabled = false;
    }
  });

  settingsForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    await ensurePythonWebConnected();
    try {
      const res = await api().save_settings_form(collectSettingsPayload());
      if (!res || !res.ok) {
        setSettingsFeedback((res && (res.message || res.error)) || "Invalid settings.", "error");
        return;
      }
      browserMedia.setSpeechLanguageMode(
        setSpeechLanguage ? setSpeechLanguage.value : "auto"
      );
      if (hasAndroidBridge() && typeof window.QuadrisAndroid.setSpeechLanguage === "function") {
        try {
          window.QuadrisAndroid.setSpeechLanguage(setSpeechLanguage ? setSpeechLanguage.value : "auto");
        } catch (_) {}
      }
      if (hasAndroidBridge() && setAndroidServerUrl && typeof window.QuadrisAndroid.setServerUrl === "function") {
        let nextServer = setAndroidServerUrl.value.trim();
        if (nextServer && !/^https?:\/\//i.test(nextServer)) {
          nextServer = "https://" + nextServer;
        }
        const currentServer =
          typeof window.QuadrisAndroid.getServerUrl === "function"
            ? String(window.QuadrisAndroid.getServerUrl() || "").trim()
            : "";
        if (nextServer !== currentServer) {
          const androidRes = parseAndroidJson(window.QuadrisAndroid.setServerUrl(nextServer));
          if (!androidRes || !androidRes.ok) {
            setSettingsFeedback((androidRes && androidRes.error) || "Invalid Android Server URL.", "error");
            return;
          }
        }
      }
      if (setVoiceReply) {
        talkBack.setEnabled(setVoiceReply.checked);
      }
      if (setCloudApiKey) setCloudApiKey.value = "";
      if (setSupabaseKey) setSupabaseKey.value = "";
      settingsModal.classList.add("hidden");
    } catch (err) {
      setSettingsFeedback("Could not save settings: " + (err && err.message ? err.message : err), "error");
    }
  });

  settingsCloseBtn.addEventListener("click", () => settingsModal.classList.add("hidden"));
  settingsCancelBtn.addEventListener("click", () => settingsModal.classList.add("hidden"));

  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape") return;
    closeTopMenu();
    if (!confirmModal.classList.contains("hidden")) {
      resolveConfirm(false);
    } else if (!settingsModal.classList.contains("hidden")) {
      settingsModal.classList.add("hidden");
    } else if (!historyModal.classList.contains("hidden")) {
      historyModal.classList.add("hidden");
    } else if (stepsModal && !stepsModal.classList.contains("hidden")) {
      stepsModal.classList.add("hidden");
    } else if (routinesModal && !routinesModal.classList.contains("hidden")) {
      routinesModal.classList.add("hidden");
    }
  });

  let lastPingError = "";

  async function detectPythonWebBackend() {
    if (hasPyWebView()) return false;
    const proto = window.location ? window.location.protocol : "";
    if (proto === "file:" && hasAndroidBridge()) {
      lastPingError = "";
      return false;
    }
    const candidates = proto === "file:" ? [] : [""];
    if (proto !== "file:" && window.location && window.location.hostname && window.location.port !== "8091") {
      candidates.push(proto + "//" + window.location.hostname + ":8091");
    }
    for (const fallbackBase of ["http://localhost:8091", "http://127.0.0.1:8091"]) {
      if (!candidates.includes(fallbackBase)) candidates.push(fallbackBase);
    }

    const errors = [];
    for (const base of candidates) {
      try {
        const resp = await fetch(base + "/api/ping?ts=" + Date.now(), { cache: "no-store" });
        if (!resp.ok) {
          errors.push((base || "same-origin") + ": HTTP " + resp.status);
          continue;
        }
        const data = await resp.json();
        if (data && data.ok && data.mode === "python_web") {
          lastPingError = "";
          pythonWebBridge = createPythonWebBridge(base);
          return true;
        }
        if (data && data.ok && data.mode === "vercel_web") {
          lastPingError = "";
          supabaseConfiguredOnServer = Boolean(data.supabase_configured);
          vercelWebBridge = createVercelWebBridge(base, data);
          return true;
        }
      } catch (err) {
        errors.push((base || "same-origin") + ": " + (err && err.message ? err.message : "unreachable"));
      }
    }
    lastPingError = errors.join("; ");
    return false;
  }

  let backendSyncInFlight = null;

  async function applyInitialStateFromBridge() {
    linkPill.textContent = hasPyWebView()
      ? "Desktop Core"
      : pythonWebBridge
        ? "Connected"
        : vercelWebBridge
          ? "Vercel Cloud"
          : hasAndroidBridge()
            ? "Android Offline"
            : "Offline Preview";
    try {
      const initial = await api().get_initial_state();
      if (!initial || initial.ok === false) return;
      desktopPermissionsRequired = Boolean(initial.desktop_permissions_required);
      desktopPermissionsAccepted = Boolean(initial.desktop_permissions_accepted);
      if (Array.isArray(initial.desktop_permission_items)) {
        desktopPermissionItems = initial.desktop_permission_items;
      }
      setAuthUnlocked(Boolean(initial.unlocked));
      if (initial.model_label) modelPill.textContent = String(initial.model_label);
      if (cloudWarningPill) {
        cloudWarningPill.classList.toggle("hidden", !Boolean(initial.cloud_active));
      }
      if (saveHistoryToggle && typeof initial.save_history_enabled === "boolean") {
        saveHistoryToggle.checked = initial.save_history_enabled;
      }
      if (initial.speech_language) {
        browserMedia.setSpeechLanguageMode(initial.speech_language);
      }
      if (initial.active_session_id) {
        activeHistorySessionId = initial.active_session_id;
      }
      if (initial.unlocked && Array.isArray(initial.active_messages)) {
        replaceChatStreamMessages(initial.active_messages);
      } else {
        replaceChatStreamMessages([]);
      }
      renderActionLog(initial.action_log || []);
      setStatus(initial.status || "Ready");
      if (initial.unlocked && (supabaseConfiguredOnServer || sessionSupabaseKey)) {
        scheduleQuietCloudSync();
      }
    } catch (_) {}
  }

  async function ensurePythonWebConnected() {
    if (hasPyWebView() || pythonWebBridge || vercelWebBridge) return true;
    if (!backendSyncInFlight) {
      backendSyncInFlight = (async () => {
        const found = await detectPythonWebBackend();
        if (found) {
          await applyInitialStateFromBridge();
        }
        return found;
      })().finally(() => {
        backendSyncInFlight = null;
      });
    }
    return backendSyncInFlight;
  }

  async function initFrontend() {
    if (!hasPyWebView() && !pythonWebBridge && !vercelWebBridge) {
      await detectPythonWebBackend();
    }
    await applyInitialStateFromBridge();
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
