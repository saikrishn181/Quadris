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
import android.net.Uri
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.ColorFilter
import android.graphics.Paint
import android.graphics.Path
import android.graphics.PathMeasure
import android.graphics.PixelFormat
import android.graphics.RectF
import android.graphics.drawable.Drawable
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
import android.speech.tts.TextToSpeech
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
import java.util.Locale
import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min

class QuadrisOverlayService : Service() {

    companion object {
        @Volatile
        var isRunning: Boolean = false
            private set

        @Volatile
        var instance: QuadrisOverlayService? = null
            private set

        @Volatile
        var appInForeground: Boolean = false
            private set

        const val ACTION_SYNC_WAKE = "com.quadris.app.ACTION_SYNC_WAKE"
        const val ACTION_RUN_TASK = "com.quadris.app.ACTION_RUN_TASK"
        const val EXTRA_TASK_GOAL = "extra_task_goal"

        private const val NOTIF_CHANNEL_ID = "quadris_overlay_channel"
        private const val NOTIF_ID = 4091
        private const val MAX_AGENT_STEPS = 12

        fun setAppInForeground(inForeground: Boolean) {
            appInForeground = inForeground
            instance?.applyForegroundVisibility()
        }
    }

    private val mainHandler = Handler(Looper.getMainLooper())
    private val workerExecutor = Executors.newSingleThreadExecutor()

    private var windowManager: WindowManager? = null
    private var rootLayout: LinearLayout? = null
    private var layoutParams: WindowManager.LayoutParams? = null
    private var barContainer: LinearLayout? = null
    private var settingsMenuRow: LinearLayout? = null
    private var collapsedButton: Button? = null
    private var collapsedProgressDrawable: PillProgressDrawable? = null
    private var currentTaskProgress: Float = 0f
    @Volatile
    private var pendingCompletionMessage: String = ""
    private var statusRow: LinearLayout? = null
    private var statusLabel: TextView? = null
    private var qaContainer: LinearLayout? = null
    private var confirmBtnRow: LinearLayout? = null
    private var confirmNoBtn: Button? = null
    private var confirmYesBtn: Button? = null
    private var menuBtn: Button? = null
    private var moveBarBtn: Button? = null
    private var wakeMenuBtn: Button? = null
    private var sizeDownBtn: Button? = null
    private var sizeUpBtn: Button? = null
    private var hideBarBtn: Button? = null
    private var closeBarBtn: Button? = null
    private var commandInput: EditText? = null
    private var micBtn: Button? = null
    private var goStopBtn: Button? = null

    private val overlayChatHistory = JSONArray()

    private var speechRecognizer: SpeechRecognizer? = null
    private var ttsEngine: TextToSpeech? = null
    @Volatile
    private var ttsReady = false
    private var isManualListening = false
    private var isWakeListening = false
    private var awaitingWakeCommand = false
    private var wakeErrorCount = 0
    private var wakeActive = false
    private var moveModeActive = false
    private var settingsMenuOpen = false
    private var scaleIndex = 1

    private var dragStartRawX = 0f
    private var dragStartRawY = 0f
    private var dragStartParamX = 0
    private var dragStartParamY = 0

    @Volatile
    private var taskRunning = false

    @Volatile
    private var cancelRequested = false

    @Volatile
    private var lastCommandGoal: String = ""

    private val restartWakeRunnable = Runnable {
        if (!appInForeground && wakeActive && !isManualListening && !taskRunning) {
            startWakeRecognizer()
        }
    }

    override fun onBind(intent: Intent?): IBinder? = null

