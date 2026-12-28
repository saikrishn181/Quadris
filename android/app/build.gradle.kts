plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

val ciRunNumber = System.getenv("QUADRIS_VERSION_CODE")?.toIntOrNull()
    ?: System.getenv("GITHUB_RUN_NUMBER")?.toIntOrNull()
val appVersionCode = (ciRunNumber ?: 0).coerceAtLeast(1)
val appVersionName = if (ciRunNumber != null && ciRunNumber > 0) "1.0.$ciRunNumber" else "1.0"

val keystorePath = System.getenv("QUADRIS_KEYSTORE_PATH")?.trim().orEmpty()
val keystorePassword = System.getenv("QUADRIS_KEYSTORE_PASSWORD").orEmpty()
val keyAliasValue = System.getenv("QUADRIS_KEY_ALIAS").orEmpty()
val keyPasswordValue = System.getenv("QUADRIS_KEY_PASSWORD").orEmpty()
val hasStableSigning = keystorePath.isNotEmpty() &&
    file(keystorePath).exists() &&
    keystorePassword.isNotEmpty() &&
    keyAliasValue.isNotEmpty() &&
    keyPasswordValue.isNotEmpty()

android {
    namespace = "com.quadris.app"
    compileSdk = 34

    defaultConfig {
        applicationId = "com.quadris.app"
        minSdk = 24
        targetSdk = 34
        versionCode = appVersionCode
        versionName = appVersionName
    }

    signingConfigs {
        if (hasStableSigning) {
            create("stable") {
                storeFile = file(keystorePath)
                storePassword = keystorePassword
                keyAlias = keyAliasValue
                keyPassword = keyPasswordValue
            }
        }
    }

    buildTypes {
        debug {
            if (hasStableSigning) {
                signingConfig = signingConfigs.getByName("stable")
            }
        }
        release {
            isMinifyEnabled = false
            if (hasStableSigning) {
                signingConfig = signingConfigs.getByName("stable")
            }
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    kotlinOptions {
        jvmTarget = "17"
    }

    sourceSets {
        getByName("main") {
            assets.srcDirs("../../interface/web")
        }
    }
}

dependencies {
}
