package com.quadris.app

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.GestureDescription
import android.animation.Animator
import android.animation.AnimatorListenerAdapter
import android.animation.ValueAnimator
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Color
import android.graphics.Path
import android.graphics.PixelFormat
import android.graphics.Rect
import android.graphics.drawable.GradientDrawable
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.util.Base64
import android.util.DisplayMetrics
import android.view.Display
import android.view.Gravity
import android.view.View
import android.view.WindowManager
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityNodeInfo
import android.view.accessibility.AccessibilityWindowInfo
import android.view.animation.DecelerateInterpolator
import android.widget.FrameLayout
import org.json.JSONArray
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt

class QuadrisAccessibilityService : AccessibilityService() {

    companion object {
        @Volatile
        var instance: QuadrisAccessibilityService? = null
            private set

        fun isReady(): Boolean = instance != null
    }

    private val mainHandler = Handler(Looper.getMainLooper())
    private var windowManager: WindowManager? = null
    private var cursorView: FrameLayout? = null
    private var cursorCoreDot: View? = null
    private var cursorParams: WindowManager.LayoutParams? = null
    private var activeAnimator: ValueAnimator? = null
    private var currentCursorX = 360f
    private var currentCursorY = 720f
    private val hideCursorRunnable = Runnable {
        cursorView?.animate()?.alpha(0f)?.setDuration(260L)?.start()
    }

    override fun onServiceConnected() {
        super.onServiceConnected()
        instance = this
        mainHandler.post { setupCursorOverlay() }
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
    }

    override fun onInterrupt() {
    }

    override fun onDestroy() {
        super.onDestroy()
        if (instance === this) {
            instance = null
        }
        mainHandler.post { removeCursorOverlay() }
    }

    private fun dp(value: Int): Int {
        return max(1, (value * resources.displayMetrics.density).roundToInt())
    }

