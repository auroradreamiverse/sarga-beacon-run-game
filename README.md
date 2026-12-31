# Beacon Run

Beacon Run is an Unreal time trial. Collect three beacons in order, then reach the exit. Use WASD to move, the mouse to look, and Space to jump. The game saves each collected beacon and resumes at that checkpoint when reopened. Press R to clear the saved run and restart.

The Kotlin and Java projects live in `kotlin/` and `java/`. Both build the same Unreal course and import a Blender beacon and checkpoint chime. Separate authored plans package the game, launch the published build, collect a debug trace, and run Automation, Functional Testing, and Gauntlet.

A multiplayer session shares one course. The server decides checkpoint order, and connected players see the same gate, timer, and finish result. Save, resume, and R to restart are available in standalone play.

## Project layout

The Kotlin and Java projects each build in their own Gradle root using the installed Home SDK.

| Owner | Source and resources |
| --- | --- |
| `components/beacon` | The authored Blender scene, GLB export plan, and dimensions, bevel and copper specification. |
| `components/checkpoint-chime` | The original chime WAV and its measurement JSON. |
| `assemblies/beacon-course` | The course plan, route storyboard and image, and the complete Unreal project. |
| `delivery` | Package YAML, packaged launch and debug targets. |
| `tests` | Automation YAML, Functional Testing and Gauntlet. Kotlin also owns the IDE fixtures. |

The legacy storyboard preview fixture is retained under `kotlin/tests/ide-fixtures/course-preview/boards`. It requires the older Storyboard APIs. The course module contains the route storyboard and image used by this layout.

## Compile, package and run

Use the installed Sarga SDK, Unreal 5.8.4 with macOS build support, Xcode and the registered Blender 5.2.3 profile. Open `assemblies/beacon-course/unreal/BeaconRun.uproject` from the dialect’s run workspace for Unreal editing.

From the repository root, copy either dialect to an external run workspace. Replace `kotlin` with `java` to use the Java authoring.

```sh
work=$(mktemp -d)
rsync -a --exclude build/ --exclude .gradle/ kotlin/ "$work/"
cd "$work"
sarga compile --target :beacon-content
sarga run --assembly :beacon-content
sarga run -pipeline :beacon-package
sarga run --component :beacon-launch
sarga run -pipeline :beacon-tests
```

The package pipeline builds the course and packages it in `build/results/beacon-package/package` in the run workspace. The launch target uses that package by default. Launch from the IDE to play interactively. The direct launch target exercises a headless packaged session.

To package a reusable prop library, run the dialect’s `:components:beacon:sargaPackage__main` Gradle task with `SARGA_HOME` pointing at the installed Home SDK’s `Sarga.app/Contents`.

## Functional and Gauntlet tests

Compile the authored functional map and test with `sarga compile --target :beacon-functional-map` and `sarga compile --target :beacon-functional-test`. Run each compiled plan from the same external project.

The Gauntlet targets are `:beacon-gauntlet` and `:beacon-gauntlet-retry`. Set `BEACON_RUN_BUILD_RECEIPT` to the selected macOS Development package receipt and `BEACON_RUN_GAUNTLET_PRIOR` to the previous attempt for a retry.

## Optional Kotlin content

The `delivery/bonus-content` module holds the opt-in Bonus Base cook, DLC cook, and delivery review plan. Use `:beacon-bonus-base` first. Enable the module’s Unreal plug-in descriptor in the external project only after cooking the base, then run `:beacon-bonus-dlc`. The `:beacon-bonus-delivery` target prepares the SDK delivery review for the selected base receipt and Pak and IoStore files. Submit publication through the IDE review workflow.
