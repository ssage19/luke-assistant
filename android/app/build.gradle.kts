import java.util.Properties

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.plugin.compose")
    id("org.jetbrains.kotlin.plugin.serialization")
}

// Push is switched on by dropping app/google-services.json in place (see README.md, "Firebase").
// Without it the app builds and runs with push off and says so in Settings.
val fcmConfigured = file("google-services.json").exists()
if (fcmConfigured) {
    apply(plugin = "com.google.gms.google-services")
}

// Version from the repository's VERSION file ("major.minor.patch"); versionCode = major*10000 + minor*100 + patch.
val versionFile = rootProject.file("../VERSION")
val appVersionName = versionFile.takeIf { it.isFile }?.readText()?.trim()
    ?: throw GradleException("VERSION file not found at ${versionFile.absolutePath}")
val appVersionCode = Regex("""(\d+)\.(\d+)\.(\d+)""").matchEntire(appVersionName)
    ?.destructured?.let { (ma, mi, pa) ->
        require(mi.toInt() < 100 && pa.toInt() < 100) { "VERSION minor and patch must be below 100: $appVersionName" }
        ma.toInt() * 10000 + mi.toInt() * 100 + pa.toInt()
    }
    ?: throw GradleException("VERSION must be major.minor.patch, found \"$appVersionName\"")

// Release signing (see README.md, "Release builds"). The key lives outside the repository, in the file named by
// LUKE_SIGNING or else ~/.luke/signing.properties (storeFile, storePassword, keyAlias, keyPassword). Without that
// file the release build is simply unsigned; debug builds never need it.
val signingFile = System.getenv("LUKE_SIGNING")?.takeIf { it.isNotBlank() }?.let { File(it) }
    ?: File(System.getProperty("user.home"), ".luke/signing.properties")
val signingProps = if (signingFile.isFile) {
    Properties().apply { signingFile.inputStream().use { load(it) } }
} else null
fun signingValue(key: String): String = signingProps?.getProperty(key)?.trim()?.takeIf { it.isNotEmpty() }
    ?: throw GradleException("$key is missing from ${signingFile.absolutePath}")

android {
    namespace = "app.luke.phone"
    compileSdk {
        version = release(37) { minorApiLevel = 1 }
    }

    defaultConfig {
        applicationId = "app.luke.phone"
        minSdk = 26
        targetSdk = 36
        versionCode = appVersionCode
        versionName = appVersionName
        buildConfigField("boolean", "FCM_CONFIGURED", fcmConfigured.toString())
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }

    signingConfigs {
        if (signingProps != null) {
            create("release") {
                // A relative storeFile is taken from the properties file's own folder.
                storeFile = File(signingValue("storeFile")).let {
                    if (it.isAbsolute) it else File(signingFile.parentFile, it.path)
                }
                storePassword = signingValue("storePassword")
                keyAlias = signingValue("keyAlias")
                keyPassword = signingValue("keyPassword")
                // minSdk 26 means v2 is signed by default (and v1 is not needed); add v3 for later key rotation.
                enableV2Signing = true
                enableV3Signing = true
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            if (signingProps != null) {
                signingConfig = signingConfigs.getByName("release")
            }
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    buildFeatures {
        compose = true
        buildConfig = true
    }
    testOptions {
        unitTests.isReturnDefaultValues = true
    }
}

dependencies {
    val composeBom = platform("androidx.compose:compose-bom:2026.12.00")
    implementation(composeBom)
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.foundation:foundation")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.ui:ui-tooling-preview")
    debugImplementation("androidx.compose.ui:ui-tooling")

    implementation("androidx.core:core-ktx:1.19.1")
    implementation("androidx.activity:activity-compose:1.13.0")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.11.1")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.11.1")
    implementation("androidx.work:work-runtime-ktx:2.11.2")
    implementation("org.jetbrains.kotlinx:kotlinx-serialization-json:1.10.0")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.10.2")

    implementation(platform("com.google.firebase:firebase-bom:35.3.0"))
    implementation("com.google.firebase:firebase-messaging")
    // Play Services pulls in Fragment 1.1.0, which the release lint check (lintVitalRelease) rejects next to the
    // ActivityResult APIs used in MainActivity ("InvalidFragmentVersionForActivityResult"). Raise it.
    implementation("androidx.fragment:fragment:1.8.5")

    testImplementation("junit:junit:4.13.2")
    testImplementation("org.jetbrains.kotlinx:kotlinx-coroutines-test:1.10.2")
}
