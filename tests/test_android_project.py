"""Structural unit tests for the native Android APK wrapper and GitHub Actions workflow."""

from __future__ import annotations

from pathlib import Path
import unittest


ROOT_DIR = Path(__file__).resolve().parent.parent
ANDROID_DIR = ROOT_DIR / "android"
WORKFLOW_PATH = ROOT_DIR / ".github" / "workflows" / "android-apk.yml"
WORKFLOW_TEMPLATE_PATH = ANDROID_DIR / "ci-android-apk.yml"


class TestAndroidProject(unittest.TestCase):
    """Verify Android manifest permissions, Gradle assets wiring, Kotlin bridge, and CI workflow."""

    def test_android_manifest_and_gradle_config(self) -> None:
        """Verify QUERY_ALL_PACKAGES permission, launcher queries, and interface/web assets dir."""
        manifest = (ANDROID_DIR / "app" / "src" / "main" / "AndroidManifest.xml").read_text(encoding="utf-8")
        app_gradle = (ANDROID_DIR / "app" / "build.gradle.kts").read_text(encoding="utf-8")
        self.assertIn("android.permission.QUERY_ALL_PACKAGES", manifest)
        self.assertIn("android.permission.RECORD_AUDIO", manifest)
        self.assertIn("android.intent.action.SENDTO", manifest)
        self.assertIn("../../interface/web", app_gradle)

    def test_kotlin_bridge_and_workflow_exist(self) -> None:
        """Verify Kotlin JavascriptInterface methods and GitHub Actions debug APK build."""
        kt_path = ANDROID_DIR / "app" / "src" / "main" / "java" / "com" / "quadris" / "app" / "MainActivity.kt"
        kt_text = kt_path.read_text(encoding="utf-8")
        ci_file = WORKFLOW_PATH if WORKFLOW_PATH.is_file() else WORKFLOW_TEMPLATE_PATH
        workflow_text = ci_file.read_text(encoding="utf-8")
        self.assertIn("scanInstalledApps", kt_text)
        self.assertIn("openInstalledApp", kt_text)
        self.assertIn("draftEmailIntent", kt_text)
        self.assertIn("createNoteIntent", kt_text)
        self.assertIn("Quadris-debug-apk", workflow_text)
        self.assertIn("gradle -p android assembleDebug", workflow_text)
