package com.quadris.app

import android.Manifest
import android.annotation.SuppressLint
import android.app.Activity
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import android.speech.tts.TextToSpeech
import android.webkit.JavascriptInterface
import android.webkit.PermissionRequest
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import org.json.JSONArray
import org.json.JSONObject
import java.util.Locale

class MainActivity : Activity() {

    private lateinit var webView: WebView
    private var pendingWebPermission: PermissionRequest? = null
    private var ttsEngine: TextToSpeech? = null
    @Volatile
    private var ttsReady: Boolean = false

    companion object {
        private const val LOCAL_ASSET_URL = "file:///android_asset/index.html"
        private const val AUDIO_REQ_CODE = 1001
        private const val NOTIF_REQ_CODE = 1002
        private const val ALL_PERMS_REQ_CODE = 1003
    }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        webView = WebView(this)
        setContentView(webView)

        val settings = webView.settings
        settings.javaScriptEnabled = true
        settings.domStorageEnabled = true
        settings.allowFileAccess = true
        settings.mediaPlaybackRequiresUserGesture = false
        settings.mixedContentMode = WebSettings.MIXED_CONTENT_COMPATIBILITY_MODE

        webView.addJavascriptInterface(QuadrisAndroidBridge(), "QuadrisAndroid")

        webView.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView?, request: WebResourceRequest?): Boolean {
                val uri = request?.url ?: return false
                val scheme = (uri.scheme ?: "").lowercase()
                if (scheme == "file") {
                    return false
                }
                val savedUrl = AndroidDeviceControl.getSavedServerUrl(this@MainActivity)
                val savedHost = if (savedUrl.isNotEmpty()) Uri.parse(savedUrl).host else null
                if ((scheme == "http" || scheme == "https") && savedHost != null && uri.host == savedHost) {
                    return false
                }
                return try {
                    startActivity(Intent(Intent.ACTION_VIEW, uri))
                    true
                } catch (_: Exception) {
                    false
                }
            }
        }

        webView.webChromeClient = object : WebChromeClient() {
            override fun onPermissionRequest(request: PermissionRequest?) {
                if (request == null) return
                val wantsAudio = request.resources.contains(PermissionRequest.RESOURCE_AUDIO_CAPTURE)
                if (!wantsAudio) {
                    request.deny()
                    return
                }
                if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) {
                    request.grant(arrayOf(PermissionRequest.RESOURCE_AUDIO_CAPTURE))
                } else {
                    pendingWebPermission = request
                    requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO), AUDIO_REQ_CODE)
                }
            }
        }

        val initialUrl = AndroidDeviceControl.getSavedServerUrl(this).ifEmpty { LOCAL_ASSET_URL }
        webView.loadUrl(initialUrl)

        ttsEngine = TextToSpeech(this) { status ->
            ttsReady = status == TextToSpeech.SUCCESS
        }
    }

    override fun onDestroy() {
        try {
            ttsEngine?.stop()
            ttsEngine?.shutdown()
        } catch (_: Exception) {
        }
        ttsEngine = null
        ttsReady = false
        super.onDestroy()
    }

    override fun onRequestPermissionsResult(
        requestCode: Int,
        permissions: Array<out String>,
        grantResults: IntArray
    ) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == AUDIO_REQ_CODE || requestCode == ALL_PERMS_REQ_CODE) {
            val req = pendingWebPermission
            pendingWebPermission = null
            if (req != null) {
                val audioGranted = checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED
                if (audioGranted) {
                    req.grant(arrayOf(PermissionRequest.RESOURCE_AUDIO_CAPTURE))
                } else {
                    req.deny()
                }
            }
        }
        if (this::webView.isInitialized && (requestCode == AUDIO_REQ_CODE || requestCode == NOTIF_REQ_CODE || requestCode == ALL_PERMS_REQ_CODE)) {
            runOnUiThread {
                webView.evaluateJavascript("if (window.quadrisRefreshPermissions) window.quadrisRefreshPermissions();", null)
            }
        }
    }

    override fun onResume() {
        super.onResume()
        QuadrisOverlayService.setAppInForeground(true)
        if (this::webView.isInitialized) {
            webView.evaluateJavascript(
                "if (window.quadrisRefreshPermissions) window.quadrisRefreshPermissions();" +
                    "if (window.quadrisSyncSharedBarChat) window.quadrisSyncSharedBarChat();",
                null
            )
        }
    }

    override fun onPause() {
        super.onPause()
        QuadrisOverlayService.setAppInForeground(false)
        if (AndroidDeviceControl.isDeviceUnlocked(this) &&
            Settings.canDrawOverlays(this) &&
            AndroidDeviceControl.isFloatingBarEnabled(this) &&
            !QuadrisOverlayService.isRunning
        ) {
            startOverlayServiceInternal()
        }
    }

    override fun onBackPressed() {
        if (this::webView.isInitialized && webView.canGoBack()) {
            webView.goBack()
        } else {
            super.onBackPressed()
        }
    }

    private fun startOverlayServiceInternal() {
        val intent = Intent(this, QuadrisOverlayService::class.java)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            startForegroundService(intent)
        } else {
            startService(intent)
        }
    }

    private fun buildAndroidPermissionsPayload(): JSONObject {
        val micGranted = checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED
        val notifGranted = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED
        } else {
            true
        }
        val overlayGranted = Settings.canDrawOverlays(this)
        val accessibilityGranted = QuadrisAccessibilityService.isReady()
        val allGranted = micGranted && notifGranted && overlayGranted && accessibilityGranted
        val mode = if (allGranted) "unlimited" else "limited"
        AndroidDeviceControl.setPermissionMode(this, mode)
        val accepted = AndroidDeviceControl.areAllPermissionsCompleted(this)
        val items = JSONArray()
            .put(
                JSONObject()
                    .put("key", "microphone")
                    .put("title", "Microphone & Voice")
                    .put("description", "One-time permission for mic input, wake word, and voice commands.")
                    .put("granted", micGranted)
            )
            .put(
                JSONObject()
                    .put("key", "notifications")
                    .put("title", "Notifications & Alerts")
                    .put("description", "One-time permission for background bar status and reminders.")
                    .put("granted", notifGranted)
            )
            .put(
                JSONObject()
                    .put("key", "overlay")
                    .put("title", "Display Over Other Apps")
                    .put("description", "One-time permission for the floating bottom command bar.")
                    .put("granted", overlayGranted)
            )
            .put(
                JSONObject()
                    .put("key", "screen_cursor")
                    .put("title", "See Screen, Screenshots & Cursor")
                    .put("description", "One-time Accessibility toggle so Quadris can see your screen, take non-password screenshots, and tap/type for you.")
                    .put("granted", accessibilityGranted)
            )
            .put(
                JSONObject()
                    .put("key", "apps")
                    .put("title", "Installed Apps Access")
                    .put("description", "Included with app installation so Quadris can open your apps.")
                    .put("granted", true)
            )
        return JSONObject()
            .put("ok", true)
            .put("platform", "android")
            .put("required", true)
            .put("accepted", accepted)
            .put("allGranted", allGranted)
            .put("mode", mode)
            .put("micGranted", micGranted)
            .put("notifGranted", notifGranted)
            .put("overlayGranted", overlayGranted)
            .put("accessibilityEnabled", accessibilityGranted)
            .put("items", items)
    }

    inner class QuadrisAndroidBridge {

        @JavascriptInterface
        fun getAllPermissionsStatus(): String {
            return buildAndroidPermissionsPayload().toString()
        }

        @JavascriptInterface
        fun requestAllRuntimePermissions(): String {
            val missing = ArrayList<String>()
            if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
                missing.add(Manifest.permission.RECORD_AUDIO)
            }
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU &&
                checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED
            ) {
                missing.add(Manifest.permission.POST_NOTIFICATIONS)
            }
            if (missing.isEmpty()) {
                return buildAndroidPermissionsPayload().toString()
            }
            runOnUiThread {
                requestPermissions(missing.toTypedArray(), ALL_PERMS_REQ_CODE)
            }
            return buildAndroidPermissionsPayload().put("requested", true).toString()
        }

        @JavascriptInterface
        fun completeAndroidPermissionsSetup(): String {
            return completeAndroidPermissionsSetupMode(false)
        }

        @JavascriptInterface
        fun completeAndroidPermissionsSetupLimited(): String {
            return completeAndroidPermissionsSetupMode(true)
        }

        private fun completeAndroidPermissionsSetupMode(allowLimited: Boolean): String {
            val status = buildAndroidPermissionsPayload()
            if (!allowLimited && !status.optBoolean("allGranted", false)) {
                return status
                    .put("ok", false)
                    .put("error", "Allow every permission above once, or continue in limited mode if this Android board blocks Accessibility.")
                    .toString()
            }
            AndroidDeviceControl.setAllPermissionsCompleted(this@MainActivity, true)
            if (Settings.canDrawOverlays(this@MainActivity)) {
                AndroidDeviceControl.setFloatingBarEnabled(this@MainActivity, true)
                if (AndroidDeviceControl.isDeviceUnlocked(this@MainActivity)) {
                    startOverlayServiceInternal()
                    QuadrisOverlayService.setAppInForeground(true)
                }
            }
            return buildAndroidPermissionsPayload()
                .put("accepted", true)
                .put("limitedMode", !status.optBoolean("allGranted", false))
                .toString()
        }

        @JavascriptInterface
        fun scanInstalledApps(): String {
            return try {
                val apps = AndroidDeviceControl.queryLauncherApps(this@MainActivity)
                val arr = JSONArray()
                for ((name, pkg) in apps) {
                    val obj = JSONObject()
                    obj.put("name", name)
                    obj.put("packageName", pkg)
                    arr.put(obj)
                }
                JSONObject()
                    .put("ok", true)
                    .put("count", apps.size)
                    .put("apps", arr)
                    .toString()
            } catch (exc: Exception) {
                JSONObject()
                    .put("ok", false)
                    .put("error", exc.message ?: "Failed to scan apps.")
                    .toString()
            }
        }

        @JavascriptInterface
        fun openInstalledApp(appQuery: String): String {
            return AndroidDeviceControl.openInstalledApp(this@MainActivity, appQuery).toString()
        }

        @JavascriptInterface
        fun draftEmailIntent(to: String, subject: String, body: String): String {
            return AndroidDeviceControl.draftEmailIntent(this@MainActivity, to, subject, body).toString()
        }

        @JavascriptInterface
        fun createNoteIntent(title: String, content: String): String {
            return AndroidDeviceControl.createNoteIntent(this@MainActivity, title, content).toString()
        }

        @JavascriptInterface
        fun getServerUrl(): String {
            return AndroidDeviceControl.getSavedServerUrl(this@MainActivity)
        }

        @JavascriptInterface
        fun setServerUrl(rawUrl: String): String {
            val cleaned = rawUrl.trim().trimEnd('/')
            if (cleaned.isNotEmpty() && !cleaned.startsWith("https://") && !cleaned.startsWith("http://")) {
                return JSONObject()
                    .put("ok", false)
                    .put("error", "Server URL must start with https:// or http:// (or leave blank for built-in offline UI).")
                    .toString()
            }
            AndroidDeviceControl.setSavedServerUrl(this@MainActivity, cleaned)
            val target = cleaned.ifEmpty { LOCAL_ASSET_URL }
            runOnUiThread {
                webView.loadUrl(target)
            }
            return JSONObject().put("ok", true).put("url", target).toString()
        }

        @JavascriptInterface
        fun setUnlockState(unlocked: Boolean): String {
            AndroidDeviceControl.setDeviceUnlocked(this@MainActivity, unlocked)
            if (!unlocked) {
                stopService(Intent(this@MainActivity, QuadrisOverlayService::class.java))
            }
            return JSONObject().put("ok", true).put("unlocked", unlocked).toString()
        }

        @JavascriptInterface
        fun getDeviceControlStatus(): String {
            return JSONObject()
                .put("ok", true)
                .put("overlayGranted", Settings.canDrawOverlays(this@MainActivity))
                .put("accessibilityEnabled", QuadrisAccessibilityService.isReady())
                .put("overlayRunning", QuadrisOverlayService.isRunning)
                .put("wakeEnabled", AndroidDeviceControl.isWakeWordEnabled(this@MainActivity))
                .put("voiceReplyEnabled", AndroidDeviceControl.isVoiceReplyEnabled(this@MainActivity))
                .put("unlocked", AndroidDeviceControl.isDeviceUnlocked(this@MainActivity))
                .put("androidApi", Build.VERSION.SDK_INT)
                .toString()
        }

        @JavascriptInterface
        fun setWakeWordEnabled(enabled: Boolean): String {
            if (enabled && checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
                requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO), AUDIO_REQ_CODE)
                return JSONObject()
                    .put("ok", false)
                    .put("error", "Allow Microphone permission first, then enable Wake word.")
                    .toString()
            }
            AndroidDeviceControl.setWakeWordEnabled(this@MainActivity, enabled)
            QuadrisOverlayService.instance?.syncWakeFromPrefs()
            return JSONObject()
                .put("ok", true)
                .put("wakeEnabled", enabled)
                .put("message", if (enabled) "Wake word 'Quadris' enabled." else "Wake word disabled.")
                .toString()
        }

        @JavascriptInterface
        fun requestOverlayPermission(): String {
            if (Settings.canDrawOverlays(this@MainActivity)) {
                return JSONObject().put("ok", true).put("message", "Display over other apps is already enabled.").toString()
            }
            val intent = Intent(
                Settings.ACTION_MANAGE_OVERLAY_PERMISSION,
                Uri.parse("package:$packageName")
            ).apply {
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            }
            return try {
                startActivity(intent)
                JSONObject().put("ok", true).put("message", "Opened Display Over Other Apps permission screen.").toString()
            } catch (exc: Exception) {
                JSONObject().put("ok", false).put("error", exc.message ?: "Could not open overlay settings.").toString()
            }
        }

        @JavascriptInterface
        fun openAccessibilitySettings(): String {
            val intent = Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS).apply {
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            }
            return try {
                startActivity(intent)
                JSONObject().put("ok", true).put("message", "Opened Android Accessibility Settings.").toString()
            } catch (exc: Exception) {
                JSONObject().put("ok", false).put("error", exc.message ?: "Could not open accessibility settings.").toString()
            }
        }

        @JavascriptInterface
        fun startFloatingBar(): String {
            if (!AndroidDeviceControl.isDeviceUnlocked(this@MainActivity)) {
                return JSONObject().put("ok", false).put("error", "Unlock Quadris first.").toString()
            }
            if (!Settings.canDrawOverlays(this@MainActivity)) {
                requestOverlayPermission()
                return JSONObject()
                    .put("ok", false)
                    .put("error", "Enable 'Display over other apps' first, then tap Start Floating Bar again.")
                    .toString()
            }
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU &&
                checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED
            ) {
                requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), NOTIF_REQ_CODE)
            }
            if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
                requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO), AUDIO_REQ_CODE)
            }
            AndroidDeviceControl.setFloatingBarEnabled(this@MainActivity, true)
            startOverlayServiceInternal()
            QuadrisOverlayService.setAppInForeground(true)
            return JSONObject().put("ok", true).put("message", "Outside bar ready. Leave Quadris app to see it.").toString()
        }

        @JavascriptInterface
        fun stopFloatingBar(): String {
            AndroidDeviceControl.setFloatingBarEnabled(this@MainActivity, false)
            stopService(Intent(this@MainActivity, QuadrisOverlayService::class.java))
            return JSONObject().put("ok", true).put("message", "Floating bottom bar stopped.").toString()
        }

        @JavascriptInterface
        fun getSpeechLanguage(): String {
            return AndroidDeviceControl.getSpeechLanguage(this@MainActivity)
        }

        @JavascriptInterface
        fun setSpeechLanguage(mode: String): String {
            val clean = mode.trim().ifEmpty { "auto" }
            AndroidDeviceControl.setSpeechLanguage(this@MainActivity, clean)
            return JSONObject().put("ok", true).put("speechLanguage", clean).toString()
        }

        @JavascriptInterface
        fun isVoiceReplyEnabled(): Boolean {
            return AndroidDeviceControl.isVoiceReplyEnabled(this@MainActivity)
        }

        @JavascriptInterface
        fun setVoiceReplyEnabled(enabled: Boolean): String {
            AndroidDeviceControl.setVoiceReplyEnabled(this@MainActivity, enabled)
            if (!enabled) {
                try {
                    ttsEngine?.stop()
                } catch (_: Exception) {
                }
            }
            return JSONObject().put("ok", true).put("voiceReplyEnabled", enabled).toString()
        }

        @JavascriptInterface
        fun speakText(rawText: String, mode: String): String {
            val clean = AndroidDeviceControl.cleanTextForSpeech(rawText)
            if (clean.isEmpty()) {
                return JSONObject().put("ok", false).put("error", "Nothing to speak.").toString()
            }
            val engine = ttsEngine
            if (engine == null || !ttsReady) {
                return JSONObject().put("ok", false).put("error", "Voice engine is initializing.").toString()
            }
            val langTag = AndroidDeviceControl.resolveTtsLocaleTag(
                clean,
                mode.ifBlank { AndroidDeviceControl.getSpeechLanguage(this@MainActivity) }
            )
            return try {
                engine.language = Locale.forLanguageTag(langTag)
                engine.speak(clean, TextToSpeech.QUEUE_FLUSH, null, "quadris_main_${System.currentTimeMillis()}")
                JSONObject().put("ok", true).put("locale", langTag).toString()
            } catch (exc: Exception) {
                JSONObject().put("ok", false).put("error", exc.message ?: "Speech output failed.").toString()
            }
        }

        @JavascriptInterface
        fun stopSpeaking(): String {
            return try {
                ttsEngine?.stop()
                JSONObject().put("ok", true).toString()
            } catch (exc: Exception) {
                JSONObject().put("ok", false).put("error", exc.message ?: "Could not stop speech.").toString()
            }
        }

        @JavascriptInterface
        fun showNotification(title: String, body: String): String {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU &&
                checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED
            ) {
                requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), NOTIF_REQ_CODE)
            }
            return AndroidDeviceControl.showLocalNotification(this@MainActivity, title, body).toString()
        }

        @JavascriptInterface
        fun syncMemoryFacts(rawJson: String): String {
            return try {
                val arr = JSONArray(rawJson)
                AndroidDeviceControl.saveMemoryFactsJson(this@MainActivity, arr)
                JSONObject().put("ok", true).put("count", arr.length()).toString()
            } catch (e: Exception) {
                JSONObject().put("ok", false).put("error", e.message ?: "Invalid memory JSON.").toString()
            }
        }

        @JavascriptInterface
        fun getMemoryFacts(): String {
            return AndroidDeviceControl.getMemoryFactsJson(this@MainActivity).toString()
        }

        @JavascriptInterface
        fun getSharedChatHistory(): String {
            return AndroidDeviceControl.getSharedChatHistoryJson(this@MainActivity).toString()
        }

        @JavascriptInterface
        fun clearSharedChatHistory(): String {
            AndroidDeviceControl.clearSharedChatHistory(this@MainActivity)
            return JSONObject().put("ok", true).toString()
        }

        @JavascriptInterface
        fun captureScreenContext(): String {
            val acc = QuadrisAccessibilityService.instance
                ?: return JSONObject()
                    .put("ok", false)
                    .put("error", "Enable Quadris Cursor Accessibility in Settings so I can see your screen.")
                    .toString()
            return try {
                val screen = acc.captureScreenContextJson()
                if (!screen.optBoolean("hasPassword", false)) {
                    val snapB64 = acc.takeScreenshotBase64()
                    if (!snapB64.isNullOrEmpty()) {
                        screen.put("screenshot_base64", snapB64)
                        screen.put("screenshot_mime", "image/jpeg")
                    }
                }
                screen.put("ok", true).toString()
            } catch (e: Exception) {
                JSONObject()
                    .put("ok", false)
                    .put("error", e.message ?: "Could not capture screen context.")
                    .toString()
            }
        }

        @JavascriptInterface
        fun readClipboardText(): String {
            return try {
                val cm = getSystemService(Context.CLIPBOARD_SERVICE) as? ClipboardManager
                    ?: return JSONObject().put("ok", false).put("text", "").put("message", "Clipboard unavailable.").toString()
                val clip = cm.primaryClip
                val raw = if (clip != null && clip.itemCount > 0) {
                    clip.getItemAt(0).coerceToText(this@MainActivity)?.toString() ?: ""
                } else {
                    ""
                }
                val clean = raw.take(4000)
                JSONObject()
                    .put("ok", clean.isNotBlank())
                    .put("text", clean)
                    .put("message", if (clean.isNotBlank()) "Read clipboard text." else "Clipboard has no text copied.")
                    .toString()
            } catch (e: Exception) {
                JSONObject()
                    .put("ok", false)
                    .put("text", "")
                    .put("message", e.message ?: "Clipboard read blocked by Android.")
                    .toString()
            }
        }

        @JavascriptInterface
        fun runMobileTask(rawGoal: String): String {
            val goal = rawGoal.trim()
            if (goal.isEmpty()) {
                return JSONObject().put("ok", false).put("error", "Command is empty.").toString()
            }
            if (!AndroidDeviceControl.isDeviceUnlocked(this@MainActivity)) {
                return JSONObject().put("ok", false).put("error", "Unlock Quadris first.").toString()
            }
            if (!QuadrisAccessibilityService.isReady()) {
                return JSONObject()
                    .put("ok", false)
                    .put("error", "Enable Quadris Cursor Accessibility in Settings -> Mobile Apps & Detected Devices first.")
                    .toString()
            }
            if (!Settings.canDrawOverlays(this@MainActivity)) {
                requestOverlayPermission()
                return JSONObject()
                    .put("ok", false)
                    .put("error", "Enable 'Display over other apps' first so Quadris can run app tasks across screens.")
                    .toString()
            }
            AndroidDeviceControl.setFloatingBarEnabled(this@MainActivity, true)
            val intent = Intent(this@MainActivity, QuadrisOverlayService::class.java).apply {
                action = QuadrisOverlayService.ACTION_RUN_TASK
                putExtra(QuadrisOverlayService.EXTRA_TASK_GOAL, goal)
            }
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                startForegroundService(intent)
            } else {
                startService(intent)
            }
            return JSONObject()
                .put("ok", true)
                .put("message", "Running on Android: $goal")
                .toString()
        }
    }
}
