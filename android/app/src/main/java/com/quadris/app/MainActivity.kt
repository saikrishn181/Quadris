package com.quadris.app

import android.Manifest
import android.annotation.SuppressLint
import android.app.Activity
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.webkit.JavascriptInterface
import android.webkit.PermissionRequest
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import org.json.JSONArray
import org.json.JSONObject

class MainActivity : Activity() {

    private lateinit var webView: WebView
    private var pendingWebPermission: PermissionRequest? = null

    companion object {
        private const val PREFS_NAME = "quadris_android_prefs"
        private const val KEY_SERVER_URL = "server_url"
        private const val LOCAL_ASSET_URL = "file:///android_asset/index.html"
        private const val AUDIO_REQ_CODE = 1001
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
                val savedUrl = getSavedServerUrl()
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

        val initialUrl = getSavedServerUrl().ifEmpty { LOCAL_ASSET_URL }
        webView.loadUrl(initialUrl)
    }

    override fun onRequestPermissionsResult(
        requestCode: Int,
        permissions: Array<out String>,
        grantResults: IntArray
    ) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == AUDIO_REQ_CODE) {
            val req = pendingWebPermission
            pendingWebPermission = null
            if (req != null) {
                if (grantResults.isNotEmpty() && grantResults[0] == PackageManager.PERMISSION_GRANTED) {
                    req.grant(arrayOf(PermissionRequest.RESOURCE_AUDIO_CAPTURE))
                } else {
                    req.deny()
                }
            }
        }
    }

    override fun onBackPressed() {
        if (this::webView.isInitialized && webView.canGoBack()) {
            webView.goBack()
        } else {
            super.onBackPressed()
        }
    }

    private fun getSavedServerUrl(): String {
        val prefs = getSharedPreferences(PREFS_NAME, MODE_PRIVATE)
        return (prefs.getString(KEY_SERVER_URL, "") ?: "").trim()
    }

    private fun queryLauncherApps(): List<Pair<String, String>> {
        val intent = Intent(Intent.ACTION_MAIN, null).apply {
            addCategory(Intent.CATEGORY_LAUNCHER)
        }
        val entries = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            packageManager.queryIntentActivities(intent, PackageManager.ResolveInfoFlags.of(0L))
        } else {
            @Suppress("DEPRECATION")
            packageManager.queryIntentActivities(intent, 0)
        }
        val seenPackages = HashSet<String>()
        val apps = ArrayList<Pair<String, String>>()
        for (info in entries) {
            val pkg = info.activityInfo?.packageName ?: continue
            if (!seenPackages.add(pkg)) continue
            val label = info.loadLabel(packageManager)?.toString()?.trim() ?: pkg
            if (label.isNotEmpty()) {
                apps.add(Pair(label, pkg))
            }
        }
        apps.sortBy { it.first.lowercase() }
        return apps
    }

    inner class QuadrisAndroidBridge {

        @JavascriptInterface
        fun scanInstalledApps(): String {
            return try {
                val apps = queryLauncherApps()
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
            val cleaned = appQuery.trim().removeSuffix(" app").removeSuffix(" App").trim()
            if (cleaned.isEmpty()) {
                return JSONObject().put("ok", false).put("error", "App name is empty.").toString()
            }
            val apps = queryLauncherApps()
            val targetLower = cleaned.lowercase()
            val exact = apps.firstOrNull {
                it.second.equals(cleaned, ignoreCase = true) || it.first.equals(cleaned, ignoreCase = true)
            }
            val partial = exact ?: apps.firstOrNull { it.first.lowercase().contains(targetLower) }
            if (partial == null) {
                return JSONObject()
                    .put("ok", false)
                    .put("error", "No installed app matched '$cleaned'.")
                    .toString()
            }
            val launchIntent = packageManager.getLaunchIntentForPackage(partial.second)
                ?: return JSONObject()
                    .put("ok", false)
                    .put("error", "App '${partial.first}' cannot be launched directly.")
                    .toString()
            launchIntent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            return try {
                startActivity(launchIntent)
                JSONObject()
                    .put("ok", true)
                    .put("app", partial.first)
                    .put("packageName", partial.second)
                    .put("message", "Opened ${partial.first} on your device.")
                    .toString()
            } catch (exc: Exception) {
                JSONObject()
                    .put("ok", false)
                    .put("error", exc.message ?: "Could not open ${partial.first}.")
                    .toString()
            }
        }

        @JavascriptInterface
        fun draftEmailIntent(to: String, subject: String, body: String): String {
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
                startActivity(intent)
                JSONObject()
                    .put("ok", true)
                    .put("message", "Opened email draft in your Android mail app.")
                    .toString()
            } catch (exc: Exception) {
                JSONObject()
                    .put("ok", false)
                    .put("error", exc.message ?: "No email app found.")
                    .toString()
            }
        }

        @JavascriptInterface
        fun createNoteIntent(title: String, content: String): String {
            val cleanTitle = title.trim().ifEmpty { "Quadris Note" }
            val cleanContent = content.trim()
            if (cleanContent.isEmpty()) {
                return JSONObject().put("ok", false).put("error", "Note content is empty.").toString()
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
                startActivity(chooser)
                JSONObject()
                    .put("ok", true)
                    .put("message", "Opened Android share sheet to save '$cleanTitle' in your Notes app.")
                    .toString()
            } catch (exc: Exception) {
                JSONObject()
                    .put("ok", false)
                    .put("error", exc.message ?: "Could not open share sheet.")
                    .toString()
            }
        }

        @JavascriptInterface
        fun getServerUrl(): String {
            return getSavedServerUrl()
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
            getSharedPreferences(PREFS_NAME, MODE_PRIVATE)
                .edit()
                .putString(KEY_SERVER_URL, cleaned)
                .apply()
            val target = cleaned.ifEmpty { LOCAL_ASSET_URL }
            runOnUiThread {
                webView.loadUrl(target)
            }
            return JSONObject().put("ok", true).put("url", target).toString()
        }
    }
}
