import aurora.dreamiverse.sarga.gradle.plugin.dsl.GradleModuleCoordinate
import aurora.dreamiverse.sarga.gradle.plugin.dsl.GradleSourceDialect
import aurora.dreamiverse.sarga.gradle.plugin.dsl.TargetKind

plugins {
    alias(libs.plugins.sarga)
}

sarga {
    targets.register("main") {
        kind.set(TargetKind.LIBRARY)
        providerClass.set("beaconrun.BeaconPropModel")
        libraryCoordinate.set(GradleModuleCoordinate("artwork.beaconrun", "beacon-run-components-beacon-java", "1.0.0"))
        sourceRoots.pair("main", "src/main/sarga", "src/main/kotlin", GradleSourceDialect.JAVA)
    }
}
