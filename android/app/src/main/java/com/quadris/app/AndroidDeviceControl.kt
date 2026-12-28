package com.quadris.app

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import org.json.JSONArray
import org.json.JSONObject
import java.io.BufferedReader
import java.io.InputStreamReader
import java.io.OutputStreamWriter
import java.net.HttpURLConnection
import java.net.SocketTimeoutException
import java.net.URL
import java.net.URLEncoder

object AndroidDeviceControl {

    const val PREFS_NAME = "quadris_android_prefs"
    const val KEY_SERVER_URL = "server_url"
    const val KEY_UNLOCKED = "app_unlocked"
    const val KEY_WAKE_WORD = "wake_word_enabled"
    const val KEY_BAR_X = "overlay_bar_x"
    const val KEY_BAR_Y = "overlay_bar_y"
    const val KEY_BAR_SCALE = "overlay_bar_scale_idx"
    const val KEY_FLOATING_BAR_ENABLED = "floating_bar_enabled"
    const val KEY_SPEECH_LANGUAGE = "speech_language"
    const val KEY_VOICE_REPLY_ENABLED = "voice_reply_enabled"
    const val KEY_MEMORY_FACTS = "memory_facts_json"
    const val KEY_ALL_PERMS_COMPLETED = "all_permissions_completed"
    const val KEY_SHARED_CHAT_HISTORY = "shared_chat_history_json"
    const val KEY_PERMISSION_MODE = "device_permission_mode"

    private val SENSITIVE_ACTION_WORDS = listOf(
        "pay",
        "send",
        "transfer",
        "delete",
        "remove",
        "uninstall",
        "buy",
        "checkout",
        "confirm payment",
        "erase",
        "reset"
    )

    fun getSavedServerUrl(context: Context): String {
        val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        return (prefs.getString(KEY_SERVER_URL, "") ?: "").trim().trimEnd('/')
    }

    fun setSavedServerUrl(context: Context, url: String) {
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .edit()
            .putString(KEY_SERVER_URL, url.trim().trimEnd('/'))
            .apply()
    }

    fun isDeviceUnlocked(context: Context): Boolean {
        return context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .getBoolean(KEY_UNLOCKED, false)
    }

    fun setDeviceUnlocked(context: Context, unlocked: Boolean) {
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .edit()
            .putBoolean(KEY_UNLOCKED, unlocked)
            .apply()
    }

    fun areAllPermissionsCompleted(context: Context): Boolean {
        return context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .getBoolean(KEY_ALL_PERMS_COMPLETED, false)
    }

    fun setAllPermissionsCompleted(context: Context, completed: Boolean) {
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .edit()
            .putBoolean(KEY_ALL_PERMS_COMPLETED, completed)
            .apply()
    }

    fun getPermissionMode(context: Context): String {
        return context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .getString(KEY_PERMISSION_MODE, "limited") ?: "limited"
    }

    fun setPermissionMode(context: Context, mode: String) {
        val clean = if (mode.trim().lowercase() == "unlimited") "unlimited" else "limited"
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .edit()
            .putString(KEY_PERMISSION_MODE, clean)
            .apply()
    }

    fun getSharedChatHistoryJson(context: Context): JSONArray {
        val raw = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .getString(KEY_SHARED_CHAT_HISTORY, "[]") ?: "[]"
        return try {
            JSONArray(raw)
        } catch (_: Exception) {
            JSONArray()
        }
    }

