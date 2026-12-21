pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        // Local Maven repo populated by the toolchain fetch script. This lets the
        // project build fully offline in environments where the JDK cannot open
        // direct network connections. On a normal machine it simply does not
        // exist and Google/Maven Central below are used.
        maven {
            url = uri("${rootDir}/../../.android-toolchain/local-maven")
        }
        google()
        mavenCentral()
    }
}
rootProject.name = "MSDSchoolPortal"
include(":app", ":core:designsystem")