    private class PillProgressDrawable(private val strokePx: Float) : Drawable() {
        private var progress: Float = 0f
        private var ringVisible: Boolean = false
        private val rect = RectF()
        private val fullPath = Path()
        private val segmentPath = Path()
        private val pathMeasure = PathMeasure()
        private val fillPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            style = Paint.Style.FILL
            color = Color.parseColor("#0A0A0A")
        }
        private val idleBorderPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            style = Paint.Style.STROKE
            strokeWidth = (strokePx * 0.5f).coerceAtLeast(1f)
            color = Color.parseColor("#3F3F46")
        }
        private val trackPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            style = Paint.Style.STROKE
            strokeWidth = strokePx
            color = Color.parseColor("#4022C55E")
        }
        private val progressPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            style = Paint.Style.STROKE
            strokeWidth = strokePx
            strokeCap = Paint.Cap.ROUND
            color = Color.parseColor("#22C55E")
        }

        fun update(value: Float, showRing: Boolean) {
            progress = value.coerceIn(0f, 1f)
            ringVisible = showRing
            invalidateSelf()
        }

        override fun draw(canvas: Canvas) {
            val b = bounds
            if (b.isEmpty) return
            val inset = strokePx / 2f + 1f
            rect.set(b.left + inset, b.top + inset, b.right - inset, b.bottom - inset)
            val cornerRadius = (rect.height() / 2f).coerceAtLeast(1f)
            fullPath.reset()
            fullPath.addRoundRect(rect, cornerRadius, cornerRadius, Path.Direction.CW)
            canvas.drawPath(fullPath, fillPaint)
            if (ringVisible) {
                canvas.drawPath(fullPath, trackPaint)
                if (progress > 0f) {
                    pathMeasure.setPath(fullPath, false)
                    val len = pathMeasure.length
                    segmentPath.reset()
                    pathMeasure.getSegment(0f, len * progress, segmentPath, true)
                    canvas.drawPath(segmentPath, progressPaint)
                }
            } else {
                canvas.drawPath(fullPath, idleBorderPaint)
            }
        }

        override fun setAlpha(alpha: Int) {
            fillPaint.alpha = alpha
            idleBorderPaint.alpha = alpha
            trackPaint.alpha = alpha
            progressPaint.alpha = alpha
        }

        override fun setColorFilter(colorFilter: ColorFilter?) {
            fillPaint.colorFilter = colorFilter
            idleBorderPaint.colorFilter = colorFilter
            trackPaint.colorFilter = colorFilter
            progressPaint.colorFilter = colorFilter
        }

        @Deprecated("Deprecated in Java")
        override fun getOpacity(): Int = PixelFormat.TRANSLUCENT
    }

    private fun updateTaskProgress(value: Float, showCompleteFlash: Boolean = false) {
        val clamped = value.coerceIn(0f, 1f)
        currentTaskProgress = clamped
        mainHandler.post {
            collapsedProgressDrawable?.update(clamped, taskRunning || showCompleteFlash)
        }
    }

    private fun setBarHiddenForTask(hidden: Boolean) {
        mainHandler.post {
            val root = rootLayout ?: return@post
            if (appInForeground) {
                root.visibility = View.GONE
            } else {
                root.visibility = View.VISIBLE
                if (hidden) {
                    enableKeyboardFocus(false)
                    updateTaskProgress(if (currentTaskProgress <= 0f) 0.12f else currentTaskProgress)
                }
                toggleCollapsed(hidden)
            }
        }
    }

    fun applyForegroundVisibility() {
        mainHandler.post {
            val root = rootLayout ?: return@post
            if (appInForeground) {
                enableKeyboardFocus(false)
                toggleSettingsMenu(false)
                root.visibility = View.GONE
                mainHandler.removeCallbacks(restartWakeRunnable)
                stopRecognizer()
            } else {
                root.visibility = View.VISIBLE
                if (taskRunning) {
                    toggleCollapsed(true)
                } else if (wakeActive && !isManualListening) {
                    scheduleWakeIfEnabled(350L)
                }
            }
        }
    }

    override fun onCreate() {
        super.onCreate()
        isRunning = true
        instance = this
        startServiceForeground()
        ttsEngine = TextToSpeech(this) { status ->
            ttsReady = status == TextToSpeech.SUCCESS
        }
        if (Settings.canDrawOverlays(this)) {
            setupOverlayBar()
            syncWakeFromPrefs()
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
        syncWakeFromPrefs()
        if (intent?.action == ACTION_RUN_TASK) {
            val externalGoal = intent.getStringExtra(EXTRA_TASK_GOAL)?.trim() ?: ""
            if (externalGoal.isNotEmpty() && !taskRunning) {
                runExternalGoal(externalGoal)
            }
        }
        return START_STICKY
    }

    private fun runExternalGoal(rawText: String) {
        if (!AndroidDeviceControl.isDeviceUnlocked(this)) {
            showStatus("Unlock Quadris app first with your password.", true)
            return
        }
        taskRunning = true
        cancelRequested = false
        mainHandler.post {
            goStopBtn?.text = "Stop"
            setBarHiddenForTask(true)
        }
        workerExecutor.execute {
            try {
                executeCommand(rawText)
            } finally {
                taskRunning = false
                cancelRequested = false
                updateTaskProgress(1f, showCompleteFlash = true)
                mainHandler.postDelayed({
                    goStopBtn?.text = "Go"
                    collapsedProgressDrawable?.update(0f, false)
                    currentTaskProgress = 0f
                    setBarHiddenForTask(false)
                    val doneText = pendingCompletionMessage.ifEmpty { "Task completed." }
                    pendingCompletionMessage = ""
                    showStatus(doneText, false)
                    AndroidDeviceControl.showLocalNotification(this@QuadrisOverlayService, "Quadris", doneText)
                    scheduleWakeIfEnabled(900L)
                }, 650L)
            }
        }
    }

    override fun onDestroy() {
        super.onDestroy()
        isRunning = false
        if (instance === this) {
            instance = null
        }
        cancelRequested = true
        wakeActive = false
        mainHandler.removeCallbacks(restartWakeRunnable)
        mainHandler.post {
            stopRecognizer()
            stopSpeaking()
            try {
                ttsEngine?.shutdown()
            } catch (_: Exception) {
            }
            ttsEngine = null
            ttsReady = false
            removeOverlayBar()
        }
        workerExecutor.shutdownNow()
    }

    fun syncWakeFromPrefs() {
        val enabled = AndroidDeviceControl.isWakeWordEnabled(this)
        mainHandler.post {
            setWakeWordInternal(enabled, false)
        }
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
            .setContentText("Floating command bar & cursor control active.")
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
        return max(1, (value * resources.displayMetrics.density).toInt())
    }

    private fun barWidthForScale(idx: Int): Int {
        val screenW = max(dp(300), resources.displayMetrics.widthPixels)
        val fraction = when (idx.coerceIn(0, 2)) {
            0 -> 0.76f
            1 -> 0.90f
            else -> 0.98f
        }
        return (screenW * fraction).toInt()
    }

    private fun applyScaleLayout() {
        val params = layoutParams ?: return
        val root = rootLayout ?: return
        val wm = windowManager ?: return
        val padV = when (scaleIndex) {
            0 -> dp(4)
            1 -> dp(6)
            else -> dp(9)
        }
        val textSz = when (scaleIndex) {
            0 -> 13f
            1 -> 14f
            else -> 16f
        }
        commandInput?.textSize = textSz
        barContainer?.setPadding(dp(8), padV, dp(8), padV)
        params.width = if (collapsedButton?.visibility == View.VISIBLE) {
            WindowManager.LayoutParams.WRAP_CONTENT
        } else {
            barWidthForScale(scaleIndex)
        }
        try {
            wm.updateViewLayout(root, params)
        } catch (_: Exception) {
        }
    }

    @SuppressLint("ClickableViewAccessibility")
    private fun setupOverlayBar() {
        if (rootLayout != null) return
        val wm = getSystemService(WINDOW_SERVICE) as? WindowManager ?: return
        windowManager = wm
        scaleIndex = AndroidDeviceControl.getBarScaleIndex(this)

        val overlayType = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
        } else {
            @Suppress("DEPRECATION")
            WindowManager.LayoutParams.TYPE_PHONE
        }

        val savedX = AndroidDeviceControl.getBarPositionX(this)
        val savedY = AndroidDeviceControl.getBarPositionY(this, dp(12))

        val params = WindowManager.LayoutParams(
            barWidthForScale(scaleIndex),
            WindowManager.LayoutParams.WRAP_CONTENT,
            overlayType,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN,
            PixelFormat.TRANSLUCENT
        ).apply {
            gravity = Gravity.BOTTOM or Gravity.CENTER_HORIZONTAL
            x = savedX
            y = savedY
        }

        val container = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(6), 0, dp(6), 0)
        }

        val sRow = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            visibility = View.GONE
            setPadding(dp(12), dp(9), dp(12), dp(9))
            background = GradientDrawable().apply {
                setColor(Color.WHITE)
                cornerRadius = dp(12).toFloat()
                setStroke(dp(1), Color.parseColor("#0A0A0A"))
            }
        }
        val sLabel = TextView(this).apply {
            setTextColor(Color.parseColor("#0A0A0A"))
            textSize = 14f
        }
        sLabel.setOnClickListener {
            if (!taskRunning && confirmBtnRow?.visibility != View.VISIBLE && qaContainer?.visibility != View.VISIBLE) {
                sRow.visibility = View.GONE
            }
        }
        sRow.addView(sLabel)

        val qaBox = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            visibility = View.GONE
            setPadding(0, dp(8), 0, 0)
        }
        sRow.addView(qaBox)

        val cBtnRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            visibility = View.GONE
            setPadding(0, dp(8), 0, 0)
        }
        val noBtn = makePillButton("No", "#F4F4F5", "#0A0A0A")
        val yesBtn = makePillButton("Yes", "#0A0A0A", "#FFFFFF")
        cBtnRow.addView(noBtn, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f).apply {
            marginEnd = dp(6)
        })
        cBtnRow.addView(yesBtn, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
        sRow.addView(cBtnRow)

        container.addView(sRow, LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.MATCH_PARENT,
            LinearLayout.LayoutParams.WRAP_CONTENT
        ).apply { bottomMargin = dp(6) })

        val menuRow = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            visibility = View.GONE
            setPadding(dp(8), dp(8), dp(8), dp(8))
            background = GradientDrawable().apply {
                setColor(Color.WHITE)
                cornerRadius = dp(12).toFloat()
                setStroke(dp(1), Color.parseColor("#0A0A0A"))
            }
        }

        val menuTop = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
        }
        val mvBtn = makePillButton("Move", "#F4F4F5", "#0A0A0A")
        val wkBtn = makePillButton("Wake: Off", "#F4F4F5", "#0A0A0A")
        val hdBtn = makePillButton("Hide", "#F4F4F5", "#0A0A0A")
        val clBtn = makePillButton("Close", "#FEF2F2", "#B91C1C")

        val menuTopLp = LinearLayout.LayoutParams(0, dp(34), 1f).apply { marginEnd = dp(4) }
        val menuLastLp = LinearLayout.LayoutParams(0, dp(34), 1f)
        menuTop.addView(mvBtn, menuTopLp)
        menuTop.addView(wkBtn, LinearLayout.LayoutParams(0, dp(34), 1f).apply { marginEnd = dp(4) })
        menuTop.addView(hdBtn, LinearLayout.LayoutParams(0, dp(34), 1f).apply { marginEnd = dp(4) })
        menuTop.addView(clBtn, menuLastLp)

        val menuBottom = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            setPadding(0, dp(6), 0, 0)
        }
        val sDownBtn = makePillButton("Size −", "#F4F4F5", "#0A0A0A")
        val sUpBtn = makePillButton("Size +", "#F4F4F5", "#0A0A0A")
        val rstPosBtn = makePillButton("Center", "#F4F4F5", "#0A0A0A")
        menuBottom.addView(sDownBtn, LinearLayout.LayoutParams(0, dp(32), 1f).apply { marginEnd = dp(4) })
        menuBottom.addView(sUpBtn, LinearLayout.LayoutParams(0, dp(32), 1f).apply { marginEnd = dp(4) })
        menuBottom.addView(rstPosBtn, LinearLayout.LayoutParams(0, dp(32), 1f))

        menuRow.addView(menuTop)
        menuRow.addView(menuBottom)
        container.addView(menuRow, LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.MATCH_PARENT,
            LinearLayout.LayoutParams.WRAP_CONTENT
        ).apply { bottomMargin = dp(6) })

        val bar = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(8), dp(6), dp(8), dp(6))
            background = GradientDrawable().apply {
                setColor(Color.WHITE)
                cornerRadius = dp(12).toFloat()
                setStroke(dp(1), Color.parseColor("#0A0A0A"))
            }
        }

        val dotsBtn = makePillButton("⋮", "#F4F4F5", "#0A0A0A")
        dotsBtn.setOnClickListener {
            toggleSettingsMenu(!settingsMenuOpen)
        }

        val input = EditText(this).apply {
            hint = "Message Quadris..."
            setHintTextColor(Color.parseColor("#71717A"))
            setTextColor(Color.parseColor("#0A0A0A"))
            textSize = 14f
            background = null
            maxLines = 1
            isSingleLine = true
            imeOptions = EditorInfo.IME_ACTION_SEND
            inputType = InputType.TYPE_CLASS_TEXT
            setPadding(dp(8), dp(6), dp(8), dp(6))
        }
        input.setOnTouchListener { _, event ->
            if (moveModeActive) {
                handleBarDragTouch(event)
                return@setOnTouchListener true
            }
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

        val mic = makePillButton("Mic", "#F4F4F5", "#0A0A0A")
        mic.setOnClickListener { toggleManualVoiceListening() }

        val goBtn = makePillButton("Go", "#0A0A0A", "#FFFFFF")
        goBtn.setOnClickListener {
            if (taskRunning) {
                cancelRequested = true
                showStatus("Stopping...", true)
            } else {
                submitCommandFromBar()
            }
        }

        bar.setOnTouchListener { _, event ->
            if (moveModeActive) {
                handleBarDragTouch(event)
                true
            } else {
                false
            }
        }

        bar.addView(dotsBtn, LinearLayout.LayoutParams(dp(34), dp(36)).apply { marginEnd = dp(4) })
        bar.addView(input, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
        bar.addView(mic, LinearLayout.LayoutParams(dp(46), dp(36)).apply { marginStart = dp(4) })
        bar.addView(goBtn, LinearLayout.LayoutParams(dp(46), dp(36)).apply { marginStart = dp(4) })

        val pillDrawable = PillProgressDrawable(dp(3).toFloat())
        val miniBtn = makePillButton("Quadris", "#0A0A0A", "#FFFFFF").apply {
            visibility = View.GONE
            background = pillDrawable
            setPadding(dp(18), dp(10), dp(18), dp(10))
        }
        var miniMoved = false
        miniBtn.setOnTouchListener { _, event ->
            when (event.actionMasked) {
                MotionEvent.ACTION_DOWN -> {
                    miniMoved = false
                    dragStartRawX = event.rawX
                    dragStartRawY = event.rawY
                    dragStartParamX = params.x
                    dragStartParamY = params.y
                    true
                }
                MotionEvent.ACTION_MOVE -> {
                    val dx = event.rawX - dragStartRawX
                    val dy = event.rawY - dragStartRawY
                    if (abs(dx) > dp(6) || abs(dy) > dp(6)) {
                        miniMoved = true
                        updateDraggedPosition(dx, dy)
                    }
                    true
                }
                MotionEvent.ACTION_UP -> {
                    if (!miniMoved) {
                        toggleCollapsed(false)
                    }
                    true
                }
                else -> false
            }
        }

        mvBtn.setOnClickListener {
            moveModeActive = !moveModeActive
            mvBtn.text = if (moveModeActive) "Lock Pos" else "Move"
            mvBtn.setBackgroundColor(Color.parseColor(if (moveModeActive) "#0A0A0A" else "#F4F4F5"))
            mvBtn.setTextColor(Color.parseColor(if (moveModeActive) "#FFFFFF" else "#0A0A0A"))
            if (moveModeActive) {
                enableKeyboardFocus(false)
                showStatus("Drag the bar anywhere, then tap 'Lock Pos' inside ⋮.", true)
            } else {
                showStatus("Bar position saved.", true)
            }
        }

        wkBtn.setOnClickListener {
            setWakeWordInternal(!wakeActive, true)
        }

        hdBtn.setOnClickListener {
            toggleSettingsMenu(false)
            toggleCollapsed(true)
        }

        clBtn.setOnClickListener {
            AndroidDeviceControl.setFloatingBarEnabled(this, false)
            stopSelf()
        }

        sDownBtn.setOnClickListener {
            scaleIndex = max(0, scaleIndex - 1)
            AndroidDeviceControl.setBarScaleIndex(this, scaleIndex)
            applyScaleLayout()
            showStatus("Bar size: ${listOf("Compact", "Standard", "Wide")[scaleIndex]}", true)
        }

        sUpBtn.setOnClickListener {
            scaleIndex = min(2, scaleIndex + 1)
            AndroidDeviceControl.setBarScaleIndex(this, scaleIndex)
            applyScaleLayout()
            showStatus("Bar size: ${listOf("Compact", "Standard", "Wide")[scaleIndex]}", true)
        }

        rstPosBtn.setOnClickListener {
            params.x = 0
            params.y = dp(12)
            AndroidDeviceControl.setBarPosition(this, params.x, params.y)
            try {
                wm.updateViewLayout(container, params)
            } catch (_: Exception) {
            }
            showStatus("Bar reset to bottom center.", true)
        }

        container.addView(bar, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT))
        container.addView(miniBtn, LinearLayout.LayoutParams(LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT).apply {
            gravity = Gravity.END
        })

        container.visibility = if (appInForeground) View.GONE else View.VISIBLE
        try {
            wm.addView(container, params)
            rootLayout = container
            layoutParams = params
            barContainer = bar
            settingsMenuRow = menuRow
            collapsedButton = miniBtn
            collapsedProgressDrawable = pillDrawable
            statusRow = sRow
            statusLabel = sLabel
            qaContainer = qaBox
            confirmBtnRow = cBtnRow
            confirmNoBtn = noBtn
            confirmYesBtn = yesBtn
            menuBtn = dotsBtn
            moveBarBtn = mvBtn
            wakeMenuBtn = wkBtn
            sizeDownBtn = sDownBtn
            sizeUpBtn = sUpBtn
            hideBarBtn = hdBtn
            closeBarBtn = clBtn
            commandInput = input
            micBtn = mic
            goStopBtn = goBtn
            applyScaleLayout()
        } catch (_: Exception) {
            stopSelf()
        }
    }

    private fun handleBarDragTouch(event: MotionEvent) {
        val params = layoutParams ?: return
        when (event.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                dragStartRawX = event.rawX
                dragStartRawY = event.rawY
                dragStartParamX = params.x
                dragStartParamY = params.y
            }
            MotionEvent.ACTION_MOVE -> {
                updateDraggedPosition(event.rawX - dragStartRawX, event.rawY - dragStartRawY)
            }
        }
    }

    private fun updateDraggedPosition(dx: Float, dy: Float) {
        val params = layoutParams ?: return
        val container = rootLayout ?: return
        val wm = windowManager ?: return
        val dm = resources.displayMetrics
        val maxX = max(dp(40), dm.widthPixels / 3)
        val maxY = max(dp(80), dm.heightPixels - dp(120))
        params.x = (dragStartParamX + dx.toInt()).coerceIn(-maxX, maxX)
        params.y = (dragStartParamY - dy.toInt()).coerceIn(dp(4), maxY)
        AndroidDeviceControl.setBarPosition(this, params.x, params.y)
        try {
            wm.updateViewLayout(container, params)
        } catch (_: Exception) {
        }
    }

    private fun toggleSettingsMenu(open: Boolean) {
        settingsMenuOpen = open
        settingsMenuRow?.visibility = if (open) View.VISIBLE else View.GONE
    }

    private fun makePillButton(label: String, bgHex: String, textHex: String): Button {
        return Button(this).apply {
            text = label
            textSize = 12f
            isAllCaps = false
            setTextColor(Color.parseColor(textHex))
            setPadding(dp(8), dp(2), dp(8), dp(2))
            minimumWidth = 0
            minWidth = 0
            minimumHeight = 0
            minHeight = 0
            background = GradientDrawable().apply {
                setColor(Color.parseColor(bgHex))
                cornerRadius = dp(8).toFloat()
                setStroke(dp(1), Color.parseColor("#E4E4E7"))
            }
        }
    }

    private fun toggleCollapsed(collapsed: Boolean) {
        val params = layoutParams ?: return
        val root = rootLayout ?: return
        val wm = windowManager ?: return
        if (collapsed) {
            enableKeyboardFocus(false)
            toggleSettingsMenu(false)
            barContainer?.visibility = View.GONE
            statusRow?.visibility = View.GONE
            collapsedButton?.visibility = View.VISIBLE
            params.width = WindowManager.LayoutParams.WRAP_CONTENT
        } else {
            collapsedButton?.visibility = View.GONE
            barContainer?.visibility = View.VISIBLE
            params.width = barWidthForScale(scaleIndex)
        }
        try {
            wm.updateViewLayout(root, params)
        } catch (_: Exception) {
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

    private var replyDismissToken: Int = 0

    private fun stopSpeaking() {
        try {
            ttsEngine?.stop()
        } catch (_: Exception) {
        }
    }

    private fun speakIfEnabled(text: String) {
        if (!AndroidDeviceControl.isVoiceReplyEnabled(this)) return
        val engine = ttsEngine
        if (engine == null || !ttsReady) return
        val trimmed = text.trim()
        if (trimmed.isEmpty() || trimmed == "Thinking..." || trimmed == "Working..." || trimmed.startsWith("Listening")) {
            return
        }
        val clean = AndroidDeviceControl.cleanTextForSpeech(trimmed)
        if (clean.isEmpty()) return
        val langTag = AndroidDeviceControl.resolveTtsLocaleTag(clean, AndroidDeviceControl.getSpeechLanguage(this))
        try {
            engine.language = Locale.forLanguageTag(langTag)
            engine.speak(clean, TextToSpeech.QUEUE_FLUSH, null, "quadris_overlay_${System.currentTimeMillis()}")
        } catch (_: Exception) {
        }
    }

    private fun parseClarifyingQuestions(rawText: String): Pair<String, List<String>> {
        val lines = rawText.lines().map { it.trim() }.filter { it.isNotEmpty() }
        val numberedRe = Regex("^(?:\\d+[.)]|[-•*])\\s+(.+)$")
        val headerLines = mutableListOf<String>()
        val questions = mutableListOf<String>()
        for (line in lines) {
            val match = numberedRe.find(line)
            if (match != null) {
                val qText = match.groupValues[1].trim()
                if (qText.isNotEmpty()) {
                    questions.add(qText)
                }
            } else if (questions.isEmpty()) {
                headerLines.add(line)
            }
        }
        if (questions.isNotEmpty()) {
            val header = headerLines.joinToString(" ").ifEmpty { "Please answer these quick questions:" }
            return header to questions.take(6)
        }
        return rawText to emptyList()
    }

    @SuppressLint("ClickableViewAccessibility")
    private fun renderInteractiveQaCard(header: String, questions: List<String>) {
        val qaBox = qaContainer ?: return
        qaBox.removeAllViews()
        statusLabel?.text = header
        val answerInputs = mutableListOf<Pair<String, EditText>>()
        for ((index, question) in questions.withIndex()) {
            val qLabel = TextView(this).apply {
                text = "Q${index + 1}. $question"
                setTextColor(Color.parseColor("#0A0A0A"))
                textSize = 13f
                setPadding(0, if (index == 0) 0 else dp(8), 0, dp(4))
            }
            val ansInput = EditText(this).apply {
                hint = "Tap to type your answer..."
                setHintTextColor(Color.parseColor("#71717A"))
                setTextColor(Color.parseColor("#0A0A0A"))
                textSize = 13f
                isSingleLine = true
                inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_CAP_SENTENCES
                imeOptions = if (index == questions.lastIndex) EditorInfo.IME_ACTION_DONE else EditorInfo.IME_ACTION_NEXT
                setPadding(dp(10), dp(7), dp(10), dp(7))
                background = GradientDrawable().apply {
                    setColor(Color.parseColor("#F4F4F5"))
                    cornerRadius = dp(8).toFloat()
                    setStroke(dp(1), Color.parseColor("#D4D4D8"))
                }
            }
            val focusAction = {
                enableKeyboardFocus(true)
                ansInput.requestFocus()
                ansInput.post {
                    val imm = getSystemService(Context.INPUT_METHOD_SERVICE) as? InputMethodManager
                    imm?.showSoftInput(ansInput, InputMethodManager.SHOW_IMPLICIT)
                }
            }
            qLabel.setOnClickListener { focusAction() }
            ansInput.setOnTouchListener { _, event ->
                if (event.action == MotionEvent.ACTION_UP) {
                    focusAction()
                }
                false
            }
            qaBox.addView(qLabel)
            qaBox.addView(
                ansInput,
                LinearLayout.LayoutParams(
                    LinearLayout.LayoutParams.MATCH_PARENT,
                    LinearLayout.LayoutParams.WRAP_CONTENT
                )
            )
            answerInputs.add(question to ansInput)
        }

        val btnRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            setPadding(0, dp(10), 0, 0)
        }
        val cancelBtn = makePillButton("Cancel", "#F4F4F5", "#0A0A0A")
        val sendBtn = makePillButton("Send Answers", "#0A0A0A", "#FFFFFF")
        cancelBtn.setOnClickListener {
            qaBox.visibility = View.GONE
            qaBox.removeAllViews()
            enableKeyboardFocus(false)
            statusRow?.visibility = View.GONE
        }
        sendBtn.setOnClickListener {
            val parts = answerInputs.mapIndexedNotNull { idx, (qText, inputEl) ->
                val ans = inputEl.text?.toString()?.trim().orEmpty()
                if (ans.isEmpty()) null else "${idx + 1}. $qText -> $ans"
            }
            if (parts.isEmpty()) {
                return@setOnClickListener
            }
            val combined = parts.joinToString("\n")
            qaBox.visibility = View.GONE
            qaBox.removeAllViews()
            statusRow?.visibility = View.GONE
            commandInput?.setText(combined)
            submitCommandFromBar()
        }
        btnRow.addView(
            cancelBtn,
            LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f).apply { marginEnd = dp(6) }
        )
        btnRow.addView(
            sendBtn,
            LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1.4f)
        )
        qaBox.addView(btnRow)
        qaBox.visibility = View.VISIBLE
        confirmBtnRow?.visibility = View.GONE
        statusRow?.visibility = View.VISIBLE

        val params = layoutParams
        val root = rootLayout
        val wm = windowManager
        if (params != null && root != null && wm != null) {
            params.width = barWidthForScale(max(scaleIndex, 1))
            try {
                wm.updateViewLayout(root, params)
            } catch (_: Exception) {
            }
        }
    }

    private fun showStatus(text: String, autoHide: Boolean) {
        val trimmed = text.trim()
        val isTransient = trimmed == "Working..." || trimmed == "Thinking..." || trimmed == "Stopping..." || trimmed.startsWith("Listening")
        if (!isTransient && trimmed.isNotEmpty() && taskRunning) {
            pendingCompletionMessage = trimmed
        }
        speakIfEnabled(trimmed)
        mainHandler.post {
            if (appInForeground || collapsedButton?.visibility == View.VISIBLE) {
                return@post
            }
            replyDismissToken += 1
            val currentToken = replyDismissToken
            val (qaHeader, qaItems) = if (!isTransient && !taskRunning && trimmed.contains("?")) {
                parseClarifyingQuestions(trimmed)
            } else {
                trimmed to emptyList()
            }
            if (qaItems.isNotEmpty()) {
                renderInteractiveQaCard(qaHeader, qaItems)
                return@post
            }
            qaContainer?.visibility = View.GONE
            qaContainer?.removeAllViews()
            statusLabel?.text = trimmed
            confirmBtnRow?.visibility = View.GONE
            statusRow?.visibility = View.VISIBLE
            if (autoHide) {
                mainHandler.postDelayed({
                    if (replyDismissToken == currentToken && !taskRunning && !isWakeListening && confirmBtnRow?.visibility != View.VISIBLE && qaContainer?.visibility != View.VISIBLE) {
                        statusRow?.visibility = View.GONE
                    }
                }, 4200L)
            }
        }
    }

    private fun finishAndRecord(userCmd: String, reply: String, autoHide: Boolean = false) {
        val cleanReply = reply.trim().ifEmpty { "Task completed." }
        pendingCompletionMessage = cleanReply
        appendOverlayChatTurn(userCmd, cleanReply)
        showStatus(cleanReply, autoHide)
    }

    private fun askConfirmationBlocking(promptText: String): Boolean {
        val latch = CountDownLatch(1)
        var approved = false
        mainHandler.post {
            rootLayout?.visibility = View.VISIBLE
            if (collapsedButton?.visibility == View.VISIBLE) {
                toggleCollapsed(false)
            }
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
                if (taskRunning) {
                    setBarHiddenForTask(true)
                }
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

    private fun setWakeWordInternal(enabled: Boolean, announce: Boolean) {
        if (enabled && checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            wakeActive = false
            AndroidDeviceControl.setWakeWordEnabled(this, false)
            updateWakeButtonUi()
            showStatus("Open Quadris once and allow Microphone permission first.", true)
            return
        }
        wakeActive = enabled
        AndroidDeviceControl.setWakeWordEnabled(this, enabled)
        updateWakeButtonUi()
        mainHandler.removeCallbacks(restartWakeRunnable)
        if (enabled) {
            awaitingWakeCommand = false
            if (announce) {
                showStatus("Wake word 'Quadris' is ON. Say 'Quadris' anytime.", true)
            }
            if (!isManualListening && !taskRunning) {
                startWakeRecognizer()
            }
        } else {
            if (isWakeListening) {
                stopRecognizer()
            }
            if (announce) {
                showStatus("Wake word OFF. Tap Mic anytime.", true)
            }
        }
    }

    private fun updateWakeButtonUi() {
        wakeMenuBtn?.text = if (wakeActive) "Wake: On" else "Wake: Off"
        micBtn?.text = when {
            isManualListening -> "Rec"
            wakeActive && awaitingWakeCommand -> "Rec"
            wakeActive -> "Mic*"
            else -> "Mic"
        }
    }

    private fun toggleManualVoiceListening() {
        if (isManualListening) {
            stopRecognizer()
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
        stopRecognizer()
        stopSpeaking()
        mainHandler.removeCallbacks(restartWakeRunnable)
        isManualListening = true
        isWakeListening = false
        awaitingWakeCommand = false
        updateWakeButtonUi()
        showStatus("Listening...", false)

        val recognizer = SpeechRecognizer.createSpeechRecognizer(this)
        speechRecognizer = recognizer
        recognizer.setRecognitionListener(object : RecognitionListener {
            override fun onReadyForSpeech(params: Bundle?) {}
            override fun onBeginningOfSpeech() {}
            override fun onRmsChanged(rmsdB: Float) {}
            override fun onBufferReceived(buffer: ByteArray?) {}
            override fun onEndOfSpeech() {}
            override fun onError(error: Int) {
                isManualListening = false
                updateWakeButtonUi()
                showStatus("Did not catch voice command. Try again.", true)
                scheduleWakeIfEnabled(550L)
            }

            override fun onResults(results: Bundle?) {
                isManualListening = false
                updateWakeButtonUi()
                val spoken = results?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)?.firstOrNull()?.trim() ?: ""
                if (spoken.isNotEmpty()) {
                    commandInput?.setText(spoken)
                    submitCommandFromBar()
                } else {
                    showStatus("No speech detected.", true)
                    scheduleWakeIfEnabled(550L)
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
        startRecognizerIntent(recognizer)
    }

    private fun startWakeRecognizer() {
        if (appInForeground || !wakeActive || isManualListening || taskRunning) return
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            setWakeWordInternal(false, true)
            return
        }
        if (!SpeechRecognizer.isRecognitionAvailable(this)) {
            setWakeWordInternal(false, true)
            return
        }
        stopRecognizer()
        isWakeListening = true
        updateWakeButtonUi()

        val recognizer = SpeechRecognizer.createSpeechRecognizer(this)
        speechRecognizer = recognizer
        recognizer.setRecognitionListener(object : RecognitionListener {
            override fun onReadyForSpeech(params: Bundle?) {}
            override fun onBeginningOfSpeech() {}
            override fun onRmsChanged(rmsdB: Float) {}
            override fun onBufferReceived(buffer: ByteArray?) {}
            override fun onEndOfSpeech() {}

            override fun onError(error: Int) {
                isWakeListening = false
                wakeErrorCount += 1
                updateWakeButtonUi()
                if (error == SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS) {
                    setWakeWordInternal(false, true)
                    return
                }
                val delay = if (error == SpeechRecognizer.ERROR_RECOGNIZER_BUSY || error == SpeechRecognizer.ERROR_AUDIO) {
                    min(3000L, 600L * wakeErrorCount)
                } else {
                    450L
                }
                scheduleWakeIfEnabled(delay)
            }

            override fun onResults(results: Bundle?) {
                isWakeListening = false
                wakeErrorCount = 0
                val spoken = results?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)?.firstOrNull()?.trim() ?: ""
                if (spoken.isEmpty()) {
                    updateWakeButtonUi()
                    scheduleWakeIfEnabled(450L)
                    return
                }
                handleWakeSpokenText(spoken)
            }

            override fun onPartialResults(partialResults: Bundle?) {
            }

            override fun onEvent(eventType: Int, params: Bundle?) {}
        })
        startRecognizerIntent(recognizer)
    }

    private fun handleWakeSpokenText(spoken: String) {
        val lower = spoken.lowercase().trim()
        if (Regex("^(?:stop\\s+listening|wake\\s+off|disable\\s+wake)[.!?]*$").matches(lower)) {
            setWakeWordInternal(false, true)
            return
        }
        val wakeRegex = Regex("^(?:hey\\s+|ok(?:ay)?\\s+)?(?:qadris|quadris|quadrus|kwadris|quadress)\\b[\\s,:-]*(.*)$", RegexOption.IGNORE_CASE)
        val wakeMatch = wakeRegex.find(spoken)
        if (wakeMatch != null) {
            val remainder = wakeMatch.groupValues[1].trim()
            if (remainder.isNotEmpty()) {
                awaitingWakeCommand = false
                updateWakeButtonUi()
                commandInput?.setText(remainder)
                submitCommandFromBar()
                return
            }
            awaitingWakeCommand = true
            updateWakeButtonUi()
            showStatus("Quadris listening — speak your command...", false)
            scheduleWakeIfEnabled(250L)
            return
        }
        if (awaitingWakeCommand) {
            awaitingWakeCommand = false
            updateWakeButtonUi()
            commandInput?.setText(spoken)
            submitCommandFromBar()
            return
        }
        updateWakeButtonUi()
        scheduleWakeIfEnabled(450L)
    }

    private fun scheduleWakeIfEnabled(delayMs: Long) {
        mainHandler.removeCallbacks(restartWakeRunnable)
        if (!appInForeground && wakeActive && !isManualListening && !taskRunning) {
            mainHandler.postDelayed(restartWakeRunnable, delayMs)
        }
    }

    private fun startRecognizerIntent(recognizer: SpeechRecognizer) {
        val mode = AndroidDeviceControl.getSpeechLanguage(this)
        val primaryLocale = when (mode.lowercase()) {
            "te-in", "te" -> "te-IN"
            "hi-in", "hi" -> "hi-IN"
            else -> "en-IN"
        }
        val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
            putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true)
            putExtra(RecognizerIntent.EXTRA_LANGUAGE, primaryLocale)
            putExtra(RecognizerIntent.EXTRA_LANGUAGE_PREFERENCE, primaryLocale)
            if (!mode.equals("auto", ignoreCase = true)) {
                putExtra(RecognizerIntent.EXTRA_ONLY_RETURN_LANGUAGE_PREFERENCE, true)
            }
            if (isManualListening) {
                putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_COMPLETE_SILENCE_LENGTH_MILLIS, 5000L)
                putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_POSSIBLY_COMPLETE_SILENCE_LENGTH_MILLIS, 5000L)
            }
            if (mode.equals("auto", ignoreCase = true) && Build.VERSION.SDK_INT >= Build.VERSION_CODES.UPSIDE_DOWN_CAKE) {
                putExtra(RecognizerIntent.EXTRA_ENABLE_LANGUAGE_DETECTION, true)
                putExtra(RecognizerIntent.EXTRA_ENABLE_LANGUAGE_SWITCH, RecognizerIntent.LANGUAGE_SWITCH_BALANCED)
                putStringArrayListExtra(
                    RecognizerIntent.EXTRA_LANGUAGE_SWITCH_ALLOWED_LANGUAGES,
                    arrayListOf("en-IN", "hi-IN", "te-IN")
                )
            }
        }
        try {
            recognizer.startListening(intent)
        } catch (_: Exception) {
            isManualListening = false
            isWakeListening = false
            updateWakeButtonUi()
            scheduleWakeIfEnabled(1000L)
        }
    }

    private fun stopRecognizer() {
        isManualListening = false
        isWakeListening = false
        try {
            speechRecognizer?.stopListening()
            speechRecognizer?.destroy()
        } catch (_: Exception) {
        }
        speechRecognizer = null
        updateWakeButtonUi()
    }

    private fun submitCommandFromBar() {
        val rawText = commandInput?.text?.toString()?.trim() ?: ""
        if (rawText.isEmpty()) return
        enableKeyboardFocus(false)
        toggleSettingsMenu(false)
        commandInput?.setText("")
        stopRecognizer()
        stopSpeaking()
        mainHandler.removeCallbacks(restartWakeRunnable)

        if (!AndroidDeviceControl.isDeviceUnlocked(this)) {
            showStatus("Unlock Quadris app first with your password.", true)
            scheduleWakeIfEnabled(800L)
            return
        }

        taskRunning = true
        cancelRequested = false
        goStopBtn?.text = "Stop"
        setBarHiddenForTask(true)

        workerExecutor.execute {
            try {
                executeCommand(rawText)
            } finally {
                taskRunning = false
                cancelRequested = false
                updateTaskProgress(1f, showCompleteFlash = true)
                mainHandler.postDelayed({
                    goStopBtn?.text = "Go"
                    collapsedProgressDrawable?.update(0f, false)
                    currentTaskProgress = 0f
                    setBarHiddenForTask(false)
                    val doneText = pendingCompletionMessage.ifEmpty { "Task completed." }
                    pendingCompletionMessage = ""
                    showStatus(doneText, false)
                    AndroidDeviceControl.showLocalNotification(this@QuadrisOverlayService, "Quadris", doneText)
                    scheduleWakeIfEnabled(900L)
                }, 650L)
            }
        }
    }

    private fun isRetryCommand(cleaned: String): Boolean {
        return Regex(
            "^(?:hey\\s+(?:quadris|qadris)\\s*[,:-]?\\s*)?(?:please\\s+|can\\s+you\\s+|bro\\s+)?" +
                "(?:do\\s+it\\s+again|try\\s+(?:it\\s+)?again|retry(?:\\s+(?:it|that|last\\s+task|the\\s+task))?|" +
                "run\\s+(?:it|that)\\s+again|repeat(?:\\s+(?:it|that|last\\s+command))?|once\\s+more|" +
                "malli\\s+cheyyi|phir\\s+se\\s+karo|dobara\\s+karo)(?:\\s+(?:please|bro))?[.!?]*$",
            RegexOption.IGNORE_CASE
        ).matches(cleaned.trim())
    }

    private fun resolvePreviousCommandGoal(): String? {
        if (lastCommandGoal.isNotBlank() && !isRetryCommand(lastCommandGoal)) {
            return lastCommandGoal
        }
        for (i in overlayChatHistory.length() - 1 downTo 0) {
            val item = overlayChatHistory.optJSONObject(i) ?: continue
            if (item.optString("role") != "user") continue
            val candidate = item.optString("content", "").trim()
            if (candidate.isNotEmpty() && !isRetryCommand(candidate)) {
                return candidate
            }
        }
        return null
    }

    private fun isDeviceTaskCommand(cleaned: String): Boolean {
        val lower = cleaned.trim().lowercase()
            .replace(Regex("^(?:(?:hey|ok(?:ay)?|hi)\\s+(?:quadris|qadris)|quadris|qadris|please|can\\s+you|could\\s+you|bro)\\b[\\s,:-]*"), "")
            .trim()
        if (lower.isEmpty()) return false
        return Regex(
            "^(?:please\\s+|can\\s+you\\s+|could\\s+you\\s+)?(?:" +
                "(?:open|launch|start|close|go\\s+to|visit|click|tap|press|type|scroll|swipe|move\\s+cursor)\\b|" +
                "(?:draft|write|compose)\\s+(?:an?\\s+)?(?:e?mail|mail|message|note|doc|document|file)\\b|" +
                "(?:create|make)\\s+(?:a\\s+)?(?:note|file|doc|document)\\b|" +
                "(?:play|listen\\s+to)\\s+.+?\\s+(?:on|in)\\s+(?:spotify|youtube)\\b|" +
                "(?:search\\s+(?:on|in)\\s+(?:chrome|google|youtube|spotify|amazon|github|wikipedia)\\b)|" +
                "(?:scan|check|list|show)\\s+(?:all\\s+)?(?:my\\s+)?(?:installed\\s+)?apps\\b" +
            ")",
            RegexOption.IGNORE_CASE
        ).containsMatchIn(lower)
    }

    private fun appendOverlayChatTurn(userMsg: String, assistantMsg: String) {
        overlayChatHistory.put(JSONObject().put("role", "user").put("content", userMsg))
        overlayChatHistory.put(JSONObject().put("role", "assistant").put("content", assistantMsg))
        while (overlayChatHistory.length() > 16) {
            overlayChatHistory.remove(0)
        }
        AndroidDeviceControl.appendSharedChatTurn(this, userMsg, assistantMsg)
    }

    private fun normalizeMultilingualCommand(rawText: String): String {
        var out = rawText.trim()
        if (out.isEmpty()) return ""
        val appPairs = listOf(
            "క్రోమ్" to "chrome", "గూగుల్ క్రోమ్" to "chrome", "యూట్యూబ్" to "youtube",
            "స్పాటిఫై" to "spotify", "జీమెయిల్" to "gmail", "మెయిల్" to "mail",
            "ఇమెయిల్" to "email", "వాట్సాప్" to "whatsapp", "నోట్‌ప్యాడ్" to "notepad",
            "నోట్ ప్యాడ్" to "notepad", "నోట్స్" to "notes", "నోట్" to "note",
            "కాలిక్యులేటర్" to "calculator", "పాట" to "song",
            "क्रोम" to "chrome", "गूगल क्रोम" to "chrome", "यूट्यूब" to "youtube",
            "स्पॉटिफाई" to "spotify", "स्पॉटीफाई" to "spotify", "जीमेल" to "gmail",
            "मेल" to "mail", "ईमेल" to "email", "व्हाट्सएप" to "whatsapp",
            "नोटपैड" to "notepad", "नोट्स" to "notes", "नोट" to "note",
            "कैलकुलेटर" to "calculator", "गाना" to "song"
        )
        val actPairs = listOf(
            "ఓపెన్ చేసి" to "open and", "తెరిచి" to "open and", "ఓపెన్ చేయ్" to "open",
            "ఓపెన్ చేయి" to "open", "ఓపెన్ చెయ్యి" to "open", "తెరువు" to "open",
            "సెర్చ్ చేయి" to "search", "సెర్చ్ చెయ్యి" to "search", "వెతుకు" to "search",
            "ప్లే చేయి" to "play", "ప్లే చెయ్యి" to "play", "రాయి" to "write",
            "खोलकर" to "open and", "खोलो और" to "open and", "खोलो" to "open",
            "खोलिए" to "open", "खोल दे" to "open", "ओपन करो" to "open",
            "सर्च करो" to "search", "ढूंढो" to "search", "चलाओ" to "play",
            "बजाओ" to "play", "प्ले करो" to "play", "लिखो" to "write",
            "बनाओ" to "create", "और" to "and"
        )
        out = out.replace("\u200c", "").replace("\u200d", "")
        for ((src, dst) in appPairs) out = out.replace(src, " $dst ")
        for ((src, dst) in actPairs) out = out.replace(src, " $dst ")
        out = out.replace(Regex("(?:లోన|లో|పై|में|पर)(?=\\s|$)"), " lo ").replace(Regex("\\s+"), " ").trim()
        val filler = Regex("^(?:hey\\s+(?:qadris|quadris)|qadris|quadris|bro|anna|bhai|yaar|mama|dost|please|plz|zara|konchem|ek\\s+bar)\\b[\\s,:-]*", RegexOption.IGNORE_CASE)
        while (out.isNotEmpty()) {
            val next = filler.replaceFirst(out, "").trim()
            if (next == out) break
            out = next
        }
        val noteM = Regex("^(?:(?:open\\s+)?(?:notepad|notes?(?:\\s+app)?)\\s+(?:lo|mein|pe|chesi|open\\s+chesi|kholo|and|aur)?\\s*)?(?:oka\\s+|ek\\s+)?note\\s+(?:rayi|likho|banao|create\\s+(?:cheyyi|karo)|save\\s+(?:cheyyi|karo))\\s*[:,-]?\\s*(.+)$", RegexOption.IGNORE_CASE).find(out)
        if (noteM != null && noteM.groupValues[1].trim().isNotEmpty()) {
            return "create a note: ${noteM.groupValues[1].trim()}"
        }
        val mailM = Regex("^(?:(?:open\\s+)?(?:gmail|mail|email)\\s+(?:lo|pe|mein|chesi|open\\s+chesi|kholo|khol\\s+ke|and|aur)?\\s*)?(?:(.+?)\\s+(?:ki|ko|ke\\s+liye)\\s+)?(?:e?mail|mail)\\s+(?:rayi|likho|bhejo|draft\\s+(?:cheyyi|karo)|pampu)(?:\\s+(?:about|regarding|saying|gurinchi|ke\\s+baare\\s+mein|:)\\s*(.+))?[.!?]*$", RegexOption.IGNORE_CASE).find(out)
        if (mailM != null && mailM.groupValues[2].trim().isNotEmpty()) {
            val rec = mailM.groupValues[1].trim()
            val toPart = if (rec.isNotEmpty()) " to $rec" else ""
            return "open gmail and draft a mail$toPart about ${mailM.groupValues[2].trim()}"
        }
        val sitePatterns = listOf(
            Regex("^(?:open\\s+|launch\\s+)?(youtube|spotify|google|chrome|github|wikipedia|amazon|reddit)\\s+(?:lo|lo\\s+nundi|mein|me|par|pe|madhye|lo\\s+poi|open\\s+chesi|open\\s+karke|khol\\s+ke|kholo\\s+aur)\\s+(.+?)\\s+(?:(search|play|find|listen|chalao|bajao|vetuku|pettu|chudu)(?:\\s+(?:cheyyi|cheyi|chey|karo|kro))?)[.!?]*$", RegexOption.IGNORE_CASE),
            Regex("^(?:open\\s+)?([a-z0-9.\\s]+?)\\s+(?:open\\s+)?(?:chesi|karke|kholo|open\\s+karo)\\s+(?:aur|and|tarvata|inkaa)?\\s*(.+?)\\s+(search|find|play|chalao|bajao|listen|chudu|pettu)\\s*(?:cheyyi|cheyi|chey|karo|kro)?[.!?]*$", RegexOption.IGNORE_CASE),
            Regex("^(?:open\\s+)?([a-z0-9.\\s]+?)\\s+(?:lo|mein|me|par|pe|and|aur|chesi|karke)\\s+(search|find|play|listen)\\s+(?:for\\s+)?(.+?)(?:\\s+(?:cheyyi|cheyi|chey|karo|kro|pettu|chudu))?[.!?]*$", RegexOption.IGNORE_CASE),
            Regex("^(?:(?:open|launch)\\s+)?(youtube|spotify|google|chrome|github|wikipedia|amazon|reddit)\\s+(?:(?:open|kholo)\\s+)?(?:aur|and|then)?\\s*(search|play|find|listen(?:\\s+to)?)\\s+(?:for\\s+)?(.+?)(?:\\s+(?:cheyyi|cheyi|chey|karo|kro|chalao|pettu))?[.!?]*$", RegexOption.IGNORE_CASE)
        )
        for ((idx, re) in sitePatterns.withIndex()) {
            val m = re.find(out) ?: continue
            val site = m.groupValues[1].trim()
            val q = (if (idx <= 1) m.groupValues[2] else m.groupValues[3]).trim()
            val rawVerb = (if (idx <= 1) m.groupValues[3] else m.groupValues[2]).trim()
            val verb = if (Regex("^(?:play|chalao|bajao|listen)", RegexOption.IGNORE_CASE).containsMatchIn(rawVerb)) "play" else "search"
            if (site.isNotEmpty() && q.isNotEmpty()) return "open $site and $verb $q"
        }
        val genSearch = Regex("^(.+?)\\s+(?:gurinchi|ke\\s+baare\\s+mein|ka\\s+meaning)?\\s*(?:google\\s+(?:lo|pe|mein)\\s+)?search\\s+(?:cheyyi|cheyi|chey|karo|kro)[.!?]*$", RegexOption.IGNORE_CASE).find(out)
        if (genSearch != null && genSearch.groupValues[1].trim().isNotEmpty()) return "google ${genSearch.groupValues[1].trim()}"
        val openTrail = Regex("^(.+?)\\s+(?:open(?:\\s+(?:cheyyi|cheyi|chey|chesi|karo|kardena|kar\\s+do|kiyo|kijiye))?|kholo|kholiye|khol\\s+do|teruvu|chalu\\s+karo)[.!?]*$", RegexOption.IGNORE_CASE).find(out)
        if (openTrail != null && openTrail.groupValues[1].trim().isNotEmpty()) {
            val tgt = openTrail.groupValues[1].trim().replace(Regex("\\s+(?:ni|nu|ko|app)$", RegexOption.IGNORE_CASE), "").trim()
            if (tgt.isNotEmpty()) return "open $tgt"
        }
        return out.replace(Regex("\\s+(?:cheyyi|cheyi|chey|karo|kro|please)$", RegexOption.IGNORE_CASE), "").trim().ifEmpty { out }
    }

    private fun executeCommand(rawText: String) {
        var cleaned = normalizeMultilingualCommand(rawText)
        if (isRetryCommand(cleaned)) {
            val prevGoal = resolvePreviousCommandGoal()
            if (prevGoal == null) {
                val msg = "No previous failed or recent command to repeat yet. Tell me what task to run."
                appendOverlayChatTurn(cleaned, msg)
                showStatus(msg, false)
                return
            }
            cleaned = prevGoal
        } else if (cleaned.isNotEmpty()) {
            lastCommandGoal = cleaned
        }
        val acc = QuadrisAccessibilityService.instance

        if (Regex("^(?:scan|list|check|show)\\s+(?:all\\s+)?(?:my\\s+)?(?:installed\\s+)?(?:apps|applications)[.!?]*$", RegexOption.IGNORE_CASE).matches(cleaned)) {
            val apps = AndroidDeviceControl.queryLauncherApps(this)
            val preview = apps.take(12).joinToString(", ") { it.first }
            val extra = if (apps.size > 12) " (+${apps.size - 12} more)" else ""
            showStatus("Total ${apps.size} installed apps: $preview$extra", false)
            return
        }

        val moveCursorMatch = Regex("^(?:move\\s+)?cursor\\s+(?:to\\s+)?(\\d+)\\s*[,\\s]\\s*(\\d+)[.!?]*$", RegexOption.IGNORE_CASE).find(cleaned)
        if (moveCursorMatch != null) {
            if (acc == null) {
                showStatus("Enable Quadris Cursor Accessibility first.", true)
                return
            }
            val x = moveCursorMatch.groupValues[1].toFloat()
            val y = moveCursorMatch.groupValues[2].toFloat()
            val (px, py) = acc.moveCursorOnly(x, y)
            showStatus("Moved cursor to ($px, $py).", true)
            return
        }

        val tapCoordMatch = Regex("^(?:tap|click)\\s+(?:at\\s+)?(\\d+)\\s*[,\\s]\\s*(\\d+)[.!?]*$", RegexOption.IGNORE_CASE).find(cleaned)
        if (tapCoordMatch != null) {
            if (acc == null) {
                showStatus("Enable Quadris Cursor Accessibility first.", true)
                return
            }
            val x = tapCoordMatch.groupValues[1].toFloat()
            val y = tapCoordMatch.groupValues[2].toFloat()
            val ok = acc.tapAt(x, y)
            showStatus(if (ok) "Tapped (${x.toInt()}, ${y.toInt()})." else "Tap cancelled.", true)
            return
        }

        if (Regex("^(?:go\\s+)?(back|home|recents|notifications|enter|search|return)[.!?]*$", RegexOption.IGNORE_CASE).matches(cleaned) ||
            Regex("^press\\s+(enter|search|go|return)[.!?]*$", RegexOption.IGNORE_CASE).matches(cleaned)
        ) {
            val key = Regex("(back|home|recents|notifications|enter|search|go|return)", RegexOption.IGNORE_CASE).find(cleaned)?.groupValues?.get(1) ?: ""
            if (acc == null) {
                showStatus("Enable Quadris Accessibility service for key actions.", true)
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
            var textVal = typeMatch.groupValues[1].trim()
            val submitMatch = Regex("^(.+?)\\s+(?:and\\s+)?(?:hit|press|click)\\s+(?:enter|search|go)[.!?]*$", RegexOption.IGNORE_CASE).find(textVal)
            val shouldSubmit = submitMatch != null
            if (submitMatch != null) {
                textVal = submitMatch.groupValues[1].trim()
            }
            if (AndroidDeviceControl.isSensitiveTextAction(textVal)) {
                if (!askConfirmationBlocking("Allow typing '$textVal'?")) {
                    showStatus("Cancelled typing.", true)
                    return
                }
            }
            val res = acc.typeText(textVal, "", shouldSubmit)
            showStatus(res.optString("message", res.optString("error", "Done.")), true)
            return
        }

        val spotifyMatch = Regex("^(?:(?:open|launch)\\s+spotify\\s+(?:and|then)\\s+(?:play|search(?:\\s+for)?|listen\\s+to)|(?:play|listen\\s+to)\\s+(?:on\\s+)?spotify\\s*(?:for)?)\\s+(.+?)[.!?]*$", RegexOption.IGNORE_CASE).find(cleaned)
            ?: Regex("^(?:play|listen\\s+to)\\s+(.+?)\\s+(?:on|in)\\s+spotify[.!?]*$", RegexOption.IGNORE_CASE).find(cleaned)
        if (spotifyMatch != null) {
            val serverUrl = AndroidDeviceControl.getSavedServerUrl(this)
            if (serverUrl.isNotEmpty() && acc != null) {
                val finalOutcome = runCloudMultiStepControl(serverUrl, cleaned)
                appendOverlayChatTurn(cleaned, finalOutcome)
                return
            }
            val opened = AndroidDeviceControl.openInstalledApp(this, "Spotify")
            showStatus(opened.optString("message", opened.optString("error", "Could not open Spotify with cursor.")), false)
            return
        }

        val ytMatch = Regex("^(?:(?:open|launch)\\s+youtube\\s+(?:and|then)\\s+(?:play|search(?:\\s+for)?)|(?:play|search)\\s+(?:on\\s+)?youtube\\s*(?:for)?)\\s+(.+?)[.!?]*$", RegexOption.IGNORE_CASE).find(cleaned)
            ?: Regex("^(?:play|search(?:\\s+for)?)\\s+(.+?)\\s+(?:on|in)\\s+youtube[.!?]*$", RegexOption.IGNORE_CASE).find(cleaned)
        if (ytMatch != null) {
            val serverUrl = AndroidDeviceControl.getSavedServerUrl(this)
            if (serverUrl.isNotEmpty() && acc != null) {
                val finalOutcome = runCloudMultiStepControl(serverUrl, cleaned)
                appendOverlayChatTurn(cleaned, finalOutcome)
                return
            }
            val opened = AndroidDeviceControl.openInstalledApp(this, "YouTube")
            finishAndRecord(cleaned, opened.optString("message", opened.optString("error", "Could not open YouTube with cursor.")))
            return
        }

        val draftMatch = Regex(
            "^(?:(?:open|launch)\\s+(?:gmail|mail|email)\\s+(?:and\\s+)?)?(?:draft|write|compose)\\s+(?:an?\\s+)?(?:e?mail|mail|message)(?:\\s+to\\s+(.+?))?\\s+(saying|about|regarding|that|with\\s+(?:body|text)|:)\\s*(.+)$",
            RegexOption.IGNORE_CASE
        ).find(cleaned)
        if (draftMatch != null) {
            val rawTo = draftMatch.groupValues[1].trim().trimEnd('.', ',')
            val sep = draftMatch.groupValues[2].trim().lowercase()
            var rawBody = draftMatch.groupValues[3].trim()
            val isExplicitLiteralBody = sep == "saying" || sep == ":" || sep.startsWith("with ")
            if (isExplicitLiteralBody && rawBody.isNotEmpty()) {
                val emailTo = if (Regex("^[^\\s,;]+@[^\\s,;]+$").matches(rawTo)) rawTo else ""
                val res = AndroidDeviceControl.draftEmailIntent(this, emailTo, "Draft", rawBody)
                finishAndRecord(cleaned, if (res.optBoolean("ok")) "Opened Gmail compose draft." else res.optString("error"))
                return
            }
        }

        val noteMatch = Regex(
            "^(?:(?:open|launch)\\s+(?:notepad|notes?(?:\\s+app)?)\\s+(?:and\\s+)?)?(?:create|make|write)\\s+(?:a\\s+)?note\\s*[:-]?\\s*(.+)$",
            RegexOption.IGNORE_CASE
        ).find(cleaned)
        if (noteMatch != null) {
            var noteContent = noteMatch.groupValues[1].trim()
            if (noteContent.isNotEmpty()) {
                var noteTitle = "Quadris Note"
                val titled = Regex("^([^:]{2,50}):\\s*(.+)$").find(noteContent)
                if (titled != null) {
                    noteTitle = titled.groupValues[1].trim()
                    noteContent = titled.groupValues[2].trim()
                }
                val res = AndroidDeviceControl.createNoteIntent(this, noteTitle, noteContent)
                finishAndRecord(cleaned, res.optString("message", res.optString("error", "Done.")))
                return
            }
        }

        val directOpen = Regex("^(?:open|launch|start)(?:\\s+up)?\\s+(.+?)[.!?]*$", RegexOption.IGNORE_CASE).find(cleaned)
        if (directOpen != null && !Regex("\\s+(?:and|then)\\s+", RegexOption.IGNORE_CASE).containsMatchIn(cleaned)) {
            val target = directOpen.groupValues[1].trim()
            val opened = AndroidDeviceControl.openInstalledApp(this, target)
            val openMsg = if (opened.optBoolean("ok")) {
                opened.optString("message")
            } else {
                opened.optString("error", "No installed app matched '$target'.")
            }
            finishAndRecord(cleaned, openMsg)
            return
        }

        val lastAssistantMsg = if (overlayChatHistory.length() > 0) {
            val lastObj = overlayChatHistory.optJSONObject(overlayChatHistory.length() - 1)
            if (lastObj?.optString("role") == "assistant") lastObj.optString("content", "") else ""
        } else {
            ""
        }
        val lastAssistantTrimmed = lastAssistantMsg.trim()
        val answeringClarifyingQuestion = lastAssistantTrimmed.lowercase().contains("please share a few quick details:") ||
            lastAssistantTrimmed.endsWith("?") ||
            (lastAssistantTrimmed.lines().lastOrNull()?.contains("?") == true)
        val isAboutEmailDraft = draftMatch != null
        val serverUrl = AndroidDeviceControl.getSavedServerUrl(this)
        if (answeringClarifyingQuestion || isAboutEmailDraft || !isDeviceTaskCommand(cleaned)) {
            val offlineGreeting = AndroidDeviceControl.offlineChatReply(cleaned)
            if (serverUrl.isEmpty()) {
                if (offlineGreeting != null) {
                    appendOverlayChatTurn(cleaned, offlineGreeting)
                    showStatus(offlineGreeting, false)
                } else {
                    showStatus("Set your Vercel URL in Quadris Settings to chat with Cloud AI.", false)
                }
                return
            }
            val memoryFacts = AndroidDeviceControl.getMemoryFactsJson(this)
            var screenContextPayload: JSONObject? = null
            if (isScreenQuestion(cleaned)) {
                if (acc == null) {
                    val needAccMsg = "Enable Quadris Cursor Accessibility in Settings so I can see your screen."
                    appendOverlayChatTurn(cleaned, needAccMsg)
                    showStatus(needAccMsg, false)
                    return
                }
                val captured = acc.captureScreenContextJson()
                if (!captured.optBoolean("hasPassword", false)) {
                    val snapB64 = acc.takeScreenshotBase64()
                    if (!snapB64.isNullOrEmpty()) {
                        captured.put("screenshot_base64", snapB64)
                        captured.put("screenshot_mime", "image/jpeg")
                    }
                }
                screenContextPayload = captured
                showStatus("Looking at screen...", false)
            }
            val chatRes = AndroidDeviceControl.callVercelChat(
                serverUrl,
                cleaned,
                overlayChatHistory,
                memoryFacts,
                screenContextPayload
            )
            if (chatRes.optBoolean("ok", false)) {
                AndroidDeviceControl.mergeMemoryFacts(this, chatRes.optJSONArray("learned_facts"))
                val replyText = chatRes.optString("reply", "").trim().ifEmpty { offlineGreeting ?: "Done." }
                val actionUrls = chatRes.optJSONArray("action_urls")
                if (actionUrls != null) {
                    for (i in 0 until actionUrls.length()) {
                        val candidateUrl = actionUrls.optString(i, "").trim()
                        if (candidateUrl.isEmpty()) continue
                        val lowerUrl = candidateUrl.lowercase()
                        if (lowerUrl.startsWith("https://mail.google.com/mail/")) {
                            val parsedUri = Uri.parse(candidateUrl)
                            val mailTo = parsedUri.getQueryParameter("to") ?: ""
                            val mailSu = parsedUri.getQueryParameter("su") ?: "Draft"
                            val mailBody = parsedUri.getQueryParameter("body") ?: ""
                            AndroidDeviceControl.draftEmailIntent(this, mailTo, mailSu, mailBody)
                            continue
                        }
                        val isBrowserUrl = lowerUrl.startsWith("http://") || lowerUrl.startsWith("https://")
                        if (isBrowserUrl && !isExplicitBrowserRequest(cleaned)) {
                            if (!askConfirmationBlocking("Allow opening browser for $candidateUrl?")) {
                                continue
                            }
                        }
                        AndroidDeviceControl.openExternalUrl(this, candidateUrl)
                    }
                }
                appendOverlayChatTurn(cleaned, replyText)
                showStatus(replyText, false)
            } else if (offlineGreeting != null) {
                appendOverlayChatTurn(cleaned, offlineGreeting)
                showStatus(offlineGreeting, false)
            } else {
                showStatus(chatRes.optString("error", "Could not reach Quadris Cloud."), false)
            }
            return
        }

        if (serverUrl.isEmpty()) {
            val noUrlMsg = "Set your Vercel URL in Quadris Settings for multi-step AI control."
            appendOverlayChatTurn(cleaned, noUrlMsg)
            showStatus(noUrlMsg, false)
            return
        }

        val finalOutcome = runCloudMultiStepControl(serverUrl, cleaned)
        appendOverlayChatTurn(cleaned, finalOutcome)
    }

    private fun isScreenQuestion(rawText: String): Boolean {
        val cleaned = rawText.trim()
        val pattern = Regex(
            "^(?:(?:hey|ok(?:ay)?|hi)\\s+(?:quadris|qadris)[,:\\s]*)?" +
                "(?:(?:can|could|do|will)\\s+(?:you|u)\\s+|please\\s+|bro\\s+)?" +
                "(?:" +
                "(?:see|look\\s+at|read|describe|check|analyze|analyse|inspect|view|watch|scan|explain|summarize|summarise)\\s+(?:my|the|this)\\s+screen" +
                "|tell\\s+me\\s+what(?:'s|\\s+is)\\s+on\\s+(?:my|the|this)\\s+screen" +
                "|what(?:'s|\\s+is)\\s+(?:on|visible\\s+on|open\\s+on|shown\\s+on)\\s+(?:my|the|this)\\s+screen" +
                "|what\\s+am\\s+i\\s+looking\\s+at" +
                "|what\\s+app\\s+is\\s+(?:open|on\\s+my\\s+screen|running)" +
                "|(?:naa|na)\\s+screen\\s+(?:chudu|chuudu|lo\\s+em\\s+undi)" +
                "|screen\\s+(?:lo|me|mein|par)\\s+(?:em\\s+undi|kya\\s+hai)" +
                "|(?:mera|meri)\\s+screen\\s+(?:dekho|dekh|batao|padho)" +
                ")" +
                "(?:\\s+in\\s+(?:telugu|hindi|english|tenglish|hinglish))?(?:\\s+(?:please|bro))?[.!?]*$",
            RegexOption.IGNORE_CASE
        )
        return pattern.matches(cleaned)
    }

    private fun isExplicitBrowserRequest(rawText: String): Boolean {
        val pattern = Regex(
            "\\b(?:browser|website|web\\s*page|webpage|site|url|http|https|www|web\\s+search|google\\s+search|search\\s+google|search\\s+online|search\\s+the\\s+web)\\b|\\.(?:com|org|net|in|io|edu|gov)\\b",
            RegexOption.IGNORE_CASE
        )
        return pattern.containsMatchIn(rawText)
    }

    private fun isActionTargetExplicitlyAllowed(goalLower: String, action: String, args: JSONObject): Boolean {
        if (action == "open_mobile_app") {
            val name = args.optString("name", "").trim().lowercase()
            return name.isNotEmpty() && goalLower.contains(name)
        }
        if (action == "open_website") {
            if (!isExplicitBrowserRequest(goalLower)) {
                return false
            }
            val url = args.optString("url", "").trim().lowercase()
            return url.isNotEmpty() && (goalLower.contains(url) || Regex("[a-z0-9]{3,}").findAll(url).any { m ->
                m.value !in setOf("http", "https", "www", "com", "org", "net", "open", "app") && goalLower.contains(m.value)
            })
        }
        return true
    }

    private fun computeScreenSignature(screenState: JSONObject): String {
        val pkg = screenState.optString("packageName", "")
        val elements = screenState.optJSONArray("elements") ?: JSONArray()
        val sampleCount = minOf(24, elements.length())
        val sb = StringBuilder(pkg).append('#').append(elements.length())
        for (i in 0 until sampleCount) {
            val el = elements.optJSONObject(i) ?: continue
            sb.append('|')
                .append(el.optString("text", "").take(24))
                .append(':')
                .append(el.optString("desc", "").take(24))
                .append('@')
                .append(el.optInt("cx", 0))
                .append(',')
                .append(el.optInt("cy", 0))
        }
        return "$pkg:${elements.length()}:${sb.toString().hashCode()}"
    }

    private fun runCloudMultiStepControl(serverUrl: String, goal: String): String {
        val acc = QuadrisAccessibilityService.instance
        val appNames = AndroidDeviceControl.queryLauncherApps(this).map { it.first }
        val stepHistory = JSONArray()
        val goalLower = goal.lowercase()
        var consecutiveNoChange = 0
        var lastActionKey = ""

        for (stepIdx in 1..MAX_AGENT_STEPS) {
            if (cancelRequested) {
                showStatus("Stopped by user.", false)
                return "Stopped by user."
            }
            val progressFrac = (0.14f + (stepIdx.toFloat() / (MAX_AGENT_STEPS + 1).toFloat()) * 0.78f).coerceAtMost(0.92f)
            updateTaskProgress(progressFrac)
            val screenState = acc?.captureScreenContextJson() ?: JSONObject()
                .put("packageName", "")
                .put("screenWidth", resources.displayMetrics.widthPixels)
                .put("screenHeight", resources.displayMetrics.heightPixels)
                .put("hasPassword", false)
                .put("elements", JSONArray())

            val beforeSig = computeScreenSignature(screenState)
            val elemCount = screenState.optJSONArray("elements")?.length() ?: 0
            val pkgLower = screenState.optString("packageName", "").lowercase()
            val lastStepObj = if (stepHistory.length() > 0) stepHistory.optJSONObject(stepHistory.length() - 1) else null
            val prevFailed = lastStepObj != null && !lastStepObj.optBoolean("ok", true)
            val prevNoChange = lastStepObj != null && !lastStepObj.optBoolean("screen_changed", true)
            val canvasApp = Regex("docs|editors|pdf|word|office|reader|viewer|paint|canva").containsMatchIn(pkgLower)
            if (acc != null && !screenState.optBoolean("hasPassword", false) && (elemCount < 8 || canvasApp || prevFailed || prevNoChange)) {
                val snapB64 = acc.takeScreenshotBase64()
                if (!snapB64.isNullOrEmpty()) {
                    screenState.put("screenshot_base64", snapB64)
                    screenState.put("screenshot_mime", "image/jpeg")
                }
            }

            showStatus("Working...", false)
            val savedMemory = AndroidDeviceControl.getMemoryFactsJson(this)
            val decision = AndroidDeviceControl.callVercelMobileStep(
                serverUrl,
                goal,
                screenState,
                appNames,
                stepHistory,
                savedMemory
            )
            if (!decision.optBoolean("ok", false)) {
                val errMsg = decision.optString("error", "Cloud control error.")
                if (consecutiveNoChange < 2 && (errMsg.contains("more time", true) || errMsg.contains("timed out", true) || errMsg.contains("Network error", true))) {
                    consecutiveNoChange += 1
                    try {
                        Thread.sleep(700L)
                    } catch (_: InterruptedException) {
                        return "Interrupted."
                    }
                    continue
                }
                showStatus(errMsg, false)
                return errMsg
            }

            val action = decision.optString("action", "finish_task")
            val args = decision.optJSONObject("arguments") ?: JSONObject()
            val reply = decision.optString("reply", "")
            val needsConfirm = decision.optBoolean("needs_confirmation", false)

            if (action == "finish_task" || action.isEmpty()) {
                val doneMsg = reply.ifEmpty { "Done." }
                showStatus(doneMsg, false)
                return doneMsg
            }

            val summaryText = "$action: $args"
            val explicitOk = isActionTargetExplicitlyAllowed(goalLower, action, args)
            val sensitiveDetected = needsConfirm ||
                !explicitOk ||
                AndroidDeviceControl.isSensitiveTextAction(args.optString("label", "")) ||
                AndroidDeviceControl.isSensitiveTextAction(args.optString("text", ""))
            if (sensitiveDetected) {
                val promptTarget = args.optString("label", args.optString("name", args.optString("text", args.optString("url", "action"))))
                if (!askConfirmationBlocking("Permission required for $action ($promptTarget)?")) {
                    showStatus("Cancelled unapproved action.", true)
                    return "Cancelled unapproved action."
                }
            }

            val stepOk: Boolean
            val stepMsg: String
            when (action) {
                "draft_email" -> {
                    val res = AndroidDeviceControl.draftEmailIntent(
                        this,
                        args.optString("to", ""),
                        args.optString("subject", "Draft"),
                        args.optString("body", "")
                    )
                    stepOk = res.optBoolean("ok", false)
                    stepMsg = res.optString("message", res.optString("error", ""))
                }
                "create_note" -> {
                    val res = AndroidDeviceControl.createNoteIntent(
                        this,
                        args.optString("title", "Quadris Note"),
                        args.optString("content", "")
                    )
                    stepOk = res.optBoolean("ok", false)
                    stepMsg = res.optString("message", res.optString("error", ""))
                }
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
                        val accMsg = "Enable Quadris Accessibility service for UI clicks."
                        showStatus(accMsg, true)
                        return accMsg
                    }
                    val res = acc.clickText(args.optString("label", ""))
                    stepOk = res.optBoolean("ok", false)
                    stepMsg = res.optString("message", res.optString("error", ""))
                }
                "tap_at" -> {
                    if (acc == null) {
                        val accMsg = "Enable Quadris Accessibility service for cursor taps."
                        showStatus(accMsg, true)
                        return accMsg
                    }
                    stepOk = acc.tapAt(args.optDouble("x", 0.0).toFloat(), args.optDouble("y", 0.0).toFloat())
                    stepMsg = if (stepOk) "Tapped (${args.optInt("x")}, ${args.optInt("y")})." else "Tap failed."
                }
                "double_tap" -> {
                    if (acc == null) {
                        val accMsg = "Enable Quadris Accessibility service for double taps."
                        showStatus(accMsg, true)
                        return accMsg
                    }
                    val x = args.optDouble("x", 0.0).toFloat()
                    val y = args.optDouble("y", 0.0).toFloat()
                    stepOk = acc.doubleTapAt(x, y)
                    stepMsg = if (stepOk) "Double-tapped (${args.optInt("x")}, ${args.optInt("y")})." else "Double tap failed."
                }
                "long_press" -> {
                    if (acc == null) {
                        val accMsg = "Enable Quadris Accessibility service for long press."
                        showStatus(accMsg, true)
                        return accMsg
                    }
                    val x = args.optDouble("x", 0.0).toFloat()
                    val y = args.optDouble("y", 0.0).toFloat()
                    val dur = args.optLong("duration_ms", 650L)
                    stepOk = acc.longPressAt(x, y, dur)
                    stepMsg = if (stepOk) "Long-pressed (${args.optInt("x")}, ${args.optInt("y")})." else "Long press failed."
                }
                "drag_path" -> {
                    if (acc == null) {
                        val accMsg = "Enable Quadris Accessibility service for drag gestures."
                        showStatus(accMsg, true)
                        return accMsg
                    }
                    val sx = args.optDouble("start_x", 0.0).toFloat()
                    val sy = args.optDouble("start_y", 0.0).toFloat()
                    val ex = args.optDouble("end_x", 0.0).toFloat()
                    val ey = args.optDouble("end_y", 0.0).toFloat()
                    val dur = args.optLong("duration_ms", 450L)
                    stepOk = acc.dragPath(sx, sy, ex, ey, dur)
                    stepMsg = if (stepOk) "Dragged (${args.optInt("start_x")}, ${args.optInt("start_y")}) to (${args.optInt("end_x")}, ${args.optInt("end_y")})." else "Drag failed."
                }
                "draw_strokes" -> {
                    if (acc == null) {
                        val accMsg = "Enable Quadris Accessibility service to draw strokes."
                        showStatus(accMsg, true)
                        return accMsg
                    }
                    val strokes = args.optJSONArray("strokes") ?: JSONArray()
                    val res = acc.drawStrokes(strokes)
                    stepOk = res.optBoolean("ok", false)
                    stepMsg = res.optString("message", res.optString("error", ""))
                }
                "type_text" -> {
                    if (acc == null) {
                        val accMsg = "Enable Quadris Accessibility service to type text."
                        showStatus(accMsg, true)
                        return accMsg
                    }
                    val res = acc.typeText(
                        args.optString("text", ""),
                        args.optString("field_hint", ""),
                        args.optBoolean("submit", false)
                    )
                    stepOk = res.optBoolean("ok", false)
                    stepMsg = res.optString("message", res.optString("error", ""))
                }
                "swipe" -> {
                    if (acc == null) {
                        val accMsg = "Enable Quadris Accessibility service to swipe."
                        showStatus(accMsg, true)
                        return accMsg
                    }
                    stepOk = acc.swipeDirection(args.optString("direction", "up"))
                    stepMsg = if (stepOk) "Swiped ${args.optString("direction")}." else "Swipe failed."
                }
                "press_key" -> {
                    if (acc == null) {
                        val accMsg = "Enable Quadris Accessibility service for navigation keys."
                        showStatus(accMsg, true)
                        return accMsg
                    }
                    stepOk = acc.performSystemAction(args.optString("key", "back"))
                    stepMsg = if (stepOk) "Pressed ${args.optString("key")}." else "Key action failed."
                }
                else -> {
                    val blkMsg = "Blocked unsupported mobile action '$action'."
                    showStatus(blkMsg, true)
                    return blkMsg
                }
            }

            showStatus(stepMsg.ifEmpty { "Working..." }, false)
            try {
                Thread.sleep(900L)
            } catch (_: InterruptedException) {
                return "Interrupted."
            }

            val screenChanged = if (acc != null && action !in setOf("draft_email", "create_note")) {
                val afterState = acc.captureScreenContextJson()
                computeScreenSignature(afterState) != beforeSig
            } else {
                stepOk
            }
            if (!screenChanged || !stepOk) {
                consecutiveNoChange += 1
            } else {
                consecutiveNoChange = 0
            }
            val repeatedSameAction = summaryText == lastActionKey
            lastActionKey = summaryText

            val verifyNote = when {
                consecutiveNoChange >= 3 -> "$stepMsg (Screen stayed unchanged $consecutiveNoChange times. Try a different approach, swipe/scroll, press back, use screenshot coordinates, or finish safely.)"
                !screenChanged && repeatedSameAction -> "$stepMsg (Repeated action did not change the screen. Do not repeat it; try a different element or action.)"
                !screenChanged -> "$stepMsg (No screen change detected after this action.)"
                else -> stepMsg
            }

            stepHistory.put(
                JSONObject()
                    .put("step", stepIdx)
                    .put("action", summaryText)
                    .put("ok", stepOk)
                    .put("screen_changed", screenChanged)
                    .put("consecutive_no_change", consecutiveNoChange)
                    .put("result", verifyNote)
            )
            if (consecutiveNoChange >= 4) {
                val stuckMsg = "Stopped safely because the screen stopped changing after $consecutiveNoChange attempts."
                showStatus(stuckMsg, false)
                return stuckMsg
            }
        }
        val limitMsg = "Reached $MAX_AGENT_STEPS-step limit."
        showStatus(limitMsg, false)
        return limitMsg
    }
}
