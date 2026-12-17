package com.quadris.app

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.GestureDescription
import android.animation.ValueAnimator
import android.graphics.Color
import android.graphics.Path
import android.graphics.PixelFormat
import android.graphics.Rect
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.Gravity
import android.view.View
import android.view.WindowManager
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityNodeInfo
import org.json.JSONArray
import org.json.JSONObject
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import kotlin.math.max
import kotlin.math.min

class QuadrisAccessibilityService : AccessibilityService() {

    companion object {
        @Volatile
        var instance: QuadrisAccessibilityService? = null
            private set

        fun isReady(): Boolean = instance != null
    }

    private val mainHandler = Handler(Looper.getMainLooper())
    private var windowManager: WindowManager? = null
    private var cursorView: View? = null
    private var cursorParams: WindowManager.LayoutParams? = null
    private var currentCursorX = 300f
    private var currentCursorY = 600f
    private val hideCursorRunnable = Runnable {
        cursorView?.animate()?.alpha(0f)?.setDuration(250L)?.start()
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
        return (value * resources.displayMetrics.density).toInt()
    }

    private fun setupCursorOverlay() {
        if (cursorView != null) return
        val wm = getSystemService(WINDOW_SERVICE) as? WindowManager ?: return
        windowManager = wm
        val sizePx = dp(24)
        val dot = View(this).apply {
            background = GradientDrawable().apply {
                shape = GradientDrawable.OVAL
                setColor(Color.WHITE)
                setStroke(dp(2), Color.parseColor("#111214"))
            }
            alpha = 0f
        }
        val params = WindowManager.LayoutParams(
            sizePx,
            sizePx,
            WindowManager.LayoutParams.TYPE_ACCESSIBILITY_OVERLAY,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or
                WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE or
                WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN,
            PixelFormat.TRANSLUCENT
        ).apply {
            gravity = Gravity.TOP or Gravity.START
            x = currentCursorX.toInt() - sizePx / 2
            y = currentCursorY.toInt() - sizePx / 2
        }
        try {
            wm.addView(dot, params)
            cursorView = dot
            cursorParams = params
        } catch (_: Exception) {
            cursorView = null
            cursorParams = null
        }
    }

    private fun removeCursorOverlay() {
        mainHandler.removeCallbacks(hideCursorRunnable)
        val view = cursorView ?: return
        try {
            windowManager?.removeView(view)
        } catch (_: Exception) {
        }
        cursorView = null
        cursorParams = null
    }

    private fun moveCursorVisual(targetX: Float, targetY: Float, tapPulse: Boolean) {
        mainHandler.post {
            setupCursorOverlay()
            val view = cursorView ?: return@post
            val params = cursorParams ?: return@post
            val wm = windowManager ?: return@post
            mainHandler.removeCallbacks(hideCursorRunnable)
            val startX = currentCursorX
            val startY = currentCursorY
            val halfW = params.width / 2
            val halfH = params.height / 2
            view.animate().cancel()
            view.alpha = 0.95f

            val anim = ValueAnimator.ofFloat(0f, 1f).apply {
                duration = 200L
                addUpdateListener { animator ->
                    val frac = animator.animatedFraction
                    val curX = startX + (targetX - startX) * frac
                    val curY = startY + (targetY - startY) * frac
                    currentCursorX = curX
                    currentCursorY = curY
                    params.x = (curX - halfW).toInt()
                    params.y = (curY - halfH).toInt()
                    try {
                        wm.updateViewLayout(view, params)
                    } catch (_: Exception) {
                    }
                }
            }
            anim.start()
            if (tapPulse) {
                view.animate().scaleX(0.75f).scaleY(0.75f).setDuration(120L).withEndAction {
                    view.animate().scaleX(1f).scaleY(1f).setDuration(120L).start()
                }.start()
            }
            mainHandler.postDelayed(hideCursorRunnable, 1400L)
        }
    }

    fun captureScreenContextJson(): JSONObject {
        val dm = resources.displayMetrics
        val elements = JSONArray()
        var currentPkg = ""
        val root = rootInActiveWindow
        if (root != null) {
            currentPkg = root.packageName?.toString() ?: ""
            collectVisibleNodes(root, elements, 60)
        }
        return JSONObject()
            .put("packageName", currentPkg)
            .put("screenWidth", dm.widthPixels)
            .put("screenHeight", dm.heightPixels)
            .put("elements", elements)
    }

    private fun collectVisibleNodes(node: AccessibilityNodeInfo?, out: JSONArray, maxCount: Int) {
        if (node == null || out.length() >= maxCount) return
        val rect = Rect()
        node.getBoundsInScreen(rect)
        val rawText = node.text?.toString()?.trim() ?: ""
        val rawDesc = node.contentDescription?.toString()?.trim() ?: ""
        val safeText = if (node.isPassword) "" else rawText
        val isInteractive = node.isClickable || node.isEditable
        val visible = rect.width() > 4 && rect.height() > 4 && node.isVisibleToUser
        if (visible && !node.isPassword && (safeText.isNotEmpty() || rawDesc.isNotEmpty() || node.isEditable)) {
            if (isInteractive || safeText.isNotEmpty() || rawDesc.isNotEmpty()) {
                val item = JSONObject()
                    .put("text", safeText.take(80))
                    .put("desc", rawDesc.take(80))
                    .put("clickable", node.isClickable)
                    .put("editable", node.isEditable)
                    .put("cx", rect.centerX())
                    .put("cy", rect.centerY())
                out.put(item)
            }
        }
        for (i in 0 until node.childCount) {
            if (out.length() >= maxCount) break
            collectVisibleNodes(node.getChild(i), out, maxCount)
        }
    }

