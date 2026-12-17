package com.quadris.app

import android.Manifest
import android.annotation.SuppressLint
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.content.pm.ServiceInfo
import android.graphics.Color
import android.graphics.PixelFormat
import android.graphics.drawable.GradientDrawable
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.provider.Settings
import android.speech.RecognitionListener
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer
import android.text.InputType
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.WindowManager
import android.view.inputmethod.EditorInfo
import android.view.inputmethod.InputMethodManager
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.TextView
import org.json.JSONArray
import org.json.JSONObject
import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit

class QuadrisOverlayService : Service() {

    companion object {
        @Volatile
        var isRunning: Boolean = false
            private set

        private const val NOTIF_CHANNEL_ID = "quadris_overlay_channel"
        private const val NOTIF_ID = 4091
        private const val MAX_AGENT_STEPS = 6
    }

    private val mainHandler = Handler(Looper.getMainLooper())
    private val workerExecutor = Executors.newSingleThreadExecutor()

    private var windowManager: WindowManager? = null
    private var rootLayout: LinearLayout? = null
    private var layoutParams: WindowManager.LayoutParams? = null
    private var barContainer: LinearLayout? = null
    private var collapsedButton: Button? = null
    private var statusRow: LinearLayout? = null
    private var statusLabel: TextView? = null
    private var confirmBtnRow: LinearLayout? = null
    private var confirmNoBtn: Button? = null
    private var confirmYesBtn: Button? = null
    private var commandInput: EditText? = null
    private var micBtn: Button? = null
    private var goStopBtn: Button? = null

    private var speechRecognizer: SpeechRecognizer? = null
    private var isListening = false

    @Volatile
    private var taskRunning = false

