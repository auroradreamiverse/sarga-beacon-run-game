import aurora.dreamiverse.sarga.gradle.plugin.dsl.GradleLibraries
import aurora.dreamiverse.sarga.gradle.plugin.dsl.GradleModuleCoordinate
import aurora.dreamiverse.sarga.gradle.plugin.dsl.GradleSourceDialect
import aurora.dreamiverse.sarga.gradle.plugin.dsl.TargetKind

plugins {
    alias(libs.plugins.sarga)
}

sarga {
    targets.register("main") {
        kind.set(TargetKind.LIBRARY)
        providerClass.set("beaconrun.BeaconCourseModel")
        libraryCoordinate.set(GradleModuleCoordinate("artwork.beaconrun", "beacon-run-assemblies-beacon-course-java", "1.0.0"))
        sourceRoots.pair("main", "src/main/sarga", "src/main/kotlin", GradleSourceDialect.JAVA)
        implementationLibraries.add(GradleLibraries.project(":components:checkpoint-chime", "main"))
        resourceRoots.root("main", "storyboards/beacon-route")
    }
}
