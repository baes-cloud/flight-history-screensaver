plugins { id("com.android.application") }

android {
    namespace = "io.github.flighthistory"
    compileSdk = 36
    defaultConfig {
        applicationId = "io.github.flighthistory"
        minSdk = 28
        targetSdk = 34
        versionCode = 1
        versionName = "1.0"
        // Where server.py runs: ./gradlew assembleDebug -PpageUrl=http://192.168.1.10:8770/
        val pageUrl = providers.gradleProperty("pageUrl").getOrElse("http://192.168.1.10:8770/")
        buildConfigField("String", "PAGE_URL", "\"$pageUrl\"")
    }
    buildFeatures { buildConfig = true }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}
