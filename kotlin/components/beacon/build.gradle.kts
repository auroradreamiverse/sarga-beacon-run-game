import aurora.dreamiverse.sarga.gradle.plugin.dsl.GradleModuleCoordinate
import aurora.dreamiverse.sarga.gradle.plugin.dsl.TargetKind

plugins {
    alias(libs.plugins.sarga)
}

sarga {
    targets.register("main") {
        kind.set(TargetKind.LIBRARY)
        providerClass.set("beaconrun.BeaconPropModel")
        libraryCoordinate.set(GradleModuleCoordinate("artwork.beaconrun", "beacon-run-components-beacon-kotlin", "1.0.0"))
    }
}
