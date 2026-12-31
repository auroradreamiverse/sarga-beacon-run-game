import aurora.dreamiverse.sarga.gradle.plugin.dsl.GradleBuildTargetRef
import aurora.dreamiverse.sarga.gradle.plugin.dsl.TargetKind

plugins {
    alias(libs.plugins.sarga)
}

sarga {
    targets.register("main") {
        kind.set(TargetKind.TEST)
        sourceRoots.pair("main", "src/main/sarga", "src/main/kotlin")
        validationTargets.set(listOf(GradleBuildTargetRef(":assemblies:beacon-course", "main")))
        testMainClass.set("beaconrun.replay.BeaconCourseMatrixKt")
    }
}
