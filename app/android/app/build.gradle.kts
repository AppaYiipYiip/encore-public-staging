plugins {
    id("com.android.application")
    id("dev.flutter.flutter-gradle-plugin")
}

import java.util.Properties
import java.io.FileInputStream

// Test builds are only for files that must never replace the real app: pass -PencoreTestBuild=true
// or set ENCORE_TEST_BUILD=1. They get their own app id, name and committed test-only key.
val testBuildProperty = providers.gradleProperty("encoreTestBuild").orNull
val testBuild = testBuildProperty?.equals("true", ignoreCase = true)
    ?: (System.getenv("ENCORE_TEST_BUILD") == "1")

// Load keystore properties from key.properties if it exists.
val keystoreProperties = Properties()
val keystorePropertiesFile = rootProject.file("key.properties")
if (keystorePropertiesFile.exists()) {
    FileInputStream(keystorePropertiesFile).use { keystoreProperties.load(it) }
}

val releaseStorePath = keystoreProperties.getProperty("storeFile")
val releaseStoreFile = releaseStorePath?.takeIf { it.isNotBlank() }?.let { file(it) }
val hasReleaseKey = keystorePropertiesFile.exists() &&
    releaseStoreFile != null &&
    releaseStoreFile.exists() &&
    !keystoreProperties.getProperty("storePassword").isNullOrBlank() &&
    !keystoreProperties.getProperty("keyAlias").isNullOrBlank() &&
    !keystoreProperties.getProperty("keyPassword").isNullOrBlank()

// The committed test-only key is not a secret and protects nothing (docs/guides/dev-gotchas.md).
val testKeystoreFile = rootProject.file("test-signing/encore-test-only.p12")
val testKeystorePassword = if (testBuild) {
    val passwordFile = rootProject.file("test-signing/encore-test-only-password.txt")
    require(testKeystoreFile.exists() && passwordFile.exists()) {
        "Missing the committed test-only signing files under app/android/test-signing."
    }
    passwordFile.readText().trim()
} else {
    ""
}

if (testBuild) {
    // logger.quiet so the line is still shown when Flutter runs Gradle with -q.
    logger.quiet(
        "WARNING: TEST BUILD ONLY - signed with the committed test-only key as " +
            "app.encore.player.test (Encore test); do not hand out this file."
    )
}

val missingReleaseKeyMessage =
    "Release builds need the release signing key in app/android/key.properties " +
        "(storeFile, storePassword, keyAlias, keyPassword); to build a test-only file " +
        "that cannot replace the installed app instead, pass -PencoreTestBuild=true " +
        "or set ENCORE_TEST_BUILD=1."

val isReleaseArtifactTask: (String) -> Boolean = { name ->
    (name.startsWith("assemble") && name.endsWith("Release")) ||
        (name.startsWith("bundle") && name.endsWith("Release")) ||
        (name.startsWith("package") && (name.endsWith("Release") || name.endsWith("ReleaseBundle"))) ||
        (name.startsWith("sign") && name.endsWith("ReleaseBundle")) ||
        (name.startsWith("validateSigning") && name.endsWith("Release")) ||
        (name.startsWith("install") && name.endsWith("Release"))
}

if (!hasReleaseKey && !testBuild) {
    val appProjectPath = project.path
    gradle.taskGraph.whenReady {
        val releaseRequested = allTasks.any { task ->
            task.project.path == appProjectPath && isReleaseArtifactTask(task.name)
        }
        if (releaseRequested) {
            throw GradleException(missingReleaseKeyMessage)
        }
    }
}

android {
    namespace = "app.encore.player"
    compileSdk = flutter.compileSdkVersion
    ndkVersion = flutter.ndkVersion

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
        // flutter_local_notifications (new-music alerts) needs java.time on
        // older Android versions.
        isCoreLibraryDesugaringEnabled = true
    }

    defaultConfig {
        applicationId = "app.encore.player"
        if (testBuild) {
            applicationIdSuffix = ".test"
        }
        manifestPlaceholders["appLabel"] = if (testBuild) "Encore test" else "Encore"
        minSdk = flutter.minSdkVersion
        targetSdk = flutter.targetSdkVersion
        versionCode = flutter.versionCode
        versionName = flutter.versionName

        ndk {
            abiFilters += listOf("arm64-v8a", "x86_64", "armeabi-v7a")
        }
    }

    // Release builds use the release key from key.properties, or the committed test-only key for a
    // test build. Without either, a release build refuses (see the task-graph check above).
    signingConfigs {
        create("release") {
            if (hasReleaseKey) {
                storeFile = releaseStoreFile!!
                storePassword = keystoreProperties.getProperty("storePassword")
                keyAlias = keystoreProperties.getProperty("keyAlias")
                keyPassword = keystoreProperties.getProperty("keyPassword")
            }
        }
        if (testBuild) {
            create("testOnly") {
                storeFile = testKeystoreFile
                storePassword = testKeystorePassword
                keyAlias = "encore-test-only"
                keyPassword = testKeystorePassword
            }
        }
    }

    buildTypes {
        release {
            signingConfig = if (testBuild) {
                signingConfigs.getByName("testOnly")
            } else {
                signingConfigs.getByName("release")
            }
        }
        debug {
            signingConfig = when {
                testBuild -> signingConfigs.getByName("testOnly")
                hasReleaseKey -> signingConfigs.getByName("release")
                else -> signingConfigs.getByName("debug")
            }
        }
    }
    if (testBuild) {
        buildTypes.getByName("profile").signingConfig = signingConfigs.getByName("testOnly")
    }
}

// Built-in Kotlin (AGP 9): the Kotlin Gradle plugin is no longer applied here, the compiler options live in this block.
kotlin {
    compilerOptions {
        jvmTarget = org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17
    }
}

dependencies {
    implementation("androidx.media:media:1.7.0")
    implementation("androidx.core:core-ktx:1.13.1")
    coreLibraryDesugaring("com.android.tools:desugar_jdk_libs:2.1.4")
}

flutter {
    source = "../.."
}
