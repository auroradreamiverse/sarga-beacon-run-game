import aurora.dreamiverse.sarga.gradle.plugin.dsl.GradleLibraries
import aurora.dreamiverse.sarga.gradle.plugin.dsl.GradleModuleCoordinate
import aurora.dreamiverse.sarga.gradle.plugin.dsl.TargetKind

plugins {
    alias(libs.plugins.sarga)
}

sarga {
    targets.register("main") {
        kind.set(TargetKind.LIBRARY)
        providerClass.set("beaconrun.BeaconCourseModel")
        libraryCoordinate.set(GradleModuleCoordinate("artwork.beaconrun", "beacon-run-assemblies-beacon-course-kotlin", "1.0.0"))
        implementationLibraries.add(GradleLibraries.project(":components:checkpoint-chime", "main"))
        resourceRoots.root("main", "storyboards/beacon-route")
    }
}
