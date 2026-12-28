"""Structural unit tests for the native Android APK wrapper, overlay bar, and accessibility cursor."""

from __future__ import annotations

from pathlib import Path
import unittest


ROOT_DIR = Path(__file__).resolve().parent.parent
ANDROID_DIR = ROOT_DIR / "android"
APP_SRC = ANDROID_DIR / "app" / "src" / "main"
KOTLIN_PKG = APP_SRC / "java" / "com" / "quadris" / "app"
WORKFLOW_PATH = ROOT_DIR / ".github" / "workflows" / "android-apk.yml"
WORKFLOW_TEMPLATE_PATH = ANDROID_DIR / "ci-android-apk.yml"


class TestAndroidProject(unittest.TestCase):
    """Verify Android manifest permissions, overlay service, accessibility cursor, and workflow."""

    def test_android_manifest_and_gradle_config(self) -> None:
        """Verify overlay, foreground specialUse, accessibility permissions, and assets config."""
        manifest = (APP_SRC / "AndroidManifest.xml").read_text(encoding="utf-8")
        app_gradle = (ANDROID_DIR / "app" / "build.gradle.kts").read_text(encoding="utf-8")
        acc_xml = (APP_SRC / "res" / "xml" / "accessibility_service_config.xml").read_text(
            encoding="utf-8"
        )
        self.assertIn("android.permission.QUERY_ALL_PACKAGES", manifest)
        self.assertIn("android.permission.RECORD_AUDIO", manifest)
        self.assertIn("android.permission.SYSTEM_ALERT_WINDOW", manifest)
        self.assertIn("android.permission.FOREGROUND_SERVICE_SPECIAL_USE", manifest)
        self.assertIn("android.app.PROPERTY_SPECIAL_USE_FGS_SUBTYPE", manifest)
        self.assertIn("android.permission.BIND_ACCESSIBILITY_SERVICE", manifest)
        self.assertIn("android.intent.action.TTS_SERVICE", manifest)
        self.assertIn(".QuadrisOverlayService", manifest)
        self.assertIn(".QuadrisAccessibilityService", manifest)
        self.assertIn("android:canPerformGestures=\"true\"", acc_xml)
        self.assertIn("android:canRetrieveWindowContent=\"true\"", acc_xml)
        self.assertIn("android:canTakeScreenshot=\"true\"", acc_xml)
        self.assertIn("../../interface/web", app_gradle)

    def test_kotlin_bridge_services_and_workflow_exist(self) -> None:
        """Verify Kotlin bridge, overlay bar, accessibility cursor, and GitHub Actions workflow."""
        main_kt = (KOTLIN_PKG / "MainActivity.kt").read_text(encoding="utf-8")
        control_kt = (KOTLIN_PKG / "AndroidDeviceControl.kt").read_text(encoding="utf-8")
        acc_kt = (KOTLIN_PKG / "QuadrisAccessibilityService.kt").read_text(encoding="utf-8")
        overlay_kt = (KOTLIN_PKG / "QuadrisOverlayService.kt").read_text(encoding="utf-8")
        ci_file = WORKFLOW_PATH if WORKFLOW_PATH.is_file() else WORKFLOW_TEMPLATE_PATH
        workflow_text = ci_file.read_text(encoding="utf-8")

        for method_name in (
            "scanInstalledApps",
            "openInstalledApp",
            "draftEmailIntent",
            "createNoteIntent",
            "startFloatingBar",
            "stopFloatingBar",
            "requestOverlayPermission",
            "openAccessibilitySettings",
            "setUnlockState",
            "setWakeWordEnabled",
        ):
            self.assertIn(method_name, main_kt)

        self.assertIn("setAppInForeground", main_kt)
        self.assertIn("onPause", main_kt)
        self.assertIn("onResume", main_kt)
        self.assertIn("isSensitiveTextAction", control_kt)
        self.assertIn("callVercelMobileStep", control_kt)
        self.assertIn("isFloatingBarEnabled", control_kt)
        self.assertIn("callVercelChat", control_kt)
        self.assertIn("offlineChatReply", control_kt)
        self.assertIn("dispatchGesture", acc_kt)
        self.assertIn("moveCursorSmooth", acc_kt)
        self.assertIn("FLAG_LAYOUT_NO_LIMITS", acc_kt)
        self.assertIn("DecelerateInterpolator", acc_kt)
        self.assertIn("isPassword", acc_kt)
        self.assertIn("ACTION_SET_TEXT", acc_kt)
        self.assertIn("ACTION_PASTE", acc_kt)
        self.assertIn("ACTION_IME_ENTER", acc_kt)
        self.assertIn("pressEnterOrSearch", acc_kt)
        self.assertIn("performGlobalAction", acc_kt)
        self.assertIn("startForeground", overlay_kt)
        self.assertIn("MAX_AGENT_STEPS = 12", overlay_kt)
        self.assertIn("draft_email", overlay_kt)
        self.assertIn("setAppInForeground", overlay_kt)
        self.assertIn("isDeviceTaskCommand", overlay_kt)
        self.assertNotIn("Steps(", overlay_kt)
        self.assertIn("SpeechRecognizer", overlay_kt)
        self.assertIn("InputMethodManager.SHOW_IMPLICIT", overlay_kt)
        self.assertNotIn("SHOW_IM_IMPLICIT", overlay_kt)
        self.assertIn("handleWakeSpokenText", overlay_kt)
        self.assertIn("EXTRA_ENABLE_LANGUAGE_SWITCH", overlay_kt)
        self.assertIn("normalizeMultilingualCommand", overlay_kt)
        self.assertIn("getSpeechLanguage", main_kt)
        self.assertIn("setSpeechLanguage", main_kt)
        self.assertIn("qadris|quadris", overlay_kt)
        self.assertIn("Size −", overlay_kt)
        self.assertIn("Size +", overlay_kt)
        self.assertIn("Move", overlay_kt)
        self.assertIn("Hide", overlay_kt)
        self.assertIn("runMobileTask", main_kt)
        self.assertIn("speakText", main_kt)
        self.assertIn("stopSpeaking", main_kt)
        self.assertIn("setVoiceReplyEnabled", main_kt)
        self.assertIn("showNotification", main_kt)
        self.assertIn("showLocalNotification", control_kt)
        self.assertIn("TextToSpeech", overlay_kt)
        self.assertIn("speakIfEnabled", overlay_kt)
        self.assertIn("ACTION_RUN_TASK", overlay_kt)
        self.assertIn("isRetryCommand", overlay_kt)
        self.assertIn("resolvePreviousCommandGoal", overlay_kt)
        self.assertIn("pasteWithClipboardRestore", acc_kt)
        self.assertIn("findDocumentCanvasNode", acc_kt)
        self.assertIn("hasVisiblePasswordField", acc_kt)
        self.assertIn("takeScreenshotBase64", acc_kt)
        self.assertIn("hardwareBuffer.close()", acc_kt)
        self.assertIn("typeTextHumanPaced", acc_kt)
        self.assertIn("openAppViaCursor", acc_kt)
        self.assertIn("doubleTapAt", acc_kt)
        self.assertIn("longPressAt", acc_kt)
        self.assertIn("dragPath", acc_kt)
        self.assertIn("drawStrokes", acc_kt)
        self.assertIn("\"double_tap\"", overlay_kt)
        self.assertIn("\"long_press\"", overlay_kt)
        self.assertIn("\"drag_path\"", overlay_kt)
        self.assertIn("\"draw_strokes\"", overlay_kt)
        self.assertIn("computeScreenSignature", overlay_kt)
        self.assertIn("screen_changed", overlay_kt)
        self.assertIn("consecutiveNoChange", overlay_kt)
        self.assertIn("PillProgressDrawable", overlay_kt)
        self.assertIn("updateTaskProgress", overlay_kt)
        self.assertIn("pendingCompletionMessage", overlay_kt)
        self.assertIn("finishAndRecord", overlay_kt)
        self.assertIn("answeringClarifyingQuestion", overlay_kt)
        self.assertIn("parseClarifyingQuestions", overlay_kt)
        self.assertIn("renderInteractiveQaCard", overlay_kt)
        self.assertIn("Send Answers", overlay_kt)
        self.assertIn("readTimeout = 90000", control_kt)
        self.assertIn("SocketTimeoutException", control_kt)
        self.assertIn("openAppViaCursor", control_kt)
        self.assertIn("appendSharedChatTurn", control_kt)
        self.assertIn("appendSharedChatTurn", overlay_kt)
        self.assertIn("setBarHiddenForTask", overlay_kt)
        self.assertIn("fun getSharedChatHistory()", main_kt)
        self.assertIn("isExplicitBrowserRequest", overlay_kt)
        self.assertNotIn("buildSpotifySearchUrl", overlay_kt)
        self.assertNotIn("buildYouTubeSearchUrl", overlay_kt)
        self.assertIn("screenshot_base64", overlay_kt)
        self.assertIn("Quadris-debug-apk", workflow_text)
        self.assertIn("gradle -p android assembleDebug", workflow_text)
        template_text = WORKFLOW_TEMPLATE_PATH.read_text(encoding="utf-8")
        self.assertIn("Quadris-latest.apk", template_text)
        self.assertIn("gh release upload", template_text)
