import aurora.dreamiverse.sarga.gradle.plugin.dsl.GradleModuleCoordinate
import aurora.dreamiverse.sarga.gradle.plugin.dsl.TargetKind

plugins {
    alias(libs.plugins.sarga)
}

sarga {
    targets.register("main") {
        kind.set(TargetKind.LIBRARY)
        providerClass.set("beaconrun.replay.BeaconReview")
        libraryCoordinate.set(GradleModuleCoordinate("artwork.beaconrun", "beacon-run-tests-ide-fixtures-course-preview-media-kotlin", "1.0.0"))
    }
}