    fun tapAt(rawX: Float, rawY: Float): Boolean {
        val dm = resources.displayMetrics
        val clampedX = max(1f, min(dm.widthPixels - 1f, rawX))
        val clampedY = max(1f, min(dm.heightPixels - 1f, rawY))
        moveCursorVisual(clampedX, clampedY, true)

        val latch = CountDownLatch(1)
        var completed = false
        mainHandler.post {
            val path = Path().apply { moveTo(clampedX, clampedY) }
            val stroke = GestureDescription.StrokeDescription(path, 0L, 60L)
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

    fun clickText(query: String): JSONObject {
        val cleanQuery = query.trim()
        if (cleanQuery.isEmpty()) {
            return JSONObject().put("ok", false).put("error", "Target label is empty.")
        }
        val root = rootInActiveWindow
            ?: return JSONObject().put("ok", false).put("error", "No active screen content available.")

        val candidates = ArrayList<AccessibilityNodeInfo>()
        findMatchingNodes(root, cleanQuery.lowercase(), candidates)
        val best = candidates.firstOrNull { !it.isPassword }
            ?: return JSONObject().put("ok", false).put("error", "Could not find '$cleanQuery' on screen.")

        val rect = Rect()
        best.getBoundsInScreen(rect)
        if (rect.width() > 4 && rect.height() > 4) {
            val tapped = tapAt(rect.centerX().toFloat(), rect.centerY().toFloat())
            if (tapped) {
                return JSONObject().put("ok", true).put("message", "Clicked '$cleanQuery'.")
            }
        }

        var clickableNode: AccessibilityNodeInfo? = best
        while (clickableNode != null && !clickableNode.isClickable) {
            clickableNode = clickableNode.parent
        }
        if (clickableNode != null && clickableNode.performAction(AccessibilityNodeInfo.ACTION_CLICK)) {
            return JSONObject().put("ok", true).put("message", "Activated '$cleanQuery'.")
        }
        return JSONObject().put("ok", false).put("error", "Found '$cleanQuery' but could not click it.")
    }

    private fun findMatchingNodes(
        node: AccessibilityNodeInfo?,
        queryLower: String,
        out: MutableList<AccessibilityNodeInfo>
    ) {
        if (node == null || out.size >= 10) return
        if (!node.isVisibleToUser || node.isPassword) return
        val label = node.text?.toString()?.trim()?.lowercase() ?: ""
        val desc = node.contentDescription?.toString()?.trim()?.lowercase() ?: ""
        if (label == queryLower || desc == queryLower || label.contains(queryLower) || desc.contains(queryLower)) {
            out.add(node)
        }
        for (i in 0 until node.childCount) {
            findMatchingNodes(node.getChild(i), queryLower, out)
        }
    }

    fun typeText(text: String, fieldHint: String = ""): JSONObject {
        if (text.isEmpty()) {
            return JSONObject().put("ok", false).put("error", "Text to type is empty.")
        }
        val root = rootInActiveWindow
            ?: return JSONObject().put("ok", false).put("error", "No active screen available.")
        val target = findEditableNode(root, fieldHint.trim().lowercase())
            ?: return JSONObject().put("ok", false).put("error", "No text input box found on screen.")
        if (target.isPassword) {
            return JSONObject().put("ok", false).put("error", "Blocked automated typing into a password field.")
        }

        val rect = Rect()
        target.getBoundsInScreen(rect)
        if (rect.width() > 4 && rect.height() > 4) {
            moveCursorVisual(rect.centerX().toFloat(), rect.centerY().toFloat(), true)
        }
        target.performAction(AccessibilityNodeInfo.ACTION_FOCUS)
        val args = Bundle().apply {
            putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, text)
        }
        val ok = target.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, args)
        return if (ok) {
            JSONObject().put("ok", true).put("message", "Entered text into field.")
        } else {
            JSONObject().put("ok", false).put("error", "Could not enter text into the active input box.")
        }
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
        val dm = resources.displayMetrics
        val w = dm.widthPixels.toFloat()
        val h = dm.heightPixels.toFloat()
        val midX = w * 0.5f
        val midY = h * 0.5f
        val (sx, sy, ex, ey) = when (direction.trim().lowercase()) {
            "up" -> listOf(midX, h * 0.72f, midX, h * 0.25f)
            "down" -> listOf(midX, h * 0.28f, midX, h * 0.75f)
            "left" -> listOf(w * 0.82f, midY, w * 0.18f, midY)
            "right" -> listOf(w * 0.18f, midY, w * 0.82f, midY)
            else -> return false
        }
        moveCursorVisual(ex, ey, false)
        val latch = CountDownLatch(1)
        var completed = false
        mainHandler.post {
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
            latch.await(2, TimeUnit.SECONDS)
        } catch (_: InterruptedException) {
            return false
        }
        return completed
    }

    fun performSystemAction(actionName: String): Boolean {
        val code = when (actionName.trim().lowercase()) {
            "back" -> GLOBAL_ACTION_BACK
            "home" -> GLOBAL_ACTION_HOME
            "recents", "recent" -> GLOBAL_ACTION_RECENTS
            "notifications", "notification" -> GLOBAL_ACTION_NOTIFICATIONS
            else -> return false
        }
        return performGlobalAction(code)
    }
}
