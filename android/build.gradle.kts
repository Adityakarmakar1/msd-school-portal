// Legacy buildscript classpath (instead of the plugins DSL) so the exact same
// plugin artifacts can be resolved from a local Maven repo for offline builds,
// or from Google/Maven Central on a normal development machine.
buildscript {
    repositories {
        maven {
            url = uri("${rootDir}/../../.android-toolchain/local-maven")
        }
        google()
        mavenCentral()
    }
    dependencies {
        classpath("com.android.tools.build:gradle:8.7.3")
        classpath("org.jetbrains.kotlin:kotlin-gradle-plugin:2.0.21")
        classpath("org.jetbrains.kotlin:compose-compiler-gradle-plugin:2.0.21")
    }
}
