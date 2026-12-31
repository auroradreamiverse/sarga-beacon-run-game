import aurora.dreamiverse.sarga.gradle.plugin.dsl.GradleLibraries
import aurora.dreamiverse.sarga.gradle.plugin.dsl.GradleModuleCoordinate
import aurora.dreamiverse.sarga.gradle.plugin.dsl.TargetKind

plugins {
    alias(libs.plugins.sarga)
}

sarga {
    targets.register("main") {
        kind.set(TargetKind.LIBRARY)
        providerClass.set("beaconrun.BeaconBonusModel")
        libraryCoordinate.set(GradleModuleCoordinate("artwork.beaconrun", "beacon-run-delivery-bonus-content-kotlin", "1.0.0"))
        implementationLibraries.add(GradleLibraries.project(":assemblies:beacon-course", "main"))
    }
}
