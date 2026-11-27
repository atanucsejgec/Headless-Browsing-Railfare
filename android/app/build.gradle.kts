import java.util.Properties

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.kotlin.serialization)
}

// Server address and API key live in android/local.properties (not committed):
//   FARE_API_URL=https://your-service.onrender.com/
//   FARE_API_KEY=your-secret
val localProps = Properties().apply {
    val f = rootProject.file("local.properties")
    if (f.exists()) f.inputStream().use { load(it) }
}
fun localProp(name: String, default: String) = localProps.getProperty(name, default)

android {
    namespace = "com.example.railfare"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.example.railfare"
        minSdk = 26
        targetSdk = 36
        versionCode = 1
        versionName = "1.0"
        // 10.0.2.2 = your PC, as seen from the Android emulator.
        buildConfigField("String", "FARE_API_URL", "\"${localProp("FARE_API_URL", "http://10.0.2.2:8000/")}\"")
        buildConfigField("String", "FARE_API_KEY", "\"${localProp("FARE_API_KEY", "")}\"")
    }

    buildFeatures {
        compose = true
        buildConfig = true
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

dependencies {
    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.compose.ui)
    implementation(libs.androidx.compose.ui.tooling.preview)
    implementation(libs.androidx.compose.material3)
    implementation(libs.androidx.compose.material.icons.core)
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.androidx.navigation.compose)
    implementation(libs.retrofit)
    implementation(libs.retrofit.kotlinx.serialization)
    implementation(libs.okhttp)
    implementation(libs.kotlinx.serialization.json)
    implementation(libs.kotlinx.coroutines.android)
    debugImplementation(libs.androidx.compose.ui.tooling)

    testImplementation(libs.junit)
    testImplementation(libs.kotlinx.coroutines.test)
}
