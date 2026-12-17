(() => {
  "use strict";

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
  const recordingBannerText = document.getElementById("recording-banner-text");
  const cameraBanner = document.getElementById("camera-banner");
  const cameraOffBtn = document.getElementById("camera-off-btn");
  const cameraStage = document.getElementById("camera-stage");
  const cameraVideo = document.getElementById("camera-video");
  const cameraFrameImg = document.getElementById("camera-frame-img");
  const cameraFeedPlaceholder = document.getElementById("camera-feed-placeholder");
  const cameraCueLabel = document.getElementById("camera-cue-label");
  const cameraInspectBtn = document.getElementById("camera-inspect-btn");
  const cameraPipOffBtn = document.getElementById("camera-pip-off-btn");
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
  const setCloudModel = document.getElementById("set-cloud-model");
  const setCloudApiKey = document.getElementById("set-cloud-api-key");
  const cloudKeyBadge = document.getElementById("cloud-key-badge");
  const cloudFieldsGroup = document.getElementById("cloud-fields-group");
  const ollamaFieldsGroup = document.getElementById("ollama-fields-group");
  const setAllowedFolders = document.getElementById("set-allowed-folders");
  const setAllowedApps = document.getElementById("set-allowed-apps");
  const setVoiceSpeed = document.getElementById("set-voice-speed");
  const voiceSpeedValue = document.getElementById("voice-speed-value");
  const setVoiceMuted = document.getElementById("set-voice-muted");
  const setSaveHistory = document.getElementById("set-save-history");

  let isBusy = false;
  let activeConfirmId = null;
  let localConfirmCounter = 0;
  const localPendingConfirms = new Map();

  function askLocalConfirm(summary) {
    return new Promise((resolve) => {
      localConfirmCounter -= 1;
      const id = localConfirmCounter;
      localPendingConfirms.set(id, resolve);
      window.quadrisOnEvent({ type: "confirm_request", confirm_id: id, summary });
    });
  }

  function clearLocalConfirms() {
    for (const resolve of localPendingConfirms.values()) resolve(false);
    localPendingConfirms.clear();
  }

  function createBrowserMediaController() {
    const SILENCE_AUTO_SEND_MS = 2000;
    const mediaState = {
      recording: false,
      cameraActive: false,
      mediaStream: null,
      recognition: null,
      silenceTimer: null,
      speechErrorHandled: false,
      speechFinal: "",
      speechInterim: "",
    };

    function clearSilenceTimer() {
      if (mediaState.silenceTimer) {
        clearTimeout(mediaState.silenceTimer);
        mediaState.silenceTimer = null;
      }
    }

    function stopBrowserCamera() {
      if (mediaState.mediaStream) {
        try {
          for (const track of mediaState.mediaStream.getTracks()) {
            track.stop();
          }
        } catch (_) {}
        mediaState.mediaStream = null;
      }
      mediaState.cameraActive = false;
      window.quadrisOnEvent({ type: "camera_stream", stream: null });
      window.quadrisOnEvent({ type: "camera", active: false });
    }

    function stopSpeech() {
      if ("speechSynthesis" in window) {
        try {
          window.speechSynthesis.cancel();
        } catch (_) {}
      }
    }

    function speakText(text, speed) {
      if (!("speechSynthesis" in window) || !text) return;
      try {
        window.speechSynthesis.cancel();
        if (window.speechSynthesis.paused) {
          window.speechSynthesis.resume();
        }
        const utter = new SpeechSynthesisUtterance(String(text));
        utter.lang = "en-US";
        utter.volume = 1;
        utter.rate = Math.max(0.6, Math.min(2.0, Number(speed || 185) / 185));
        window.speechSynthesis.speak(utter);
      } catch (_) {}
    }

    function primeSpeech() {
      if (!("speechSynthesis" in window)) return;
      try {
        const probe = new SpeechSynthesisUtterance(" ");
        probe.volume = 0;
        probe.rate = 2;
        window.speechSynthesis.speak(probe);
      } catch (_) {}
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

      const SpeechRecognitionCtor = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!SpeechRecognitionCtor) {
        const msg =
          "Speech-to-text is not supported in this browser. Open Quadris desktop (python main.py) for offline faster-whisper voice recognition, or use Chrome/Edge.";
        window.quadrisOnEvent({ type: "recording", active: false });
        window.quadrisOnEvent({ type: "chat_message", sender: "Quadris", text: msg, is_error: true });
        window.quadrisOnEvent({ type: "status", status: "Error" });
        return { ok: false, recording: false, error: msg };
      }

      if (!window.isSecureContext) {
        const msg =
          "Browser blocked microphone access because this page is not on localhost or HTTPS. Open http://localhost:8090 or desktop python main.py.";
        window.quadrisOnEvent({ type: "recording", active: false });
        window.quadrisOnEvent({ type: "chat_message", sender: "Quadris", text: msg, is_error: true });
        window.quadrisOnEvent({ type: "status", status: "Error" });
        return { ok: false, recording: false, error: msg };
      }

      const rec = new SpeechRecognitionCtor();
      rec.lang = "en-US";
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
          "not-allowed": "Microphone permission denied. Allow microphone access in your browser settings.",
          "service-not-allowed": "Microphone permission was blocked by browser policy.",
          "no-speech": "No speech detected. Tap Mic and speak closer to the microphone.",
          "audio-capture": "No working microphone found on this device.",
          network: "Browser speech recognition requires network access in Chrome; run python main.py for offline Whisper STT.",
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
        if (mediaState.speechErrorHandled) return;
        if (transcript) {
          window.quadrisOnEvent({ type: "stt_text", text: transcript, auto_send: true });
        } else {
          window.quadrisOnEvent({
            type: "chat_message",
            sender: "Quadris",
            text: "No speech was detected. Tap Mic and speak clearly.",
            is_error: true,
          });
          window.quadrisOnEvent({ type: "status", status: "Ready" });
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
          text: "Could not start microphone recognition: " + err,
          is_error: true,
        });
        window.quadrisOnEvent({ type: "status", status: "Error" });
        return { ok: false, recording: false };
      }

      window.quadrisOnEvent({ type: "recording", active: true });
      window.quadrisOnEvent({ type: "status", status: "Listening" });
      return { ok: true, recording: true };
    }

    async function toggleCamera(logFn) {
      if (mediaState.cameraActive) {
        stopBrowserCamera();
        if (logFn) logFn("webcam_off", "ok", "Turned camera off.");
        return { ok: true, camera_active: false };
      }
      const ok = await askLocalConfirm(
        "Allow Quadris to open your webcam to preview your face and describe visible expressions only?\n\nNothing is recorded or saved."
      );
      if (!ok) {
        if (logFn) logFn("describe_webcam_expression", "cancelled", "Camera permission denied.");
        window.quadrisOnEvent({ type: "camera", active: false });
        window.quadrisOnEvent({
          type: "chat_message",
          sender: "Quadris",
          text: "Camera stayed off.",
          is_error: false,
        });
        return { ok: false, camera_active: false };
      }
      if (!window.isSecureContext || !navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        const msg =
          "Camera preview is unavailable here (requires localhost/HTTPS in browser, or desktop python main.py).";
        if (logFn) logFn("describe_webcam_expression", "error", msg);
        window.quadrisOnEvent({ type: "camera", active: false });
        window.quadrisOnEvent({ type: "chat_message", sender: "Quadris", text: msg, is_error: true });
        return { ok: false, camera_active: false, error: msg };
      }
      try {
        let stream;
        try {
          stream = await navigator.mediaDevices.getUserMedia({
            video: { facingMode: "user", width: { ideal: 640 }, height: { ideal: 480 } },
            audio: false,
          });
        } catch (_) {
          stream = await navigator.mediaDevices.getUserMedia({
            video: true,
            audio: false,
          });
        }
        mediaState.mediaStream = stream;
        mediaState.cameraActive = true;
        if (logFn) logFn("describe_webcam_expression", "ok", "Live camera preview started (nothing recorded).");
        window.quadrisOnEvent({ type: "camera", active: true, mode: "stream" });
        window.quadrisOnEvent({ type: "camera_stream", stream });
        window.quadrisOnEvent({
          type: "camera_cue",
          text: "Center face in frame — nothing recorded",
        });
        window.quadrisOnEvent({
          type: "chat_message",
          sender: "Quadris",
          text: "Camera preview opened in the small HUD screen (nothing recorded).",
          is_error: false,
        });
        return { ok: true, camera_active: true };
      } catch (err) {
        stopBrowserCamera();
        const msg = "Could not open browser camera: " + (err && err.message ? err.message : err);
        if (logFn) logFn("describe_webcam_expression", "error", msg);
        window.quadrisOnEvent({ type: "chat_message", sender: "Quadris", text: msg, is_error: true });
        return { ok: false, camera_active: false, error: msg };
      }
    }

    function stopAllMedia() {
      clearSilenceTimer();
      mediaState.speechErrorHandled = true;
      mediaState.recording = false;
      if (mediaState.recognition) {
        try {
          mediaState.recognition.abort();
        } catch (_) {}
        mediaState.recognition = null;
      }
      stopBrowserCamera();
      stopSpeech();
      clearLocalConfirms();
      window.quadrisOnEvent({ type: "recording", active: false });
    }

    return {
      get cameraActive() {
        return mediaState.cameraActive;
      },
      toggleMic,
      toggleCamera,
      stopCamera: stopBrowserCamera,
      stopAllMedia,
      speakText,
      primeSpeech,
      analyzePreview() {
        if (!mediaState.cameraActive) return { ok: false, error: "Camera is off." };
        const msg =
          "Camera preview is live. MediaPipe expression detection runs in desktop python main.py.";
        window.quadrisOnEvent({ type: "camera_cue", text: msg });
        return { ok: true, description: msg };
      },
    };
  }

  const browserMedia = createBrowserMediaController();

  function isCameraOpenCommand(text) {
    return /^(?:hey\s+quadris[\s,:-]*|please\s+|can\s+you\s+|could\s+you\s+)*(?:open\s+camera|turn\s+on(?:\s+the)?\s+camera|show\s+camera|show\s+my\s+face|start\s+camera|camera\s+on|open\s+webcam)[.!?]*$/i.test(
      String(text || "").trim()
    );
  }

  function isCameraCloseCommand(text) {
    return /^(?:hey\s+quadris[\s,:-]*|please\s+|can\s+you\s+|could\s+you\s+)*(?:close\s+camera|turn\s+off(?:\s+the)?\s+camera|stop\s+camera|camera\s+off|hide\s+camera)[.!?]*$/i.test(
      String(text || "").trim()
    );
  }

  // Salted SHA-256 hash for browser preview lock screen (never stores plaintext password).
  const ACCESS_SALT = "quadris-v1-access-salt";
  const ACCESS_SHA256_HEX = "d4a2b1f9e3b3907d0e947893aad36e4132b2c279e03868fd7989ea08423453fa";
  const PREVIEW_STORAGE_KEY = "quadris_preview_state_v2";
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
        cloud_model: "nvidia/nemotron-3.5-lightning-30b-a3b",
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
      if (state.settings.ai_provider === "cloud") {
        return "MODEL: cloud (" + (state.settings.cloud_model || "nvidia/nemotron-3.5-lightning-30b-a3b") + ")";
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

    return {
      async get_initial_state() {
        return {
          unlocked: state.unlocked,
          model_label: modelLabel(),
          cloud_active: state.settings.ai_provider === "cloud",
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

        function matchPreviewSiteSearch(rawText) {
          const endpoints = {
            youtube: (q) => "https://www.youtube.com/results?search_query=" + encodeURIComponent(q),
            google: (q) => "https://www.google.com/search?q=" + encodeURIComponent(q),
            github: (q) => "https://github.com/search?q=" + encodeURIComponent(q),
            wikipedia: (q) => "https://en.wikipedia.org/w/index.php?search=" + encodeURIComponent(q),
            reddit: (q) => "https://www.reddit.com/search/?q=" + encodeURIComponent(q),
            amazon: (q) => "https://www.amazon.in/s?k=" + encodeURIComponent(q),
          };
          const patterns = [
            /^(?:open|launch|go\s+to|visit)\s+([a-z0-9.\s]+?)\s+(?:and|then)\s+(?:search(?:\s+for)?|find|look\s+up)\s+(.+?)[.!?]*$/i,
            /^search\s+(?:on\s+)?(youtube|google|github|wikipedia|reddit|amazon)\s+(?:for\s+)?(.+?)[.!?]*$/i,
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
            /^(?:search(?:\s+for)?|find)\s+(.+?)\s+(?:on|in)\s+(youtube|google|github|wikipedia|reddit|amazon)[.!?]*$/i
          );
          if (rev && rev[1].trim()) {
            const fn = endpoints[rev[2].trim().toLowerCase()];
            if (fn) return fn(rev[1].trim());
          }
          return null;
        }

        const timer = setTimeout(async () => {
          const cleaned = stripPolite(text);
          const lower = cleaned.toLowerCase();
          let reply = "";
          let isError = false;

          const siteSearchUrl = matchPreviewSiteSearch(cleaned);
          const visitMatch = cleaned.match(/^(?:go\s+to|visit|browse(?:\s+to)?)\s+(.+?)[.!?]*$/i);
          const openMatch = cleaned.match(/^(?:open|launch|start)(?:\s+up)?\s+(.+?)[.!?]*$/i);
          const webMatch = cleaned.match(/^(?:web\s+search(?:\s+for)?|search\s+(?:the\s+web|online)(?:\s+for)?|google)\s+(.+?)[.!?]*$/i);
          const fileMatch = cleaned.match(/^(?:search\s+files(?:\s+for)?|find\s+files?(?:\s+named)?)\s+(.+?)[.!?]*$/i);
          const folderMatch = cleaned.match(/^(?:create|make)(?:\s+a)?\s+(?:folder|directory)(?:\s+at|\s+named)?\s+(.+?)[.!?]*$/i);

          if (
            /^(?:hi|hello|hey|good\s+(?:morning|afternoon|evening)|yo)(?:\s+(?:quadris|bro|there|assistant))?[!.,\s]*$/i.test(
              cleaned
            )
          ) {
            reply = "Hello! I am Quadris. How can I help you today?";
          } else if (/^(?:how\s+are\s+you|how\s+r\s+u|whats\s+up|what's\s+up)[?!.,\s]*$/i.test(cleaned)) {
            reply = "I am online and ready. Tell me what website, app, or question you have.";
          } else if (/^(?:who\s+are\s+you|what\s+is\s+your\s+name)[?!.,\s]*$/i.test(cleaned)) {
            reply = "I am Quadris, your desktop and web assistant.";
          } else if (/^(?:what\s+can\s+you\s+do|help|commands)[?!.,\s]*$/i.test(cleaned)) {
            reply = "I can chat with you, open websites like YouTube or GitHub, search YouTube ('open youtube and search for AI'), search files, create folders with confirmation, and check your camera preview.";
          } else if (/^(?:thanks|thank\s+you|thx)[!.,\s]*$/i.test(cleaned)) {
            reply = "You are welcome! Let me know if you need anything else.";
          } else if (siteSearchUrl) {
            window.open(siteSearchUrl, "_blank", "noopener,noreferrer");
            pushLog("open_website", "ok", "Opened search URL " + siteSearchUrl);
            reply = "Opened " + siteSearchUrl + ".";
          } else if (visitMatch && matchPreviewWebsite(visitMatch[1])) {
            const url = matchPreviewWebsite(visitMatch[1]);
            window.open(url, "_blank", "noopener,noreferrer");
            pushLog("open_website", "ok", "Opened website " + url);
            reply = "Opened website " + url + ".";
          } else if (isCameraOpenCommand(cleaned)) {
            window.quadrisOnEvent({ type: "busy", busy: false });
            window.quadrisOnEvent({ type: "status", status: "Ready" });
            if (browserMedia.cameraActive) {
              reply = "Camera preview is already active in the top-right window.";
            } else {
              await this.toggle_camera();
              return;
            }
          } else if (isCameraCloseCommand(cleaned)) {
            if (browserMedia.cameraActive) {
              browserMedia.stopCamera();
              pushLog("webcam_off", "ok", "Turned camera off.");
              reply = "Turned camera off.";
            } else {
              reply = "Camera is already off.";
            }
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
              isError = true;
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
            const ok = await askLocalConfirm("Allow Quadris to create folder?\n\nPath: " + folderPath);
            if (!ok) {
              pushLog("create_folder", "cancelled", "Cancelled by user.");
              reply = "Cancelled folder creation.";
            } else {
              pushLog("create_folder", "ok", "Confirmed folder action for " + folderPath);
              reply = "Folder creation confirmed for '" + folderPath + "' (writes to disk in desktop mode).";
            }
          } else {
            const originNote = window.location && window.location.origin ? window.location.origin : "this page";
            const reasonNote = lastPingError ? " (" + lastPingError + ")" : "";
            reply =
              "Preview mode on " +
              originNote +
              reasonNote +
              ". Open http://127.0.0.1:8091 OR stop the old http.server on 8090 and run 'python3 main.py --web --port 8090' for full NVIDIA Cloud AI.";
          }

          if (state.settings.save_history_enabled) {
            state.history.push({ timestamp: new Date().toISOString(), role: "assistant", content: reply });
            persist();
          }
          window.quadrisOnEvent({ type: "busy", busy: false });
          window.quadrisOnEvent({ type: "chat_message", sender: "Quadris", text: reply, is_error: isError });
          if (!state.settings.voice_muted && !isError) {
            browserMedia.speakText(reply, state.settings.voice_speed);
          }
          window.quadrisOnEvent({ type: "status", status: "Ready" });
        }, 280);
        state.timers.push(timer);
        return { ok: true };
      },
      async toggle_microphone() {
        if (!state.unlocked) return { ok: false, error: "Locked." };
        return browserMedia.toggleMic();
      },
      async toggle_camera() {
        if (!state.unlocked) return { ok: false, error: "Locked." };
        return browserMedia.toggleCamera(pushLog);
      },
      async analyze_camera_expression() {
        if (!state.unlocked) return { ok: false, error: "Locked." };
        return browserMedia.analyzePreview();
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
        return state.unlocked ? state.history : [];
      },
      async request_delete_history() {
        if (!state.unlocked) return { ok: false };
        const ok = await askLocalConfirm("Delete all saved conversation history?");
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
        if (payload.ai_provider === "cloud") {
          return {
            ok: false,
            message:
              "Cloud API keys stay out of browser JS for security. Set QUADRIS_CLOUD_API_KEY and run desktop python main.py.",
          };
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
          cloud_active: state.settings.ai_provider === "cloud",
          save_history_enabled: state.settings.save_history_enabled,
        });
        return { ok: true };
      },
    };
  }

  function createPythonWebBridge(apiBase = "") {
    let eventSource = null;

    function ensureEvents() {
      if (eventSource) return;
      eventSource = new EventSource(apiBase + "/api/events");
      eventSource.onmessage = (evt) => {
        if (!evt.data) return;
        try {
          window.quadrisOnEvent(JSON.parse(evt.data));
        } catch (_) {}
      };
    }

    async function callRpc(method, args = []) {
      const resp = await fetch(apiBase + "/api/call", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ method, args }),
      });
      const payload = await resp.json();
      if (!resp.ok || !payload.ok) {
        return { ok: false, error: payload.error || "Python web bridge call failed." };
      }
      return payload.result;
    }

    return {
      connectEvents: ensureEvents,
      async get_initial_state() {
        ensureEvents();
        return callRpc("get_initial_state");
      },
      async unlock_app(password) {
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
        if (isCameraOpenCommand(text)) {
          window.quadrisOnEvent({ type: "busy", busy: false });
          window.quadrisOnEvent({ type: "status", status: "Ready" });
          if (browserMedia.cameraActive) {
            window.quadrisOnEvent({
              type: "chat_message",
              sender: "Quadris",
              text: "Camera preview is already active in the small HUD screen.",
              is_error: false,
            });
            return { ok: true };
          }
          await this.toggle_camera();
          return { ok: true };
        }
        if (isCameraCloseCommand(text)) {
          browserMedia.stopCamera();
          window.quadrisOnEvent({ type: "busy", busy: false });
          window.quadrisOnEvent({ type: "status", status: "Ready" });
          window.quadrisOnEvent({
            type: "chat_message",
            sender: "Quadris",
            text: "Turned camera off.",
            is_error: false,
          });
          return { ok: true };
        }
        return callRpc("send_message", [text]);
      },
      async toggle_microphone() {
        if (window.SpeechRecognition || window.webkitSpeechRecognition) {
          return browserMedia.toggleMic();
        }
        return callRpc("toggle_microphone");
      },
      async toggle_camera() {
        return browserMedia.toggleCamera(null);
      },
      async analyze_camera_expression() {
        return browserMedia.analyzePreview();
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
      async request_delete_history() {
        return callRpc("request_delete_history");
      },
      async get_settings() {
        return callRpc("get_settings");
      },
      async test_connection(payload) {
        return callRpc("test_connection", [payload]);
      },
      async save_settings_form(payload) {
        return callRpc("save_settings_form", [payload]);
      },
    };
  }

  const previewBridge = createPreviewBridge();
  let pythonWebBridge = null;

  function hasPyWebView() {
    return Boolean(window.pywebview && window.pywebview.api);
  }

  function api() {
    if (hasPyWebView()) return window.pywebview.api;
    if (pythonWebBridge) return pythonWebBridge;
    return previewBridge;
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

    browserMedia.primeSpeech();
    await ensurePythonWebConnected();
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
      if (confirmId < 0) {
        const resolver = localPendingConfirms.get(confirmId);
        if (resolver) {
          localPendingConfirms.delete(confirmId);
          resolver(Boolean(approved));
        }
        return;
      }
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
        if (event.active && recordingBannerText) {
          recordingBannerText.textContent = "VOICE INPUT ACTIVE — Speak now (auto-sends after 2s pause)";
        }
        recordingBanner.classList.toggle("hidden", !event.active);
        micBtn.classList.toggle("recording", Boolean(event.active));
        micBtn.setAttribute("aria-pressed", String(Boolean(event.active)));
        break;
      case "recording_text":
        if (recordingBannerText) {
          recordingBannerText.textContent = 'LISTENING — "' + String(event.text || "") + '" (auto-sends after 2s pause)';
        }
        break;
      case "camera": {
        const active = Boolean(event.active);
        cameraBanner.classList.toggle("hidden", !active);
        if (cameraStage) cameraStage.classList.toggle("hidden", !active);
        camBtn.classList.toggle("active", active);
        camBtn.setAttribute("aria-pressed", String(active));
        camBtn.textContent = active ? "Cam Off" : "Cam";
        if (!active) {
          if (cameraVideo) {
            cameraVideo.srcObject = null;
            cameraVideo.classList.add("hidden");
          }
          if (cameraFrameImg) {
            cameraFrameImg.removeAttribute("src");
            cameraFrameImg.classList.add("hidden");
          }
          if (cameraFeedPlaceholder) cameraFeedPlaceholder.classList.remove("hidden");
          if (cameraCueLabel) cameraCueLabel.textContent = "RAM preview active — nothing recorded";
        }
        break;
      }
      case "camera_stream":
        if (cameraVideo) {
          cameraVideo.muted = true;
          cameraVideo.playsInline = true;
          cameraVideo.setAttribute("muted", "");
          cameraVideo.setAttribute("playsinline", "");
          cameraVideo.srcObject = event.stream || null;
          if (event.stream) {
            cameraVideo.classList.remove("hidden");
            if (cameraFrameImg) cameraFrameImg.classList.add("hidden");
            if (cameraFeedPlaceholder) cameraFeedPlaceholder.classList.add("hidden");
            cameraVideo.onloadedmetadata = () => {
              cameraVideo.play().catch(() => {});
              if (cameraCueLabel && cameraVideo.videoWidth > 0) {
                cameraCueLabel.textContent =
                  "Live " +
                  cameraVideo.videoWidth +
                  "x" +
                  cameraVideo.videoHeight +
                  " preview — check face framing";
              }
            };
            cameraVideo.play().catch(() => {});
          }
        }
        break;
      case "camera_frame":
        if (cameraFrameImg && event.data_url) {
          cameraFrameImg.src = String(event.data_url);
          cameraFrameImg.classList.remove("hidden");
          if (cameraVideo) cameraVideo.classList.add("hidden");
          if (cameraFeedPlaceholder) cameraFeedPlaceholder.classList.add("hidden");
        }
        break;
      case "camera_cue":
        if (cameraCueLabel && event.text) {
          cameraCueLabel.textContent = String(event.text);
        }
        break;
      case "browser_speak":
        browserMedia.speakText(event.text, event.speed);
        break;
      case "open_url":
        if (event.url && /^https?:\/\/\S+$/i.test(String(event.url))) {
          window.open(String(event.url), "_blank", "noopener,noreferrer");
        }
        break;
      case "stt_text": {
        const existing = chatInput.value.trim();
        const incoming = String(event.text || "").trim();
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
        if (event.model_label) modelPill.textContent = String(event.model_label).toUpperCase();
        if (cloudWarningPill && typeof event.cloud_active === "boolean") {
          cloudWarningPill.classList.toggle("hidden", !event.cloud_active);
        }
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
    browserMedia.primeSpeech();
    await ensurePythonWebConnected();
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
    browserMedia.primeSpeech();
    await api().toggle_microphone();
  });

  camBtn.addEventListener("click", async () => {
    await api().toggle_camera();
  });

  cameraOffBtn.addEventListener("click", async () => {
    await api().toggle_camera();
  });

  if (cameraPipOffBtn) {
    cameraPipOffBtn.addEventListener("click", async () => {
      await api().toggle_camera();
    });
  }

  if (cameraInspectBtn) {
    cameraInspectBtn.addEventListener("click", async () => {
      await api().analyze_camera_expression();
    });
  }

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
    await ensurePythonWebConnected();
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

  function updateProviderFieldsVisibility() {
    const mode = setProvider ? setProvider.value : "mock";
    if (cloudFieldsGroup) cloudFieldsGroup.classList.toggle("hidden", mode !== "cloud");
    if (ollamaFieldsGroup) ollamaFieldsGroup.classList.toggle("hidden", mode !== "ollama");
  }

  if (setProvider) {
    setProvider.addEventListener("change", updateProviderFieldsVisibility);
  }

  function populateSettingsForm(data) {
    setProvider.value = data.ai_provider || "mock";
    setOllamaModel.value = data.ollama_model || "";
    if (setCloudModel) setCloudModel.value = data.cloud_model || "nvidia/nemotron-3.5-lightning-30b-a3b";
    if (setCloudApiKey) setCloudApiKey.value = "";
    if (cloudKeyBadge) {
      cloudKeyBadge.classList.toggle("hidden", !Boolean(data.cloud_key_configured));
    }
    setAllowedFolders.value = (data.allowed_folders || []).join("\n");
    setAllowedApps.value = data.allowed_apps_text || "";
    setVoiceSpeed.value = String(data.voice_speed || 185);
    voiceSpeedValue.textContent = String(data.voice_speed || 185);
    setVoiceMuted.checked = Boolean(data.voice_muted);
    setSaveHistory.checked = Boolean(data.save_history_enabled);
    settingsStatus.textContent = "";
    updateProviderFieldsVisibility();
  }

  setVoiceSpeed.addEventListener("input", () => {
    voiceSpeedValue.textContent = setVoiceSpeed.value;
  });

  settingsBtn.addEventListener("click", async () => {
    await ensurePythonWebConnected();
    const data = await api().get_settings();
    if (data && data.ok === false) {
      appendMessage("Quadris", data.error || "Cannot open settings right now.", true);
      return;
    }
    populateSettingsForm(data || {});
    settingsModal.classList.remove("hidden");
  });

  function collectSettingsPayload() {
    const payload = {
      ai_provider: setProvider.value,
      ollama_model: setOllamaModel.value,
      cloud_model: setCloudModel
        ? setCloudModel.value.trim() || "nvidia/nemotron-3.5-lightning-30b-a3b"
        : "nvidia/nemotron-3.5-lightning-30b-a3b",
      allowed_folders: setAllowedFolders.value.split(/\r?\n/).map((s) => s.trim()).filter(Boolean),
      allowed_apps_text: setAllowedApps.value,
      voice_speed: Number(setVoiceSpeed.value),
      voice_muted: Boolean(setVoiceMuted.checked),
      save_history_enabled: Boolean(setSaveHistory.checked),
    };
    const pastedKey = setCloudApiKey ? setCloudApiKey.value.trim() : "";
    if (pastedKey) {
      payload.session_api_key = pastedKey;
    }
    return payload;
  }

  testConnBtn.addEventListener("click", async () => {
    await ensurePythonWebConnected();
    const res = await api().test_connection(collectSettingsPayload());
    settingsStatus.textContent = res.message || "";
    settingsStatus.style.color = res.ok ? "#6ee7b7" : "#fca5a5";
  });

  settingsForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    await ensurePythonWebConnected();
    const res = await api().save_settings_form(collectSettingsPayload());
    if (!res.ok) {
      settingsStatus.textContent = res.message || "Invalid settings.";
      settingsStatus.style.color = "#fca5a5";
      return;
    }
    if (setCloudApiKey) setCloudApiKey.value = "";
    settingsModal.classList.add("hidden");
  });

  settingsCloseBtn.addEventListener("click", () => settingsModal.classList.add("hidden"));
  settingsCancelBtn.addEventListener("click", () => settingsModal.classList.add("hidden"));

  let lastPingError = "";

  async function detectPythonWebBackend() {
    if (hasPyWebView()) return false;
    const candidates = [""];
    if (window.location && window.location.hostname && window.location.port !== "8091") {
      candidates.push(window.location.protocol + "//" + window.location.hostname + ":8091");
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
      ? "LINK: PYTHON CORE"
      : pythonWebBridge
        ? "LINK: PYTHON WEB"
        : "LINK: BROWSER PREVIEW";
    const initial = await api().get_initial_state();
    setAuthUnlocked(Boolean(initial.unlocked));
    if (initial.model_label) modelPill.textContent = String(initial.model_label).toUpperCase();
    if (cloudWarningPill) {
      cloudWarningPill.classList.toggle("hidden", !Boolean(initial.cloud_active));
    }
    if (typeof initial.save_history_enabled === "boolean") {
      saveHistoryToggle.checked = initial.save_history_enabled;
    }
    window.quadrisOnEvent({ type: "camera", active: Boolean(initial.camera_active) });
    renderActionLog(initial.action_log || []);
    setStatus(initial.status || "Ready");
  }

  async function ensurePythonWebConnected() {
    if (hasPyWebView() || pythonWebBridge) return true;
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
    if (!hasPyWebView() && !pythonWebBridge) {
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