    private fun getRealScreenSize(): Pair<Int, Int> {
        val wm = (windowManager ?: getSystemService(WINDOW_SERVICE) as? WindowManager)
        if (wm != null) {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                val bounds = wm.maximumWindowMetrics.bounds
                if (bounds.width() > 0 && bounds.height() > 0) {
                    return Pair(bounds.width(), bounds.height())
                }
            }
            val dm = DisplayMetrics()
            @Suppress("DEPRECATION")
            wm.defaultDisplay?.getRealMetrics(dm)
            if (dm.widthPixels > 0 && dm.heightPixels > 0) {
                return Pair(dm.widthPixels, dm.heightPixels)
            }
        }
        val fallback = resources.displayMetrics
        return Pair(max(1, fallback.widthPixels), max(1, fallback.heightPixels))
    }

    private fun setupCursorOverlay() {
        if (cursorView != null) return
        val wm = getSystemService(WINDOW_SERVICE) as? WindowManager ?: return
        windowManager = wm
        val outerSize = dp(28)
        val innerSize = dp(8)

        val ring = FrameLayout(this).apply {
            background = GradientDrawable().apply {
                shape = GradientDrawable.OVAL
                setColor(Color.parseColor("#38FFFFFF"))
                setStroke(dp(2), Color.parseColor("#111214"))
            }
            alpha = 0f
        }
        val coreDot = View(this).apply {
            background = GradientDrawable().apply {
                shape = GradientDrawable.OVAL
                setColor(Color.WHITE)
                setStroke(dp(2), Color.parseColor("#111214"))
            }
        }
        ring.addView(
            coreDot,
            FrameLayout.LayoutParams(innerSize, innerSize, Gravity.CENTER)
        )

        val params = WindowManager.LayoutParams(
            outerSize,
            outerSize,
            WindowManager.LayoutParams.TYPE_ACCESSIBILITY_OVERLAY,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or
                WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE or
                WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN or
                WindowManager.LayoutParams.FLAG_LAYOUT_NO_LIMITS,
            PixelFormat.TRANSLUCENT
        ).apply {
            gravity = Gravity.TOP or Gravity.START
            x = currentCursorX.roundToInt() - outerSize / 2
            y = currentCursorY.roundToInt() - outerSize / 2
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
                layoutInDisplayCutoutMode =
                    WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES
            }
        }
        try {
            wm.addView(ring, params)
            cursorView = ring
            cursorCoreDot = coreDot
            cursorParams = params
        } catch (_: Exception) {
            cursorView = null
            cursorCoreDot = null
            cursorParams = null
        }
    }

    private fun removeCursorOverlay() {
        mainHandler.removeCallbacks(hideCursorRunnable)
        activeAnimator?.cancel()
        activeAnimator = null
        val view = cursorView ?: return
        try {
            windowManager?.removeView(view)
        } catch (_: Exception) {
        }
        cursorView = null
        cursorCoreDot = null
        cursorParams = null
    }

    private fun moveCursorSmooth(
        targetX: Float,
        targetY: Float,
        durationMs: Long,
        tapPulse: Boolean,
        onArrived: (() -> Unit)? = null
    ) {
        mainHandler.post {
            setupCursorOverlay()
            val view = cursorView
            val params = cursorParams
            val wm = windowManager
            if (view == null || params == null || wm == null) {
                onArrived?.invoke()
                return@post
            }
            mainHandler.removeCallbacks(hideCursorRunnable)
            activeAnimator?.cancel()
            view.animate().cancel()
            view.alpha = 1f
            view.scaleX = 1f
            view.scaleY = 1f

            val startX = currentCursorX
            val startY = currentCursorY
            val halfW = params.width / 2
            val halfH = params.height / 2

            val anim = ValueAnimator.ofFloat(0f, 1f).apply {
                duration = durationMs
                interpolator = DecelerateInterpolator(1.6f)
                addUpdateListener { animator ->
                    val frac = animator.animatedFraction
                    val curX = startX + (targetX - startX) * frac
                    val curY = startY + (targetY - startY) * frac
                    currentCursorX = curX
                    currentCursorY = curY
                    params.x = curX.roundToInt() - halfW
                    params.y = curY.roundToInt() - halfH
                    try {
                        wm.updateViewLayout(view, params)
                    } catch (_: Exception) {
                    }
                }
                addListener(object : AnimatorListenerAdapter() {
                    private var handled = false

                    override fun onAnimationEnd(animation: Animator) {
                        if (handled) return
                        handled = true
                        currentCursorX = targetX
                        currentCursorY = targetY
                        params.x = targetX.roundToInt() - halfW
                        params.y = targetY.roundToInt() - halfH
                        try {
                            wm.updateViewLayout(view, params)
                        } catch (_: Exception) {
                        }
                        if (tapPulse) {
                            view.animate().scaleX(0.76f).scaleY(0.76f).setDuration(90L).withEndAction {
                                view.animate().scaleX(1f).scaleY(1f).setDuration(110L).start()
                            }.start()
                        }
                        onArrived?.invoke()
                    }
                })
            }
            activeAnimator = anim
            anim.start()
            mainHandler.postDelayed(hideCursorRunnable, durationMs + 1400L)
        }
    }

    fun moveCursorOnly(rawX: Float, rawY: Float): Pair<Int, Int> {
        val (screenW, screenH) = getRealScreenSize()
        val clampedX = max(1f, min(screenW - 1f, rawX))
        val clampedY = max(1f, min(screenH - 1f, rawY))
        val latch = CountDownLatch(1)
        moveCursorSmooth(clampedX, clampedY, 240L, false) {
            latch.countDown()
        }
        try {
            latch.await(1, TimeUnit.SECONDS)
        } catch (_: InterruptedException) {
        }
        return Pair(clampedX.roundToInt(), clampedY.roundToInt())
    }

    fun hasVisiblePasswordField(node: AccessibilityNodeInfo? = rootInActiveWindow): Boolean {
        if (node == null) return false
        val queue = ArrayDeque<AccessibilityNodeInfo>()
        queue.add(node)
        var checked = 0
        while (queue.isNotEmpty() && checked < 200) {
            val cur = queue.removeFirst()
            checked += 1
            if (cur.isVisibleToUser && cur.isPassword) {
                return true
            }
            for (i in 0 until cur.childCount) {
                cur.getChild(i)?.let { queue.add(it) }
            }
        }
        return false
    }

    private fun getTargetApplicationRoot(): AccessibilityNodeInfo? {
        try {
            val allWindows = windows
            if (!allWindows.isNullOrEmpty()) {
                for (win in allWindows) {
                    if (win.type != AccessibilityWindowInfo.TYPE_APPLICATION) continue
                    val root = win.root ?: continue
                    val pkg = root.packageName?.toString() ?: ""
                    if (pkg.isNotEmpty() && pkg != packageName) {
                        return root
                    }
                }
            }
        } catch (_: Exception) {
        }
        return rootInActiveWindow
    }

    fun takeScreenshotBase64(maxWidth: Int = 720, jpegQuality: Int = 55): String? {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.R) return null
        if (hasVisiblePasswordField(getTargetApplicationRoot()) || hasVisiblePasswordField(rootInActiveWindow)) return null
        val latch = CountDownLatch(1)
        var encodedResult: String? = null
        try {
            takeScreenshot(
                Display.DEFAULT_DISPLAY,
                mainExecutor,
                object : TakeScreenshotCallback {
                    override fun onSuccess(screenshot: ScreenshotResult) {
                        var hwBitmap: Bitmap? = null
                        var swBitmap: Bitmap? = null
                        var scaled: Bitmap? = null
                        try {
                            val wrapped = Bitmap.wrapHardwareBuffer(screenshot.hardwareBuffer, screenshot.colorSpace)
                            hwBitmap = wrapped
                            if (wrapped != null) {
                                val copied = wrapped.copy(Bitmap.Config.ARGB_8888, false)
                                swBitmap = copied
                                if (copied != null) {
                                    val targetW = min(maxWidth, max(1, copied.width))
                                    val targetH = max(1, ((copied.height.toFloat() / max(1, copied.width).toFloat()) * targetW).roundToInt())
                                    val outBmp = if (targetW < copied.width) {
                                        Bitmap.createScaledBitmap(copied, targetW, targetH, true)
                                    } else {
                                        copied
                                    }
                                    scaled = outBmp
                                    val out = ByteArrayOutputStream()
                                    outBmp.compress(Bitmap.CompressFormat.JPEG, jpegQuality.coerceIn(30, 80), out)
                                    val b64 = Base64.encodeToString(out.toByteArray(), Base64.NO_WRAP)
                                    if (b64.length <= 280_000) {
                                        encodedResult = b64
                                    }
                                }
                            }
                        } catch (_: Exception) {
                            encodedResult = null
                        } finally {
                            try {
                                screenshot.hardwareBuffer.close()
                            } catch (_: Exception) {
                            }
                            if (scaled != null && scaled !== swBitmap) {
                                scaled?.recycle()
                            }
                            swBitmap?.recycle()
                            hwBitmap?.recycle()
                            latch.countDown()
                        }
                    }

                    override fun onFailure(errorCode: Int) {
                        latch.countDown()
                    }
                }
            )
            latch.await(2500L, TimeUnit.MILLISECONDS)
        } catch (_: Exception) {
            return null
        }
        return encodedResult
    }

    fun captureScreenContextJson(): JSONObject {
        val (screenW, screenH) = getRealScreenSize()
        val interactive = ArrayList<JSONObject>()
        val passive = ArrayList<JSONObject>()
        var currentPkg = ""
        val root = getTargetApplicationRoot()
        val hasPassword = hasVisiblePasswordField(root) || hasVisiblePasswordField(rootInActiveWindow)
        if (root != null) {
            currentPkg = root.packageName?.toString() ?: ""
            collectVisibleNodes(root, interactive, passive, 240, screenW, screenH)
        }
        val elements = JSONArray()
        for (item in interactive) {
            if (elements.length() >= 55) break
            elements.put(item)
        }
        for (item in passive) {
            if (elements.length() >= 75) break
            elements.put(item)
        }
        return JSONObject()
            .put("packageName", currentPkg)
            .put("screenWidth", screenW)
            .put("screenHeight", screenH)
            .put("hasPassword", hasPassword)
            .put("elements", elements)
    }

    private fun collectVisibleNodes(
        node: AccessibilityNodeInfo?,
        interactiveOut: MutableList<JSONObject>,
        passiveOut: MutableList<JSONObject>,
        maxScanned: Int,
        screenW: Int,
        screenH: Int
    ) {
        if (node == null || (interactiveOut.size + passiveOut.size) >= maxScanned) return
        val rect = Rect()
        node.getBoundsInScreen(rect)
        val rawText = node.text?.toString()?.trim() ?: ""
        val rawDesc = node.contentDescription?.toString()?.trim() ?: ""
        val safeText = if (node.isPassword) "" else rawText
        val onScreen = rect.intersect(0, 0, screenW, screenH) && rect.width() > 4 && rect.height() > 4
        val visible = onScreen && node.isVisibleToUser
        val interactive = node.isClickable || node.isEditable || node.isFocusable
        if (visible && !node.isPassword && (safeText.isNotEmpty() || rawDesc.isNotEmpty() || node.isEditable || node.isClickable)) {
            val item = JSONObject()
                .put("text", safeText.take(80))
                .put("desc", rawDesc.take(80))
                .put("clickable", node.isClickable)
                .put("editable", node.isEditable)
                .put("focused", node.isFocused)
                .put("cx", rect.centerX())
                .put("cy", rect.centerY())
            if (interactive) {
                interactiveOut.add(item)
            } else {
                passiveOut.add(item)
            }
        }
        for (i in 0 until node.childCount) {
            if ((interactiveOut.size + passiveOut.size) >= maxScanned) break
            collectVisibleNodes(node.getChild(i), interactiveOut, passiveOut, maxScanned, screenW, screenH)
        }
    }

    fun tapAt(rawX: Float, rawY: Float): Boolean {
        val (screenW, screenH) = getRealScreenSize()
        val clampedX = max(1f, min(screenW - 1f, rawX))
        val clampedY = max(1f, min(screenH - 1f, rawY))

        val latch = CountDownLatch(1)
        var completed = false
        moveCursorSmooth(clampedX, clampedY, 240L, true) {
            val path = Path().apply { moveTo(clampedX, clampedY) }
            val stroke = GestureDescription.StrokeDescription(path, 0L, 50L)
            val gesture = GestureDescription.Builder().addStroke(stroke).build()
            val ok = dispatchGesture(gesture, object : GestureResultCallback() {
                override fun onCompleted(gestureDescription: GestureDescription?) {
                    completed = true
                    latch.countDown()
                }

                override fun onCancelled(gestureDescription: GestureDescription?) {
                    completed = false
                    latch.countDown()
                }
            }, null)
            if (!ok) {
                latch.countDown()
            }
        }
        try {
            latch.await(2, TimeUnit.SECONDS)
        } catch (_: InterruptedException) {
            return false
        }
        return completed
    }

    private fun dispatchGestureBlocking(gesture: GestureDescription, timeoutMs: Long = 3500L): Boolean {
        val latch = CountDownLatch(1)
        var completed = false
        val ok = dispatchGesture(gesture, object : GestureResultCallback() {
            override fun onCompleted(gestureDescription: GestureDescription?) {
                completed = true
                latch.countDown()
            }

            override fun onCancelled(gestureDescription: GestureDescription?) {
                completed = false
                latch.countDown()
            }
        }, null)
        if (!ok) {
            return false
        }
        return try {
            latch.await(timeoutMs, TimeUnit.MILLISECONDS) && completed
        } catch (_: InterruptedException) {
            false
        }
    }

    fun doubleTapAt(rawX: Float, rawY: Float): Boolean {
        val (screenW, screenH) = getRealScreenSize()
        val clampedX = max(1f, min(screenW - 1f, rawX))
        val clampedY = max(1f, min(screenH - 1f, rawY))
        val latch = CountDownLatch(1)
        var completed = false
        moveCursorSmooth(clampedX, clampedY, 220L, true) {
            val path1 = Path().apply { moveTo(clampedX, clampedY) }
            val path2 = Path().apply { moveTo(clampedX, clampedY) }
            val stroke1 = GestureDescription.StrokeDescription(path1, 0L, 40L)
            val stroke2 = GestureDescription.StrokeDescription(path2, 120L, 40L)
            val gesture = GestureDescription.Builder()
                .addStroke(stroke1)
                .addStroke(stroke2)
                .build()
            completed = dispatchGestureBlocking(gesture, 2500L)
            latch.countDown()
        }
        return try {
            latch.await(3, TimeUnit.SECONDS) && completed
        } catch (_: InterruptedException) {
            false
        }
    }

    fun longPressAt(rawX: Float, rawY: Float, durationMs: Long = 650L): Boolean {
        val (screenW, screenH) = getRealScreenSize()
        val clampedX = max(1f, min(screenW - 1f, rawX))
        val clampedY = max(1f, min(screenH - 1f, rawY))
        val safeDuration = durationMs.coerceIn(300L, 2500L)
        val latch = CountDownLatch(1)
        var completed = false
        moveCursorSmooth(clampedX, clampedY, 240L, true) {
            val path = Path().apply { moveTo(clampedX, clampedY) }
            val stroke = GestureDescription.StrokeDescription(path, 0L, safeDuration)
            val gesture = GestureDescription.Builder().addStroke(stroke).build()
            completed = dispatchGestureBlocking(gesture, safeDuration + 2000L)
            latch.countDown()
        }
        return try {
            latch.await(safeDuration + 3000L, TimeUnit.MILLISECONDS) && completed
        } catch (_: InterruptedException) {
            false
        }
    }

    fun dragPath(
        startX: Float,
        startY: Float,
        endX: Float,
        endY: Float,
        durationMs: Long = 450L
    ): Boolean {
        val (screenW, screenH) = getRealScreenSize()
        val sx = max(1f, min(screenW - 1f, startX))
        val sy = max(1f, min(screenH - 1f, startY))
        val ex = max(1f, min(screenW - 1f, endX))
        val ey = max(1f, min(screenH - 1f, endY))
        val safeDuration = durationMs.coerceIn(150L, 2500L)
        val path = Path().apply {
            moveTo(sx, sy)
            lineTo(ex, ey)
        }
        val stroke = GestureDescription.StrokeDescription(path, 0L, safeDuration)
        val gesture = GestureDescription.Builder().addStroke(stroke).build()
        val latch = CountDownLatch(1)
        var completed = false
        moveCursorSmooth(sx, sy, 200L, true) {
            moveCursorSmooth(ex, ey, safeDuration, false)
            completed = dispatchGestureBlocking(gesture, safeDuration + 2000L)
            latch.countDown()
        }
        return try {
            latch.await(safeDuration + 3000L, TimeUnit.MILLISECONDS) && completed
        } catch (_: InterruptedException) {
            false
        }
    }

    fun drawStrokes(strokesJson: JSONArray): JSONObject {
        val (screenW, screenH) = getRealScreenSize()
        val maxStrokes = min(12, strokesJson.length())
        if (maxStrokes == 0) {
            return JSONObject().put("ok", false).put("error", "No strokes provided.")
        }
        var drawnCount = 0
        for (i in 0 until maxStrokes) {
            val strokeObj = strokesJson.optJSONObject(i) ?: continue
            val points = strokeObj.optJSONArray("points") ?: continue
            val pointCount = min(40, points.length())
            if (pointCount < 2) continue
            val path = Path()
            var hasValidStart = false
            var lastX = 0f
            var lastY = 0f
            for (p in 0 until pointCount) {
                val pt = points.optJSONObject(p) ?: continue
                val px = max(1f, min(screenW - 1f, pt.optDouble("x", -1.0).toFloat()))
                val py = max(1f, min(screenH - 1f, pt.optDouble("y", -1.0).toFloat()))
                if (!hasValidStart) {
                    path.moveTo(px, py)
                    hasValidStart = true
                } else {
                    path.lineTo(px, py)
                }
                lastX = px
                lastY = py
            }
            if (!hasValidStart) continue
            val durationMs = strokeObj.optLong("duration_ms", 260L).coerceIn(120L, 1200L)
            val stroke = GestureDescription.StrokeDescription(path, 0L, durationMs)
            val gesture = GestureDescription.Builder().addStroke(stroke).build()
            if (dispatchGestureBlocking(gesture, durationMs + 1500L)) {
                drawnCount += 1
                moveCursorSmooth(lastX, lastY, 80L, false)
            }
            try {
                Thread.sleep(60L)
            } catch (_: InterruptedException) {
                break
            }
        }
        return if (drawnCount > 0) {
            JSONObject().put("ok", true).put("message", "Drew $drawnCount stroke(s).")
        } else {
            JSONObject().put("ok", false).put("error", "Could not draw strokes on screen.")
        }
    }

    private data class RankedNode(
        val node: AccessibilityNodeInfo,
        val rect: Rect,
        val score: Int,
        val area: Long
    )

    fun clickText(query: String): JSONObject {
        val cleanQuery = query.trim()
        if (cleanQuery.isEmpty()) {
            return JSONObject().put("ok", false).put("error", "Target label is empty.")
        }
        val root = getTargetApplicationRoot() ?: rootInActiveWindow
            ?: return JSONObject().put("ok", false).put("error", "No active screen content available.")

        val (screenW, screenH) = getRealScreenSize()
        val candidates = ArrayList<RankedNode>()
        findRankedNodes(root, cleanQuery.lowercase(), screenW, screenH, candidates)
        val best = candidates.minWithOrNull(
            compareByDescending<RankedNode> { it.score }.thenBy { it.area }
        ) ?: return JSONObject().put("ok", false).put("error", "Could not find '$cleanQuery' on screen.")

        val tapped = tapAt(best.rect.centerX().toFloat(), best.rect.centerY().toFloat())
        if (tapped) {
            return JSONObject().put("ok", true).put("message", "Clicked '$cleanQuery'.")
        }

        var clickableNode: AccessibilityNodeInfo? = best.node
        while (clickableNode != null && !clickableNode.isClickable) {
            clickableNode = clickableNode.parent
        }
        if (clickableNode != null && clickableNode.performAction(AccessibilityNodeInfo.ACTION_CLICK)) {
            return JSONObject().put("ok", true).put("message", "Activated '$cleanQuery'.")
        }
        return JSONObject().put("ok", false).put("error", "Found '$cleanQuery' but could not click it.")
    }

    private fun hasClickableAncestor(node: AccessibilityNodeInfo): Boolean {
        var cur: AccessibilityNodeInfo? = node.parent
        while (cur != null) {
            if (cur.isClickable) return true
            cur = cur.parent
        }
        return false
    }

    private fun findRankedNodes(
        node: AccessibilityNodeInfo?,
        queryLower: String,
        screenW: Int,
        screenH: Int,
        out: MutableList<RankedNode>
    ) {
        if (node == null || out.size >= 40) return
        if (!node.isVisibleToUser || node.isPassword) return
        val label = node.text?.toString()?.trim()?.lowercase() ?: ""
        val desc = node.contentDescription?.toString()?.trim()?.lowercase() ?: ""
        val exact = label == queryLower || desc == queryLower
        val contains = !exact && (label.contains(queryLower) || desc.contains(queryLower))
        if (exact || contains) {
            val rect = Rect()
            node.getBoundsInScreen(rect)
            if (rect.intersect(0, 0, screenW, screenH) && rect.width() > 4 && rect.height() > 4) {
                var score = if (exact) 100 else 20
                if (node.isClickable) {
                    score += 50
                } else if (hasClickableAncestor(node)) {
                    score += 25
                }
                val area = rect.width().toLong() * rect.height().toLong()
                out.add(RankedNode(node, rect, score, area))
            }
        }
        for (i in 0 until node.childCount) {
            findRankedNodes(node.getChild(i), queryLower, screenW, screenH, out)
        }
    }

    private fun findDocumentCanvasNode(node: AccessibilityNodeInfo?, screenW: Int, screenH: Int): AccessibilityNodeInfo? {
        if (node == null) return null
        val queue = ArrayDeque<AccessibilityNodeInfo>()
        queue.add(node)
        while (queue.isNotEmpty()) {
            val cur = queue.removeFirst()
            if (cur.isVisibleToUser && !cur.isPassword) {
                val cls = cur.className?.toString()?.lowercase() ?: ""
                val rect = Rect()
                cur.getBoundsInScreen(rect)
                val largeBody = rect.intersect(0, 0, screenW, screenH) &&
                    rect.width() > screenW * 0.55f &&
                    rect.height() > screenH * 0.25f &&
                    rect.top >= screenH * 0.14f
                if (largeBody && (cls.contains("webview") || cls.contains("edittext") || cur.isFocusable)) {
                    return cur
                }
            }
            for (i in 0 until cur.childCount) {
                cur.getChild(i)?.let { queue.add(it) }
            }
        }
        return null
    }

    private fun pasteWithClipboardRestore(target: AccessibilityNodeInfo, text: String): Boolean {
        val clipboard = getSystemService(Context.CLIPBOARD_SERVICE) as? ClipboardManager ?: return false
        var previousClip: ClipData? = null
        val setLatch = CountDownLatch(1)
        mainHandler.post {
            try {
                previousClip = clipboard.primaryClip
                clipboard.setPrimaryClip(ClipData.newPlainText("quadris_input", text))
            } catch (_: Exception) {
            } finally {
                setLatch.countDown()
            }
        }
        try {
            setLatch.await(1, TimeUnit.SECONDS)
        } catch (_: InterruptedException) {
            return false
        }
        return try {
            try {
                Thread.sleep(90L)
            } catch (_: InterruptedException) {
            }
            val pasted = target.performAction(AccessibilityNodeInfo.ACTION_PASTE)
            try {
                Thread.sleep(140L)
            } catch (_: InterruptedException) {
            }
            pasted
        } finally {
            val restoreLatch = CountDownLatch(1)
            mainHandler.post {
                try {
                    val prev = previousClip
                    if (prev != null && prev.itemCount > 0) {
                        clipboard.setPrimaryClip(prev)
                    } else if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
                        clipboard.clearPrimaryClip()
                    } else {
                        clipboard.setPrimaryClip(ClipData.newPlainText("", ""))
                    }
                } catch (_: Exception) {
                } finally {
                    restoreLatch.countDown()
                }
            }
            try {
                restoreLatch.await(1, TimeUnit.SECONDS)
            } catch (_: InterruptedException) {
            }
        }
    }

    fun typeText(text: String, fieldHint: String = "", submit: Boolean = false): JSONObject {
        if (text.isEmpty()) {
            return JSONObject().put("ok", false).put("error", "Text to type is empty.")
        }
        var root = getTargetApplicationRoot() ?: rootInActiveWindow
            ?: return JSONObject().put("ok", false).put("error", "No active screen available.")
        val (screenW, screenH) = getRealScreenSize()
        val hintLower = fieldHint.trim().lowercase()

        var target = findEditableNode(root, hintLower)
        if (target == null) {
            val canvas = findDocumentCanvasNode(root, screenW, screenH)
            if (canvas != null) {
                val cRect = Rect()
                canvas.getBoundsInScreen(cRect)
                if (cRect.intersect(0, 0, screenW, screenH)) {
                    val tapY = max(cRect.top, min(cRect.bottom - dp(30), cRect.top + max(dp(48), cRect.height() / 3))).toFloat()
                    tapAt(cRect.centerX().toFloat(), tapY)
                    try {
                        Thread.sleep(320L)
                    } catch (_: InterruptedException) {
                    }
                    root = getTargetApplicationRoot() ?: rootInActiveWindow ?: root
                    val focused = root.findFocus(AccessibilityNodeInfo.FOCUS_INPUT)
                    target = if (focused != null && !focused.isPassword && (focused.isEditable || focused.isFocusable)) {
                        focused
                    } else {
                        findEditableNode(root, hintLower) ?: canvas
                    }
                }
            }
        }

        if (target == null) {
            return JSONObject().put("ok", false).put("error", "No writable text area or input box found on screen.")
        }
        if (target.isPassword) {
            return JSONObject().put("ok", false).put("error", "Blocked automated typing into a password field.")
        }

        val rect = Rect()
        target.getBoundsInScreen(rect)
        if (rect.intersect(0, 0, screenW, screenH) && rect.width() > 4 && rect.height() > 4) {
            tapAt(rect.centerX().toFloat(), rect.centerY().toFloat())
            try {
                Thread.sleep(220L)
            } catch (_: InterruptedException) {
            }
        }
        val activeRoot = getTargetApplicationRoot() ?: rootInActiveWindow
        val refreshedFocus = activeRoot?.findFocus(AccessibilityNodeInfo.FOCUS_INPUT)
        val activeTarget = if (refreshedFocus != null && !refreshedFocus.isPassword && refreshedFocus.isEditable) {
            refreshedFocus
        } else {
            target
        }
        activeTarget.performAction(AccessibilityNodeInfo.ACTION_FOCUS)
        var ok = typeTextHumanPaced(activeTarget, text)
        if (!ok) {
            ok = pasteWithClipboardRestore(activeTarget, text)
        }
        if (!ok) {
            return JSONObject().put("ok", false).put("error", "Active editor blocked direct text entry; focus the document body first.")
        }
        if (submit) {
            val submitted = submitInputOrPressEnter(activeTarget, text, rect)
            return JSONObject().put("ok", true).put(
                "message",
                if (submitted) "Typed and submitted text." else "Typed text naturally into field."
            )
        }
        return JSONObject().put("ok", true).put("message", "Typed text naturally into field.")
    }

    private fun typeTextHumanPaced(target: AccessibilityNodeInfo, fullText: String): Boolean {
        val total = fullText.length
        if (total == 0) return false
        val stepSize = when {
            total <= 120 -> 1
            total <= 320 -> 2
            else -> 4
        }
        var end = 0
        var firstAttempt = true
        while (end < total) {
            end = min(total, end + stepSize)
            if (end < total && Character.isHighSurrogate(fullText[end - 1])) {
                end = min(total, end + 1)
            }
            val partial = fullText.substring(0, end)
            val bundle = Bundle().apply {
                putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, partial)
            }
            val ok = target.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, bundle)
            if (!ok) {
                if (firstAttempt) return false
                break
            }
            firstAttempt = false
            if (end < total) {
                val lastChar = partial[partial.length - 1]
                val delayMs = when (lastChar) {
                    '\n', '\r' -> 75L
                    '.', '!', '?' -> 58L
                    ',', ';', ':' -> 40L
                    ' ' -> 20L
                    else -> if (total <= 120) 28L else 22L
                }
                try {
                    Thread.sleep(delayMs)
                } catch (_: InterruptedException) {
                    return true
                }
            }
        }
        return true
    }

    fun pressEnterOrSearch(queryHint: String = ""): Boolean {
        val root = getTargetApplicationRoot() ?: rootInActiveWindow ?: return false
        val target = findEditableNode(root, "")
        val rect = Rect()
        if (target != null) {
            target.getBoundsInScreen(rect)
        }
        return submitInputOrPressEnter(target, queryHint, rect)
    }

    private fun submitInputOrPressEnter(
        target: AccessibilityNodeInfo?,
        query: String,
        targetRect: Rect
    ): Boolean {
        try {
            Thread.sleep(180L)
        } catch (_: InterruptedException) {
        }
        if (target != null && Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            if (target.performAction(AccessibilityNodeInfo.AccessibilityAction.ACTION_IME_ENTER.id)) {
                return true
            }
        }
        if (tapImeActionKeyInWindows()) {
            return true
        }
        val freshRoot = getTargetApplicationRoot() ?: rootInActiveWindow ?: return false
        val refreshedTarget = findEditableNode(freshRoot, "")
        val effectiveRect = Rect(targetRect)
        if (refreshedTarget != null && effectiveRect.isEmpty) {
            refreshedTarget.getBoundsInScreen(effectiveRect)
        }
        if (tapSearchSuggestionBelowInput(freshRoot, query, effectiveRect)) {
            return true
        }
        return false
    }

    private fun tapImeActionKeyInWindows(): Boolean {
        val keyLabels = setOf("search", "go", "enter", "done", "send", "submit", "return")
        val allWindows = try {
            windows
        } catch (_: Exception) {
            emptyList<AccessibilityWindowInfo>()
        }
        for (win in allWindows) {
            if (win.type != AccessibilityWindowInfo.TYPE_INPUT_METHOD) continue
            val winRoot = win.root ?: continue
            val queue = ArrayDeque<AccessibilityNodeInfo>()
            queue.add(winRoot)
            while (queue.isNotEmpty()) {
                val cur = queue.removeFirst()
                if (cur.isVisibleToUser && cur.isClickable) {
                    val text = cur.text?.toString()?.trim()?.lowercase() ?: ""
                    val desc = cur.contentDescription?.toString()?.trim()?.lowercase() ?: ""
                    if (text in keyLabels || desc in keyLabels || keyLabels.any { desc.contains(it) }) {
                        val rect = Rect()
                        cur.getBoundsInScreen(rect)
                        if (rect.width() > 4 && rect.height() > 4) {
                            if (tapAt(rect.centerX().toFloat(), rect.centerY().toFloat())) {
                                return true
                            }
                        }
                        if (cur.performAction(AccessibilityNodeInfo.ACTION_CLICK)) {
                            return true
                        }
                    }
                }
                for (i in 0 until cur.childCount) {
                    cur.getChild(i)?.let { queue.add(it) }
                }
            }
        }
        return false
    }

    private fun tapSearchSuggestionBelowInput(
        root: AccessibilityNodeInfo,
        query: String,
        inputRect: Rect
    ): Boolean {
        val cleanQuery = query.trim().lowercase()
        if (cleanQuery.isEmpty()) return false
        val (screenW, screenH) = getRealScreenSize()
        val queue = ArrayDeque<AccessibilityNodeInfo>()
        queue.add(root)
        var bestFallback: Rect? = null
        while (queue.isNotEmpty()) {
            val cur = queue.removeFirst()
            if (cur.isVisibleToUser && !cur.isEditable && (cur.isClickable || hasClickableAncestor(cur))) {
                val rect = Rect()
                cur.getBoundsInScreen(rect)
                val onScreen = rect.intersect(0, 0, screenW, screenH) && rect.width() > 20 && rect.height() > 16
                val belowInput = inputRect.isEmpty || rect.top >= max(0, inputRect.bottom - 12)
                if (onScreen && belowInput && rect.bottom < (screenH * 0.75f)) {
                    val label = (cur.text?.toString() ?: "").trim().lowercase()
                    val desc = (cur.contentDescription?.toString() ?: "").trim().lowercase()
                    if (label == cleanQuery || desc == cleanQuery) {
                        return tapAt(rect.centerX().toFloat(), rect.centerY().toFloat())
                    }
                    if (bestFallback == null && (label.contains(cleanQuery) || desc.contains(cleanQuery))) {
                        bestFallback = Rect(rect)
                    }
                }
            }
            for (i in 0 until cur.childCount) {
                cur.getChild(i)?.let { queue.add(it) }
            }
        }
        if (bestFallback != null) {
            return tapAt(bestFallback.centerX().toFloat(), bestFallback.centerY().toFloat())
        }
        return false
    }

    private fun findEditableNode(node: AccessibilityNodeInfo?, hintLower: String): AccessibilityNodeInfo? {
        if (node == null) return null
        val queue = ArrayDeque<AccessibilityNodeInfo>()
        queue.add(node)
        var fallbackEditable: AccessibilityNodeInfo? = null
        while (queue.isNotEmpty()) {
            val cur = queue.removeFirst()
            if (cur.isVisibleToUser && cur.isEditable && !cur.isPassword) {
                if (hintLower.isNotEmpty()) {
                    val label = (cur.text?.toString() ?: "") + " " + (cur.contentDescription?.toString() ?: "")
                    if (label.lowercase().contains(hintLower)) {
                        return cur
                    }
                }
                if (cur.isFocused) {
                    return cur
                }
                if (fallbackEditable == null) {
                    fallbackEditable = cur
                }
            }
            for (i in 0 until cur.childCount) {
                cur.getChild(i)?.let { queue.add(it) }
            }
        }
        return fallbackEditable
    }

    fun swipeDirection(direction: String): Boolean {
        val (screenW, screenH) = getRealScreenSize()
        val w = screenW.toFloat()
        val h = screenH.toFloat()
        val midX = w * 0.5f
        val midY = h * 0.5f
        val (sx, sy, ex, ey) = when (direction.trim().lowercase()) {
            "up" -> listOf(midX, h * 0.72f, midX, h * 0.25f)
            "down" -> listOf(midX, h * 0.28f, midX, h * 0.75f)
            "left" -> listOf(w * 0.82f, midY, w * 0.18f, midY)
            "right" -> listOf(w * 0.18f, midY, w * 0.82f, midY)
            else -> return false
        }
        val latch = CountDownLatch(1)
        var completed = false
        moveCursorSmooth(sx, sy, 140L, false) {
            moveCursorSmooth(ex, ey, 320L, false)
            val path = Path().apply {
                moveTo(sx, sy)
                lineTo(ex, ey)
            }
            val stroke = GestureDescription.StrokeDescription(path, 0L, 320L)
            val gesture = GestureDescription.Builder().addStroke(stroke).build()
            val ok = dispatchGesture(gesture, object : GestureResultCallback() {
                override fun onCompleted(gestureDescription: GestureDescription?) {
                    completed = true
                    latch.countDown()
                }

                override fun onCancelled(gestureDescription: GestureDescription?) {
                    completed = false
                    latch.countDown()
                }
            }, null)
            if (!ok) latch.countDown()
        }
        try {
            latch.await(3, TimeUnit.SECONDS)
        } catch (_: InterruptedException) {
            return false
        }
        return completed
    }

    private fun sleepQuiet(ms: Long) {
        try {
            Thread.sleep(ms)
        } catch (_: InterruptedException) {
        }
    }

    private fun resolveLauncherPackageName(): String {
        return try {
            val homeIntent = Intent(Intent.ACTION_MAIN).apply { addCategory(Intent.CATEGORY_HOME) }
            packageManager.resolveActivity(homeIntent, 0)?.activityInfo?.packageName ?: ""
        } catch (_: Exception) {
            ""
        }
    }

    private fun findLauncherSearchBox(root: AccessibilityNodeInfo?, screenH: Int): AccessibilityNodeInfo? {
        if (root == null) return null
        val queue = ArrayDeque<AccessibilityNodeInfo>()
        queue.add(root)
        var checked = 0
        while (queue.isNotEmpty() && checked < 180) {
            val cur = queue.removeFirst()
            checked += 1
            if (cur.isVisibleToUser && !cur.isPassword) {
                val rect = Rect()
                cur.getBoundsInScreen(rect)
                val label = (
                    (cur.text?.toString() ?: "") + " " + (cur.contentDescription?.toString() ?: "")
                    ).trim().lowercase()
                val isSearchHint = label.contains("search app") || label == "search" || label.contains("find app")
                if (cur.isEditable && (isSearchHint || rect.top < screenH * 0.35f)) {
                    return cur
                }
                if (cur.isClickable && isSearchHint && rect.top < screenH * 0.4f) {
                    return cur
                }
            }
            for (i in 0 until cur.childCount) {
                cur.getChild(i)?.let { queue.add(it) }
            }
        }
        return null
    }

    private fun tryTapAppIconOnCurrentScreen(
        appLabel: String,
        targetPackage: String,
        launcherPkg: String
    ): Boolean {
        val root = getTargetApplicationRoot() ?: rootInActiveWindow ?: return false
        val (screenW, screenH) = getRealScreenSize()
        val candidates = ArrayList<RankedNode>()
        findRankedNodes(root, appLabel.lowercase(), screenW, screenH, candidates)
        val filtered = candidates.filter { cand ->
            !cand.node.isEditable && !(cand.node.className?.toString()?.lowercase()?.contains("edittext") ?: false)
        }
        val best = filtered.minWithOrNull(
            compareByDescending<RankedNode> { it.score }.thenBy { it.area }
        ) ?: return false
        val tapped = tapAt(best.rect.centerX().toFloat(), best.rect.centerY().toFloat())
        if (!tapped) return false
        sleepQuiet(650L)
        val fgPkg = getTargetApplicationRoot()?.packageName?.toString()
            ?: rootInActiveWindow?.packageName?.toString()
            ?: ""
        if (targetPackage.isNotEmpty() && fgPkg == targetPackage) {
            return true
        }
        return fgPkg.isNotEmpty() && fgPkg != launcherPkg && fgPkg != packageName
    }

    fun openAppViaCursor(appLabel: String, targetPackage: String): JSONObject {
        val cleanLabel = appLabel.trim()
        if (cleanLabel.isEmpty()) {
            return JSONObject().put("ok", false).put("error", "App name is empty.")
        }
        val launcherPkg = resolveLauncherPackageName()
        val (_, screenH) = getRealScreenSize()

        performGlobalAction(GLOBAL_ACTION_HOME)
        sleepQuiet(520L)

        if (tryTapAppIconOnCurrentScreen(cleanLabel, targetPackage, launcherPkg)) {
            return JSONObject()
                .put("ok", true)
                .put("app", cleanLabel)
                .put("packageName", targetPackage)
                .put("message", "Opened $cleanLabel using cursor accessibility.")
        }

        for (page in 0 until 2) {
            swipeDirection("left")
            sleepQuiet(450L)
            if (tryTapAppIconOnCurrentScreen(cleanLabel, targetPackage, launcherPkg)) {
                return JSONObject()
                    .put("ok", true)
                    .put("app", cleanLabel)
                    .put("packageName", targetPackage)
                    .put("message", "Opened $cleanLabel using cursor accessibility.")
            }
        }

        performGlobalAction(GLOBAL_ACTION_HOME)
        sleepQuiet(350L)
        swipeDirection("up")
        sleepQuiet(520L)

        val drawerSearch = findLauncherSearchBox(getTargetApplicationRoot() ?: rootInActiveWindow, screenH)
        if (drawerSearch != null) {
            val rect = Rect()
            drawerSearch.getBoundsInScreen(rect)
            if (rect.width() > 4 && rect.height() > 4) {
                tapAt(rect.centerX().toFloat(), rect.centerY().toFloat())
                sleepQuiet(280L)
            }
            val searchRoot = getTargetApplicationRoot() ?: rootInActiveWindow
            val editableNode = findEditableNode(searchRoot, "") ?: drawerSearch
            if (typeTextHumanPaced(editableNode, cleanLabel)) {
                sleepQuiet(550L)
                if (tryTapAppIconOnCurrentScreen(cleanLabel, targetPackage, launcherPkg)) {
                    return JSONObject()
                        .put("ok", true)
                        .put("app", cleanLabel)
                        .put("packageName", targetPackage)
                        .put("message", "Opened $cleanLabel using cursor accessibility.")
                }
            }
        }

        for (scroll in 0 until 4) {
            if (tryTapAppIconOnCurrentScreen(cleanLabel, targetPackage, launcherPkg)) {
                return JSONObject()
                    .put("ok", true)
                    .put("app", cleanLabel)
                    .put("packageName", targetPackage)
                    .put("message", "Opened $cleanLabel using cursor accessibility.")
            }
            swipeDirection("up")
            sleepQuiet(450L)
        }

        return JSONObject()
            .put("ok", false)
            .put("error", "Could not find '$cleanLabel' icon on Home screen or App Drawer using cursor accessibility.")
    }

    fun performSystemAction(actionName: String): Boolean {
        val clean = actionName.trim().lowercase()
        if (clean in setOf("enter", "search", "go", "return")) {
            return pressEnterOrSearch()
        }
        val code = when (clean) {
            "back" -> GLOBAL_ACTION_BACK
            "home" -> GLOBAL_ACTION_HOME
            "recents", "recent" -> GLOBAL_ACTION_RECENTS
            "notifications", "notification" -> GLOBAL_ACTION_NOTIFICATIONS
            else -> return false
        }
        return performGlobalAction(code)
    }
}