    @Volatile
    private var cancelRequested = false

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        isRunning = true
        startServiceForeground()
        if (Settings.canDrawOverlays(this)) {
            setupOverlayBar()
        } else {
            stopSelf()
        }
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (!Settings.canDrawOverlays(this)) {
            stopSelf()
            return START_NOT_STICKY
        }
        if (rootLayout == null) {
            setupOverlayBar()
        }
        return START_STICKY
    }

    override fun onDestroy() {
        super.onDestroy()
        isRunning = false
        cancelRequested = true
        mainHandler.post {
            stopVoiceListening()
            removeOverlayBar()
        }
        workerExecutor.shutdownNow()
    }

    private fun startServiceForeground() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val channel = NotificationChannel(
                NOTIF_CHANNEL_ID,
                "Quadris Floating Command Bar",
                NotificationManager.IMPORTANCE_LOW
            )
            val nm = getSystemService(NotificationManager::class.java)
            nm?.createNotificationChannel(channel)
        }
        val launchIntent = Intent(this, MainActivity::class.java).apply {
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP)
        }
        val pendingIntent = PendingIntent.getActivity(
            this,
            0,
            launchIntent,
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        )
        @Suppress("DEPRECATION")
        val builder = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            Notification.Builder(this, NOTIF_CHANNEL_ID)
        } else {
            Notification.Builder(this)
        }
        val notif = builder
            .setContentTitle("Quadris Quick Bar")
            .setContentText("Floating bottom command bar active.")
            .setSmallIcon(android.R.drawable.ic_btn_speak_now)
            .setContentIntent(pendingIntent)
            .setOngoing(true)
            .build()

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.UPSIDE_DOWN_CAKE) {
            startForeground(NOTIF_ID, notif, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE)
        } else {
            startForeground(NOTIF_ID, notif)
        }
    }

    private fun dp(value: Int): Int {
        return (value * resources.displayMetrics.density).toInt()
    }

    @SuppressLint("ClickableViewAccessibility")
    private fun setupOverlayBar() {
        if (rootLayout != null) return
        val wm = getSystemService(WINDOW_SERVICE) as? WindowManager ?: return
        windowManager = wm

        val overlayType = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
        } else {
            @Suppress("DEPRECATION")
            WindowManager.LayoutParams.TYPE_PHONE
        }

        val params = WindowManager.LayoutParams(
            WindowManager.LayoutParams.MATCH_PARENT,
            WindowManager.LayoutParams.WRAP_CONTENT,
            overlayType,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN,
            PixelFormat.TRANSLUCENT
        ).apply {
            gravity = Gravity.BOTTOM or Gravity.CENTER_HORIZONTAL
            y = dp(12)
        }

        val container = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(10), 0, dp(10), 0)
        }

        val sRow = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            visibility = View.GONE
            setPadding(dp(12), dp(8), dp(12), dp(8))
            background = GradientDrawable().apply {
                setColor(Color.parseColor("#F5111214"))
                cornerRadius = dp(14).toFloat()
                setStroke(dp(1), Color.parseColor("#383B44"))
            }
        }
        val sLabel = TextView(this).apply {
            setTextColor(Color.WHITE)
            textSize = 13f
        }
        sRow.addView(sLabel)

        val cBtnRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            visibility = View.GONE
            setPadding(0, dp(6), 0, 0)
        }
        val noBtn = makePillButton("No", "#26282E", "#FFFFFF")
        val yesBtn = makePillButton("Yes", "#FFFFFF", "#111214")
        val btnLp = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f).apply {
            marginEnd = dp(6)
        }
        val yesLp = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f)
        cBtnRow.addView(noBtn, btnLp)
        cBtnRow.addView(yesBtn, yesLp)
        sRow.addView(cBtnRow)

        val sRowLp = LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.MATCH_PARENT,
            LinearLayout.LayoutParams.WRAP_CONTENT
        ).apply {
            bottomMargin = dp(6)
        }
        container.addView(sRow, sRowLp)

        val bar = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(8), dp(6), dp(8), dp(6))
            background = GradientDrawable().apply {
                setColor(Color.parseColor("#F7111214"))
                cornerRadius = dp(24).toFloat()
                setStroke(dp(1), Color.parseColor("#3C3F47"))
            }
        }

        val collapseBtn = makePillButton("−", "#222429", "#FFFFFF")
        collapseBtn.setOnClickListener { toggleCollapsed(true) }

        val input = EditText(this).apply {
            hint = "Ask Quadris anything..."
            setHintTextColor(Color.parseColor("#8E929B"))
            setTextColor(Color.WHITE)
            textSize = 14f
            background = null
            maxLines = 1
            isSingleLine = true
            imeOptions = EditorInfo.IME_ACTION_SEND
            inputType = InputType.TYPE_CLASS_TEXT
            setPadding(dp(8), dp(6), dp(8), dp(6))
        }
        input.setOnTouchListener { _, event ->
            if (event.action == MotionEvent.ACTION_UP) {
                enableKeyboardFocus(true)
                input.requestFocus()
                val imm = getSystemService(Context.INPUT_METHOD_SERVICE) as? InputMethodManager
                imm?.showSoftInput(input, InputMethodManager.SHOW_IMPLICIT)
            }
            false
        }
        input.setOnEditorActionListener { _, actionId, _ ->
            if (actionId == EditorInfo.IME_ACTION_SEND || actionId == EditorInfo.IME_ACTION_DONE) {
                submitCommandFromBar()
                true
            } else {
                false
            }
        }

        val mic = makePillButton("Mic", "#222429", "#FFFFFF")
        mic.setOnClickListener { toggleVoiceListening() }

        val goBtn = makePillButton("Go", "#FFFFFF", "#111214")
        goBtn.setOnClickListener {
            if (taskRunning) {
                cancelRequested = true
                showStatus("Stopping...", false)
            } else {
                submitCommandFromBar()
            }
        }

        val closeBtn = makePillButton("×", "#222429", "#FFFFFF")
        closeBtn.setOnClickListener { stopSelf() }

        bar.addView(collapseBtn, LinearLayout.LayoutParams(dp(36), dp(36)).apply { marginEnd = dp(4) })
        bar.addView(input, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
        bar.addView(mic, LinearLayout.LayoutParams(dp(46), dp(36)).apply { marginStart = dp(4) })
        bar.addView(goBtn, LinearLayout.LayoutParams(dp(48), dp(36)).apply { marginStart = dp(4) })
        bar.addView(closeBtn, LinearLayout.LayoutParams(dp(36), dp(36)).apply { marginStart = dp(4) })

        val miniBtn = makePillButton("Quadris", "#111214", "#FFFFFF").apply {
            visibility = View.GONE
            setPadding(dp(16), dp(8), dp(16), dp(8))
        }
        miniBtn.setOnClickListener { toggleCollapsed(false) }

        container.addView(bar, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT))
        container.addView(miniBtn, LinearLayout.LayoutParams(LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT).apply {
            gravity = Gravity.END
        })

        try {
            wm.addView(container, params)
            rootLayout = container
            layoutParams = params
            barContainer = bar
            collapsedButton = miniBtn
            statusRow = sRow
            statusLabel = sLabel
            confirmBtnRow = cBtnRow
            confirmNoBtn = noBtn
            confirmYesBtn = yesBtn
            commandInput = input
            micBtn = mic
            goStopBtn = goBtn
        } catch (_: Exception) {
            stopSelf()
        }
    }

    private fun makePillButton(label: String, bgHex: String, textHex: String): Button {
        return Button(this).apply {
            text = label
            textSize = 12f
            isAllCaps = false
            setTextColor(Color.parseColor(textHex))
            setPadding(dp(6), dp(2), dp(6), dp(2))
            minimumWidth = 0
            minWidth = 0
            minimumHeight = 0
            minHeight = 0
            background = GradientDrawable().apply {
                setColor(Color.parseColor(bgHex))
                cornerRadius = dp(18).toFloat()
                setStroke(dp(1), Color.parseColor("#444750"))
            }
        }
    }

    private fun toggleCollapsed(collapsed: Boolean) {
        if (collapsed) {
            enableKeyboardFocus(false)
            barContainer?.visibility = View.GONE
            statusRow?.visibility = View.GONE
            collapsedButton?.visibility = View.VISIBLE
        } else {
            collapsedButton?.visibility = View.GONE
            barContainer?.visibility = View.VISIBLE
        }
    }

    private fun enableKeyboardFocus(focusable: Boolean) {
        val params = layoutParams ?: return
        val root = rootLayout ?: return
        val wm = windowManager ?: return
        if (focusable) {
            params.flags = WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN
        } else {
            params.flags = WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN
            val imm = getSystemService(Context.INPUT_METHOD_SERVICE) as? InputMethodManager
            commandInput?.windowToken?.let { imm?.hideSoftInputFromWindow(it, 0) }
        }
        try {
            wm.updateViewLayout(root, params)
        } catch (_: Exception) {
        }
    }

    private fun removeOverlayBar() {
        val root = rootLayout ?: return
        try {
            windowManager?.removeView(root)
        } catch (_: Exception) {
        }
        rootLayout = null
    }

    private fun showStatus(text: String, autoHide: Boolean) {
        mainHandler.post {
            statusLabel?.text = text
            confirmBtnRow?.visibility = View.GONE
            statusRow?.visibility = View.VISIBLE
            if (autoHide) {
                mainHandler.postDelayed({
                    if (!taskRunning && confirmBtnRow?.visibility != View.VISIBLE) {
                        statusRow?.visibility = View.GONE
                    }
                }, 4500L)
            }
        }
    }

    private fun askConfirmationBlocking(promptText: String): Boolean {
        val latch = CountDownLatch(1)
        var approved = false
        mainHandler.post {
            statusLabel?.text = promptText
            confirmBtnRow?.visibility = View.VISIBLE
            statusRow?.visibility = View.VISIBLE
            confirmNoBtn?.setOnClickListener {
                approved = false
                confirmBtnRow?.visibility = View.GONE
                statusRow?.visibility = View.GONE
                latch.countDown()
            }
            confirmYesBtn?.setOnClickListener {
                approved = true
                confirmBtnRow?.visibility = View.GONE
                latch.countDown()
            }
        }
        return try {
            latch.await(30, TimeUnit.SECONDS)
            approved && !cancelRequested
        } catch (_: InterruptedException) {
            false
        }
    }

    private fun toggleVoiceListening() {
        if (isListening) {
            stopVoiceListening()
            return
        }
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            showStatus("Open Quadris once and allow Microphone permission first.", true)
            return
        }
        if (!SpeechRecognizer.isRecognitionAvailable(this)) {
            showStatus("Speech recognition is not available on this device.", true)
            return
        }
        isListening = true
        micBtn?.text = "Rec"
        showStatus("Listening...", false)

        speechRecognizer?.destroy()
        val recognizer = SpeechRecognizer.createSpeechRecognizer(this)
        speechRecognizer = recognizer
        recognizer.setRecognitionListener(object : RecognitionListener {
            override fun onReadyForSpeech(params: Bundle?) {}
            override fun onBeginningOfSpeech() {}
            override fun onRmsChanged(rmsdB: Float) {}
            override fun onBufferReceived(buffer: ByteArray?) {}
            override fun onEndOfSpeech() {}
            override fun onError(error: Int) {
                isListening = false
                micBtn?.text = "Mic"
                showStatus("Did not catch voice command. Try again.", true)
            }

            override fun onResults(results: Bundle?) {
                isListening = false
                micBtn?.text = "Mic"
                val matches = results?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)
                val spoken = matches?.firstOrNull()?.trim() ?: ""
                if (spoken.isNotEmpty()) {
                    commandInput?.setText(spoken)
                    submitCommandFromBar()
                } else {
                    showStatus("No speech detected.", true)
                }
            }

            override fun onPartialResults(partialResults: Bundle?) {
                val partial = partialResults?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)?.firstOrNull()?.trim()
                if (!partial.isNullOrEmpty()) {
                    commandInput?.setText(partial)
                }
            }

            override fun onEvent(eventType: Int, params: Bundle?) {}
        })
        val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
            putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true)
            putExtra(RecognizerIntent.EXTRA_LANGUAGE, "en-US")
        }
        try {
            recognizer.startListening(intent)
        } catch (_: Exception) {
            isListening = false
            micBtn?.text = "Mic"
            showStatus("Could not start voice listener.", true)
        }
    }

    private fun stopVoiceListening() {
        isListening = false
        micBtn?.text = "Mic"
        try {
            speechRecognizer?.stopListening()
            speechRecognizer?.destroy()
        } catch (_: Exception) {
        }
        speechRecognizer = null
    }

    private fun submitCommandFromBar() {
        val rawText = commandInput?.text?.toString()?.trim() ?: ""
        if (rawText.isEmpty()) return
        enableKeyboardFocus(false)
        commandInput?.setText("")

        if (!AndroidDeviceControl.isDeviceUnlocked(this)) {
            showStatus("Unlock Quadris app first with your password.", true)
            return
        }

        taskRunning = true
        cancelRequested = false
        goStopBtn?.text = "Stop"
        showStatus("Working on: $rawText", false)

        workerExecutor.execute {
            try {
                executeCommand(rawText)
            } finally {
                taskRunning = false
                cancelRequested = false
                mainHandler.post { goStopBtn?.text = "Go" }
            }
        }
    }

    private fun executeCommand(rawText: String) {
        val cleaned = rawText.trim()
        val acc = QuadrisAccessibilityService.instance

        if (Regex("^(?:scan|list|check|show)\\s+(?:all\\s+)?(?:my\\s+)?(?:installed\\s+)?(?:apps|applications)[.!?]*$", RegexOption.IGNORE_CASE).matches(cleaned)) {
            val apps = AndroidDeviceControl.queryLauncherApps(this)
            val preview = apps.take(12).joinToString(", ") { it.first }
            val extra = if (apps.size > 12) " (+${apps.size - 12} more)" else ""
            showStatus("Total ${apps.size} installed apps: $preview$extra", true)
            return
        }

        if (Regex("^(?:go\\s+)?(back|home|recents|notifications)[.!?]*$", RegexOption.IGNORE_CASE).matches(cleaned)) {
            val key = Regex("(back|home|recents|notifications)", RegexOption.IGNORE_CASE).find(cleaned)?.groupValues?.get(1) ?: ""
            if (acc == null) {
                showStatus("Enable Quadris Accessibility service for navigation keys.", true)
                return
            }
            val ok = acc.performSystemAction(key)
            showStatus(if (ok) "Performed $key." else "Could not perform $key.", true)
            return
        }

        val swipeMatch = Regex("^(?:scroll|swipe)\\s+(up|down|left|right)[.!?]*$", RegexOption.IGNORE_CASE).find(cleaned)
        if (swipeMatch != null) {
            if (acc == null) {
                showStatus("Enable Quadris Accessibility service for swipe/scroll.", true)
                return
            }
            val dir = swipeMatch.groupValues[1]
            val ok = acc.swipeDirection(dir)
            showStatus(if (ok) "Swiped $dir." else "Swipe cancelled.", true)
            return
        }

        val clickMatch = Regex("^(?:click|tap|press)\\s+(.+?)[.!?]*$", RegexOption.IGNORE_CASE).find(cleaned)
        if (clickMatch != null) {
            if (acc == null) {
                showStatus("Enable Quadris Accessibility service for cursor taps.", true)
                return
            }
            val label = clickMatch.groupValues[1].trim()
            if (AndroidDeviceControl.isSensitiveTextAction(label)) {
                if (!askConfirmationBlocking("Allow clicking '$label'?")) {
                    showStatus("Cancelled click on '$label'.", true)
                    return
                }
            }
            val res = acc.clickText(label)
            showStatus(res.optString("message", res.optString("error", "Done.")), true)
            return
        }

        val typeMatch = Regex("^type\\s+(.+)$", RegexOption.IGNORE_CASE).find(cleaned)
        if (typeMatch != null) {
            if (acc == null) {
                showStatus("Enable Quadris Accessibility service to type into apps.", true)
                return
            }
            val textVal = typeMatch.groupValues[1].trim()
            if (AndroidDeviceControl.isSensitiveTextAction(textVal)) {
                if (!askConfirmationBlocking("Allow typing '$textVal'?")) {
                    showStatus("Cancelled typing.", true)
                    return
                }
            }
            val res = acc.typeText(textVal)
            showStatus(res.optString("message", res.optString("error", "Done.")), true)
            return
        }

        val spotifyMatch = Regex("^(?:(?:open|launch)\\s+spotify\\s+(?:and|then)\\s+(?:play|search(?:\\s+for)?|listen\\s+to)|(?:play|listen\\s+to)\\s+(?:on\\s+)?spotify\\s*(?:for)?)\\s+(.+?)[.!?]*$", RegexOption.IGNORE_CASE).find(cleaned)
            ?: Regex("^(?:play|listen\\s+to)\\s+(.+?)\\s+(?:on|in)\\s+spotify[.!?]*$", RegexOption.IGNORE_CASE).find(cleaned)
        if (spotifyMatch != null) {
            val query = spotifyMatch.groupValues[1].trim()
            val url = AndroidDeviceControl.buildSpotifySearchUrl(query)
            val res = AndroidDeviceControl.openExternalUrl(this, url)
            showStatus(if (res.optBoolean("ok")) "Opened Spotify for '$query'." else res.optString("error"), true)
            return
        }

        val ytMatch = Regex("^(?:(?:open|launch)\\s+youtube\\s+(?:and|then)\\s+(?:play|search(?:\\s+for)?)|(?:play|search)\\s+(?:on\\s+)?youtube\\s*(?:for)?)\\s+(.+?)[.!?]*$", RegexOption.IGNORE_CASE).find(cleaned)
            ?: Regex("^(?:play|search(?:\\s+for)?)\\s+(.+?)\\s+(?:on|in)\\s+youtube[.!?]*$", RegexOption.IGNORE_CASE).find(cleaned)
        if (ytMatch != null) {
            val query = ytMatch.groupValues[1].trim()
            val url = AndroidDeviceControl.buildYouTubeSearchUrl(query)
            val res = AndroidDeviceControl.openExternalUrl(this, url)
            showStatus(if (res.optBoolean("ok")) "Opened YouTube for '$query'." else res.optString("error"), true)
            return
        }

        val directOpen = Regex("^(?:open|launch|start)(?:\\s+up)?\\s+(.+?)[.!?]*$", RegexOption.IGNORE_CASE).find(cleaned)
        if (directOpen != null && !Regex("\\s+(?:and|then)\\s+", RegexOption.IGNORE_CASE).containsMatchIn(cleaned)) {
            val target = directOpen.groupValues[1].trim()
            val opened = AndroidDeviceControl.openInstalledApp(this, target)
            if (opened.optBoolean("ok")) {
                showStatus(opened.optString("message"), true)
                return
            }
        }

        val serverUrl = AndroidDeviceControl.getSavedServerUrl(this)
        if (serverUrl.isEmpty()) {
            showStatus("Set your Vercel URL in Quadris Settings for multi-step AI control.", true)
            return
        }

        runCloudMultiStepControl(serverUrl, cleaned)
    }

    private fun runCloudMultiStepControl(serverUrl: String, goal: String) {
        val acc = QuadrisAccessibilityService.instance
        val appNames = AndroidDeviceControl.queryLauncherApps(this).map { it.first }
        val stepHistory = JSONArray()

        for (stepIdx in 1..MAX_AGENT_STEPS) {
            if (cancelRequested) {
                showStatus("Stopped by user.", true)
                return
            }
            val screenState = acc?.captureScreenContextJson() ?: JSONObject()
                .put("packageName", "")
                .put("screenWidth", resources.displayMetrics.widthPixels)
                .put("screenHeight", resources.displayMetrics.heightPixels)
                .put("elements", JSONArray())

            showStatus("Step $stepIdx/$MAX_AGENT_STEPS: planning...", false)
            val decision = AndroidDeviceControl.callVercelMobileStep(
                serverUrl,
                goal,
                screenState,
                appNames,
                stepHistory
            )
            if (!decision.optBoolean("ok", false)) {
                showStatus(decision.optString("error", "Cloud control error."), true)
                return
            }

            val action = decision.optString("action", "finish_task")
            val args = decision.optJSONObject("arguments") ?: JSONObject()
            val reply = decision.optString("reply", "")
            val needsConfirm = decision.optBoolean("needs_confirmation", false)

            if (action == "finish_task" || action.isEmpty()) {
                showStatus(reply.ifEmpty { "Done." }, true)
                return
            }

            val summaryText = "$action: $args"
            val sensitiveDetected = needsConfirm ||
                AndroidDeviceControl.isSensitiveTextAction(args.optString("label", "")) ||
                AndroidDeviceControl.isSensitiveTextAction(args.optString("text", ""))
            if (sensitiveDetected) {
                if (!askConfirmationBlocking("Allow $action (${args.optString("label", args.optString("text", "action"))})?")) {
                    showStatus("Cancelled sensitive action.", true)
                    return
                }
            }

            val stepOk: Boolean
            val stepMsg: String
            when (action) {
                "open_mobile_app" -> {
                    val res = AndroidDeviceControl.openInstalledApp(this, args.optString("name", ""))
                    stepOk = res.optBoolean("ok", false)
                    stepMsg = res.optString("message", res.optString("error", ""))
                }
                "open_website" -> {
                    val res = AndroidDeviceControl.openExternalUrl(this, args.optString("url", ""))
                    stepOk = res.optBoolean("ok", false)
                    stepMsg = res.optString("message", res.optString("error", ""))
                }
                "click_text" -> {
                    if (acc == null) {
                        showStatus("Enable Quadris Accessibility service for UI clicks.", true)
                        return
                    }
                    val res = acc.clickText(args.optString("label", ""))
                    stepOk = res.optBoolean("ok", false)
                    stepMsg = res.optString("message", res.optString("error", ""))
                }
                "tap_at" -> {
                    if (acc == null) {
                        showStatus("Enable Quadris Accessibility service for cursor taps.", true)
                        return
                    }
                    stepOk = acc.tapAt(args.optDouble("x", 0.0).toFloat(), args.optDouble("y", 0.0).toFloat())
                    stepMsg = if (stepOk) "Tapped (${args.optInt("x")}, ${args.optInt("y")})." else "Tap failed."
                }
                "type_text" -> {
                    if (acc == null) {
                        showStatus("Enable Quadris Accessibility service to type text.", true)
                        return
                    }
                    val res = acc.typeText(args.optString("text", ""), args.optString("field_hint", ""))
                    stepOk = res.optBoolean("ok", false)
                    stepMsg = res.optString("message", res.optString("error", ""))
                }
                "swipe" -> {
                    if (acc == null) {
                        showStatus("Enable Quadris Accessibility service to swipe.", true)
                        return
                    }
                    stepOk = acc.swipeDirection(args.optString("direction", "up"))
                    stepMsg = if (stepOk) "Swiped ${args.optString("direction")}." else "Swipe failed."
                }
                "press_key" -> {
                    if (acc == null) {
                        showStatus("Enable Quadris Accessibility service for navigation keys.", true)
                        return
                    }
                    stepOk = acc.performSystemAction(args.optString("key", "back"))
                    stepMsg = if (stepOk) "Pressed ${args.optString("key")}." else "Key action failed."
                }
                else -> {
                    showStatus("Blocked unsupported mobile action '$action'.", true)
                    return
                }
            }

            stepHistory.put(
                JSONObject()
                    .put("step", stepIdx)
                    .put("action", summaryText)
                    .put("ok", stepOk)
                    .put("result", stepMsg)
            )
            showStatus(stepMsg.ifEmpty { "Step $stepIdx finished." }, false)
            try {
                Thread.sleep(900L)
            } catch (_: InterruptedException) {
                return
            }
        }
        showStatus("Reached $MAX_AGENT_STEPS-step limit.", true)
    }
}
