import java.io.File
import org.gradle.api.initialization.resolve.RepositoriesMode

pluginManagement {
    repositories {
        maven {
            name = "sargaInstalled"
            url = uri(File(requireNotNull(System.getenv("SARGA_HOME")), "build-support/maven"))
            content {
                includeGroup("aurora.sarga.language")
                includeGroup("aurora.dreamiverse.sarga")
            }
        }
    }
}
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        maven {
            name = "sargaInstalled"
            url = uri(File(requireNotNull(System.getenv("SARGA_HOME")), "build-support/maven"))
            content {
                includeGroup("aurora.sarga.language")
                includeGroup("aurora.dreamiverse.sarga")
            }
        }
    }
}
rootProject.name = "beacon-run-kotlin"

include(
    ":components:beacon",
    ":components:checkpoint-chime",
    ":assemblies:beacon-course",
    ":delivery:package",
    ":delivery:launch",
    ":delivery:debug",
    ":tests:automation",
    ":tests:functional",
    ":tests:gauntlet",
    ":delivery:bonus-content",
    ":tests:ide-fixtures:course-handoff",
    ":tests:ide-fixtures:course-preview:media",
)