    fun appendSharedChatTurn(context: Context, userMsg: String, assistantMsg: String) {
        val uClean = userMsg.trim()
        val aClean = assistantMsg.trim()
        if (uClean.isEmpty() && aClean.isEmpty()) return
        val existing = getSharedChatHistoryJson(context)
        val nowIso = java.text.SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss.SSS'Z'", java.util.Locale.US).apply {
            timeZone = java.util.TimeZone.getTimeZone("UTC")
        }.format(java.util.Date())
        if (uClean.isNotEmpty()) {
            existing.put(
                JSONObject()
                    .put("role", "user")
                    .put("content", uClean)
                    .put("timestamp", nowIso)
            )
        }
        if (aClean.isNotEmpty()) {
            existing.put(
                JSONObject()
                    .put("role", "assistant")
                    .put("content", aClean)
                    .put("timestamp", nowIso)
            )
        }
        while (existing.length() > 160) {
            existing.remove(0)
        }
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .edit()
            .putString(KEY_SHARED_CHAT_HISTORY, existing.toString())
            .apply()
    }

    fun clearSharedChatHistory(context: Context) {
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .edit()
            .remove(KEY_SHARED_CHAT_HISTORY)
            .apply()
    }

    fun isWakeWordEnabled(context: Context): Boolean {
        return context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .getBoolean(KEY_WAKE_WORD, false)
    }

    fun setWakeWordEnabled(context: Context, enabled: Boolean) {
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .edit()
            .putBoolean(KEY_WAKE_WORD, enabled)
            .apply()
    }

    fun getBarPositionX(context: Context): Int {
        return context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .getInt(KEY_BAR_X, 0)
    }

    fun getBarPositionY(context: Context, defaultY: Int): Int {
        return context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .getInt(KEY_BAR_Y, defaultY)
    }

    fun setBarPosition(context: Context, x: Int, y: Int) {
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .edit()
            .putInt(KEY_BAR_X, x)
            .putInt(KEY_BAR_Y, y)
            .apply()
    }

    fun getBarScaleIndex(context: Context): Int {
        return context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .getInt(KEY_BAR_SCALE, 1)
            .coerceIn(0, 2)
    }

    fun setBarScaleIndex(context: Context, scaleIdx: Int) {
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .edit()
            .putInt(KEY_BAR_SCALE, scaleIdx.coerceIn(0, 2))
            .apply()
    }

    fun isFloatingBarEnabled(context: Context): Boolean {
        return context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .getBoolean(KEY_FLOATING_BAR_ENABLED, true)
    }

    fun setFloatingBarEnabled(context: Context, enabled: Boolean) {
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .edit()
            .putBoolean(KEY_FLOATING_BAR_ENABLED, enabled)
            .apply()
    }

    fun getSpeechLanguage(context: Context): String {
        val raw = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .getString(KEY_SPEECH_LANGUAGE, "auto") ?: "auto"
        return raw.trim().ifEmpty { "auto" }
    }

    fun setSpeechLanguage(context: Context, mode: String) {
        val clean = mode.trim().ifEmpty { "auto" }
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .edit()
            .putString(KEY_SPEECH_LANGUAGE, clean)
            .apply()
    }

    fun isVoiceReplyEnabled(context: Context): Boolean {
        return context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .getBoolean(KEY_VOICE_REPLY_ENABLED, false)
    }

    fun setVoiceReplyEnabled(context: Context, enabled: Boolean) {
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .edit()
            .putBoolean(KEY_VOICE_REPLY_ENABLED, enabled)
            .apply()
    }

    fun cleanTextForSpeech(rawText: String): String {
        val stripped = rawText
            .replace(Regex("https?://\\S+"), "link")
            .replace(Regex("[*_`#]+"), " ")
            .replace(Regex("\\s+"), " ")
            .trim()
        return stripped.take(450)
    }

    fun resolveTtsLocaleTag(text: String, speechMode: String): String {
        if (Regex("[\\u0C00-\\u0C7F]").containsMatchIn(text)) return "te-IN"
        if (Regex("[\\u0900-\\u097F]").containsMatchIn(text)) return "hi-IN"
        return when (speechMode.trim().lowercase()) {
            "te-in", "te" -> "te-IN"
            "hi-in", "hi" -> "hi-IN"
            else -> "en-IN"
        }
    }

    fun showLocalNotification(context: Context, title: String, body: String): JSONObject {
        val cleanTitle = title.trim().ifEmpty { "Quadris Reminder" }
        val cleanBody = body.trim().ifEmpty { cleanTitle }
        return try {
            val nm = context.getSystemService(Context.NOTIFICATION_SERVICE) as? NotificationManager
                ?: return JSONObject().put("ok", false).put("error", "Notification service unavailable.")
            val channelId = "quadris_reminders_channel"
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                val ch = NotificationChannel(channelId, "Quadris Reminders", NotificationManager.IMPORTANCE_HIGH)
                nm.createNotificationChannel(ch)
            }
            @Suppress("DEPRECATION")
            val builder = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                Notification.Builder(context, channelId)
            } else {
                Notification.Builder(context)
            }
            val notif = builder
                .setContentTitle(cleanTitle)
                .setContentText(cleanBody)
                .setSmallIcon(android.R.drawable.ic_popup_reminder)
                .setAutoCancel(true)
                .build()
            nm.notify((System.currentTimeMillis() and 0x7FFFFFFF).toInt(), notif)
            JSONObject().put("ok", true).put("message", "Shown reminder notification.")
        } catch (exc: Exception) {
            JSONObject().put("ok", false).put("error", exc.message ?: "Could not show notification.")
        }
    }

    fun queryLauncherApps(context: Context): List<Pair<String, String>> {
        val pm = context.packageManager
        val intent = Intent(Intent.ACTION_MAIN, null).apply {
            addCategory(Intent.CATEGORY_LAUNCHER)
        }
        val entries = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            pm.queryIntentActivities(intent, PackageManager.ResolveInfoFlags.of(0L))
        } else {
            @Suppress("DEPRECATION")
            pm.queryIntentActivities(intent, 0)
        }
        val seenPackages = HashSet<String>()
        val apps = ArrayList<Pair<String, String>>()
        for (info in entries) {
            val pkg = info.activityInfo?.packageName ?: continue
            if (!seenPackages.add(pkg)) continue
            val label = info.loadLabel(pm)?.toString()?.trim() ?: pkg
            if (label.isNotEmpty()) {
                apps.add(Pair(label, pkg))
            }
        }
        apps.sortBy { it.first.lowercase() }
        return apps
    }

    fun openInstalledApp(context: Context, appQuery: String): JSONObject {
        val cleaned = appQuery.trim().removeSuffix(" app").removeSuffix(" App").trim()
        if (cleaned.isEmpty()) {
            return JSONObject().put("ok", false).put("error", "App name is empty.")
        }
        val apps = queryLauncherApps(context)
        val aliasMap = mapOf(
            "docs" to listOf("docs", "google docs", "wps office", "word"),
            "google docs" to listOf("docs", "google docs"),
            "mail" to listOf("gmail", "email", "mail"),
            "notes" to listOf("keep notes", "notes", "samsung notes", "colornote", "notepad"),
            "notepad" to listOf("keep notes", "notes", "notepad"),
            "browser" to listOf("chrome", "browser")
        )
        val targetLower = cleaned.lowercase()
        val exact = apps.firstOrNull {
            it.second.equals(cleaned, ignoreCase = true) || it.first.equals(cleaned, ignoreCase = true)
        }
        val candidates = listOf(targetLower) + (aliasMap[targetLower] ?: emptyList())
        val partial = exact ?: candidates.firstNotNullOfOrNull { cand ->
            apps.firstOrNull { it.first.equals(cand, ignoreCase = true) }
                ?: apps.firstOrNull { it.first.lowercase().contains(cand) }
        }
        if (partial == null) {
            return JSONObject()
                .put("ok", false)
                .put("error", "No installed app matched '$cleaned'.")
        }
        val acc = QuadrisAccessibilityService.instance
        if (acc != null) {
            return acc.openAppViaCursor(partial.first, partial.second)
        }
        val launchIntent = context.packageManager.getLaunchIntentForPackage(partial.second)
            ?: return JSONObject()
                .put("ok", false)
                .put("error", "App '${partial.first}' cannot be launched on this device.")
        launchIntent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        return try {
            context.startActivity(launchIntent)
            JSONObject()
                .put("ok", true)
                .put("app", partial.first)
                .put("packageName", partial.second)
                .put("message", "Opened ${partial.first} directly (Accessibility cursor unavailable on this device).")
        } catch (exc: Exception) {
            JSONObject()
                .put("ok", false)
                .put("error", exc.message ?: "Could not open ${partial.first}.")
        }
    }

    fun openExternalUrl(context: Context, rawUrl: String): JSONObject {
        val cleaned = rawUrl.trim()
        if (cleaned.isEmpty()) {
            return JSONObject().put("ok", false).put("error", "URL is empty.")
        }
        val lower = cleaned.lowercase()
        if (!lower.startsWith("https://") && !lower.startsWith("http://") && !lower.startsWith("tel:") && !lower.startsWith("sms:") && !lower.startsWith("mailto:")) {
            return JSONObject().put("ok", false).put("error", "Unsupported URL scheme.")
        }
        return try {
            val intent = Intent(Intent.ACTION_VIEW, Uri.parse(cleaned)).apply {
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            }
            context.startActivity(intent)
            JSONObject().put("ok", true).put("message", "Opened $cleaned.")
        } catch (exc: Exception) {
            JSONObject().put("ok", false).put("error", exc.message ?: "Could not open link.")
        }
    }

    fun buildSpotifySearchUrl(query: String): String {
        val encoded = URLEncoder.encode(query.trim(), "UTF-8").replace("+", "%20")
        return "https://open.spotify.com/search/$encoded"
    }

    fun buildYouTubeSearchUrl(query: String): String {
        val encoded = URLEncoder.encode(query.trim(), "UTF-8")
        return "https://www.youtube.com/results?search_query=$encoded"
    }

    fun draftEmailIntent(context: Context, to: String, subject: String, body: String): JSONObject {
        val intent = Intent(Intent.ACTION_SENDTO).apply {
            data = Uri.parse("mailto:")
            if (to.trim().isNotEmpty()) {
                putExtra(Intent.EXTRA_EMAIL, arrayOf(to.trim()))
            }
            if (subject.trim().isNotEmpty()) {
                putExtra(Intent.EXTRA_SUBJECT, subject.trim())
            }
            if (body.trim().isNotEmpty()) {
                putExtra(Intent.EXTRA_TEXT, body.trim())
            }
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        }
        return try {
            context.startActivity(intent)
            JSONObject()
                .put("ok", true)
                .put("message", "Opened email draft in your Android mail app.")
        } catch (exc: Exception) {
            JSONObject()
                .put("ok", false)
                .put("error", exc.message ?: "No email app found.")
        }
    }

    fun createNoteIntent(context: Context, title: String, content: String): JSONObject {
        val cleanTitle = title.trim().ifEmpty { "Quadris Note" }
        val cleanContent = content.trim()
        if (cleanContent.isEmpty()) {
            return JSONObject().put("ok", false).put("error", "Note content is empty.")
        }
        val sendIntent = Intent(Intent.ACTION_SEND).apply {
            type = "text/plain"
            putExtra(Intent.EXTRA_SUBJECT, cleanTitle)
            putExtra(Intent.EXTRA_TEXT, "$cleanTitle\n\n$cleanContent")
        }
        val chooser = Intent.createChooser(sendIntent, cleanTitle).apply {
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        }
        return try {
            context.startActivity(chooser)
            JSONObject()
                .put("ok", true)
                .put("message", "Opened Android share sheet to save '$cleanTitle' in your Notes app.")
        } catch (exc: Exception) {
            JSONObject()
                .put("ok", false)
                .put("error", exc.message ?: "Could not open share sheet.")
        }
    }

    fun isSensitiveTextAction(text: String): Boolean {
        val lower = text.trim().lowercase()
        if (lower.isEmpty()) return false
        return SENSITIVE_ACTION_WORDS.any { word ->
            Regex("\\b" + Regex.escape(word) + "\\b").containsMatchIn(lower)
        }
    }

    fun getMemoryFactsJson(context: Context): JSONArray {
        val raw = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .getString(KEY_MEMORY_FACTS, "[]") ?: "[]"
        return try {
            JSONArray(raw)
        } catch (_: Exception) {
            JSONArray()
        }
    }

    fun saveMemoryFactsJson(context: Context, facts: JSONArray) {
        val capped = JSONArray()
        val start = maxOf(0, facts.length() - 60)
        for (i in start until facts.length()) {
            val obj = facts.optJSONObject(i) ?: continue
            val k = obj.optString("key", "").trim()
            val v = obj.optString("value", "").trim()
            if (k.isNotEmpty() && v.isNotEmpty()) {
                capped.put(
                    JSONObject()
                        .put("key", k)
                        .put("label", obj.optString("label", k))
                        .put("value", v.take(240))
                )
            }
        }
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .edit()
            .putString(KEY_MEMORY_FACTS, capped.toString())
            .apply()
    }

    fun mergeMemoryFacts(context: Context, incoming: JSONArray?) {
        if (incoming == null || incoming.length() == 0) return
        val existing = getMemoryFactsJson(context)
        val merged = LinkedHashMap<String, JSONObject>()
        for (i in 0 until existing.length()) {
            val item = existing.optJSONObject(i) ?: continue
            val key = item.optString("key", "").trim()
            if (key.isNotEmpty()) merged[key] = item
        }
        for (i in 0 until incoming.length()) {
            val item = incoming.optJSONObject(i) ?: continue
            val key = item.optString("key", "").trim()
            val value = item.optString("value", "").trim()
            if (key.isNotEmpty() && value.isNotEmpty()) {
                merged[key] = JSONObject()
                    .put("key", key)
                    .put("label", item.optString("label", key))
                    .put("value", value.take(240))
            }
        }
        val out = JSONArray()
        for (obj in merged.values) out.put(obj)
        saveMemoryFactsJson(context, out)
    }

    fun callVercelMobileStep(
        serverUrl: String,
        goal: String,
        screenState: JSONObject,
        appNames: List<String>,
        stepHistory: JSONArray,
        memoryFacts: JSONArray = JSONArray()
    ): JSONObject {
        val base = serverUrl.trim().trimEnd('/')
        if (base.isEmpty()) {
            return JSONObject().put("ok", false).put("error", "Server URL is not set.")
        }
        val appsJson = JSONArray()
        for (name in appNames.take(120)) {
            appsJson.put(name)
        }
        val args = JSONArray()
            .put(goal)
            .put(screenState)
            .put(appsJson)
            .put(stepHistory)
            .put(memoryFacts)
        val body = JSONObject()
            .put("method", "mobile_control_step")
            .put("args", args)
            .toString()

        var lastError = ""
        for (attempt in 1..2) {
            var conn: HttpURLConnection? = null
            try {
                val url = URL("$base/api/call")
                conn = (url.openConnection() as HttpURLConnection).apply {
                    requestMethod = "POST"
                    connectTimeout = 20000
                    readTimeout = 90000
                    doOutput = true
                    setRequestProperty("Content-Type", "application/json; charset=utf-8")
                }
                OutputStreamWriter(conn.outputStream, Charsets.UTF_8).use { writer ->
                    writer.write(body)
                    writer.flush()
                }
                val code = conn.responseCode
                val stream = if (code in 200..299) conn.inputStream else (conn.errorStream ?: conn.inputStream)
                val rawResponse = BufferedReader(InputStreamReader(stream, Charsets.UTF_8)).use { it.readText() }
                val parsed = JSONObject(rawResponse)
                if (!parsed.optBoolean("ok", false)) {
                    return JSONObject().put("ok", false).put("error", parsed.optString("error", "Server error (HTTP $code)."))
                }
                return parsed.optJSONObject("result")
                    ?: JSONObject().put("ok", false).put("error", "Malformed server result.")
            } catch (exc: SocketTimeoutException) {
                lastError = exc.message ?: "Request took too long."
                if (attempt == 1) {
                    try {
                        Thread.sleep(500L)
                    } catch (_: InterruptedException) {
                        break
                    }
                    continue
                }
            } catch (exc: Exception) {
                lastError = exc.message ?: "Network error contacting Quadris Cloud."
                break
            } finally {
                conn?.disconnect()
            }
        }
        return JSONObject()
            .put("ok", false)
            .put("error", if (lastError.contains("timed out", true) || lastError.contains("took too long", true)) "Still working on this complex step—please try again in a moment." else lastError)
    }

    fun offlineChatReply(cleaned: String): String? {
        val lower = cleaned.trim().lowercase().trimEnd('.', '!', '?')
        if (Regex("\\b(?:what\\s+is\\s+quadris|who\\s+is\\s+quadris|purpose\\s+of\\s+quadris|quadris\\s+purpose|explain\\s+quadris|script\\s+of\\s+quadris|quadris\\s+script|your\\s+purpose|about\\s+quadris)\\b").containsMatchIn(lower)) {
            return "Quadris is a personal cross-platform AI assistant (Android APK, Vercel Web, and Python Desktop) with replaceable AI connectors (Mock, Ollama, NVIDIA NIM Cloud), strict no-terminal safety policies, cross-chat memory, multilingual English/Telugu/Hindi speech, and Android Accessibility cursor automation."
        }
        return when {
            lower in setOf("hello", "helo", "hlo") -> "Hello!"
            lower in setOf("hi", "hii", "hey") -> "Hello! How can I help you?"
            lower in setOf("good morning", "good afternoon", "good evening") -> "Hello! How can I help you?"
            lower.startsWith("how are you") -> "I'm doing great and ready to help."
            lower in setOf("who are you", "what is your name") -> "I am Quadris, your personal AI assistant."
            lower in setOf("thanks", "thank you", "thx") -> "You're welcome!"
            else -> null
        }
    }

    fun callVercelChat(
        serverUrl: String,
        messageText: String,
        history: JSONArray,
        memoryFacts: JSONArray = JSONArray(),
        screenContext: JSONObject? = null
    ): JSONObject {
        val base = serverUrl.trim().trimEnd('/')
        if (base.isEmpty()) {
            return JSONObject().put("ok", false).put("error", "Server URL is not set.")
        }
        val settingsPayload = JSONObject()
        if (screenContext != null) {
            settingsPayload.put("screen_context", screenContext)
        }
        val args = JSONArray()
            .put(messageText)
            .put(history)
            .put(settingsPayload)
            .put(memoryFacts)
        val body = JSONObject()
            .put("method", "send_message")
            .put("args", args)
            .toString()

        var lastError = ""
        for (attempt in 1..2) {
            var conn: HttpURLConnection? = null
            try {
                val url = URL("$base/api/call")
                conn = (url.openConnection() as HttpURLConnection).apply {
                    requestMethod = "POST"
                    connectTimeout = 20000
                    readTimeout = 90000
                    doOutput = true
                    setRequestProperty("Content-Type", "application/json; charset=utf-8")
                }
                OutputStreamWriter(conn.outputStream, Charsets.UTF_8).use { writer ->
                    writer.write(body)
                    writer.flush()
                }
                val code = conn.responseCode
                val stream = if (code in 200..299) conn.inputStream else (conn.errorStream ?: conn.inputStream)
                val rawResponse = BufferedReader(InputStreamReader(stream, Charsets.UTF_8)).use { it.readText() }
                val parsed = JSONObject(rawResponse)
                if (!parsed.optBoolean("ok", false)) {
                    return JSONObject().put("ok", false).put("error", parsed.optString("error", "Server error (HTTP $code)."))
                }
                return parsed.optJSONObject("result")
                    ?: JSONObject().put("ok", false).put("error", "Malformed server result.")
            } catch (exc: SocketTimeoutException) {
                lastError = exc.message ?: "Request took too long."
                if (attempt == 1) {
                    try {
                        Thread.sleep(500L)
                    } catch (_: InterruptedException) {
                        break
                    }
                    continue
                }
            } catch (exc: Exception) {
                lastError = exc.message ?: "Network error contacting Quadris Cloud."
                break
            } finally {
                conn?.disconnect()
            }
        }
        return JSONObject()
            .put("ok", false)
            .put("error", if (lastError.contains("timed out", true) || lastError.contains("took too long", true)) "The task needed more time than the connection allowed. Please retry once." else lastError)
    }
}
