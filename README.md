# Beacon Run

Beacon Run is an Unreal time trial. Collect three beacons in order, then reach the exit. Use WASD to move, the mouse to look, and Space to jump. The game saves each collected beacon and resumes at that checkpoint when reopened. Press R to clear the saved run and restart.

The Kotlin and Java projects live in `kotlin/` and `java/`. Both build the same Unreal course and import a Blender beacon and checkpoint chime. Separate authored plans package the game, launch the published build, collect a debug trace, and run Automation, Functional Testing, and Gauntlet.

A multiplayer session shares one course. The server decides checkpoint order, and connected players see the same gate, timer, and finish result. Save, resume, and R to restart are available in standalone play.

## Project layout

- In each dialect, `components/` holds beacon export and checkpoint-chime input authoring.
- `assemblies/beacon-course/` owns course assembly and its nested Unreal project. Open `unreal/BeaconRun.uproject` from that assembly to edit the course.
- `delivery/` owns packaging, launch, and debug plans. `tests/` in each dialect holds Automation, Functional Testing, and Gauntlet authoring.
- `shared/components/` holds the original beacon and chime generators used by both dialects.
- `tests/ide-fixtures/course-preview/` keeps the route board, its media, and its IDE fixture projects together.

## Run the macOS replay

Use the installed Sarga SDK, Unreal 5.8.4, Xcode, and the reviewed Blender 5.2.3 package configured for Sarga. Supply the Blender executable and its local tool package properties.

```sh
python3 tools/cli-replay.py kotlin \
  --blender /path/to/Blender.app/Contents/MacOS/Blender \
  --blender-settings /path/to/blender-package.local.properties

python3 tools/cli-replay.py java \
  --blender /path/to/Blender.app/Contents/MacOS/Blender \
  --blender-settings /path/to/blender-package.local.properties
```

The runner uses `~/.local/bin/sarga` by default. It exercises project setup, compilation, YAML pipeline execution, module discovery, plan and archive execution, packaging, and Unreal Automation. It records wall times, CLI output, and native artifact receipt paths under `build/cli-replay/<run>/report.json`. Use `--through content` for the editor and Blender asset handoff. A packaged run requires macOS build support in the installed Unreal engine.

Java reports live under `build/cli-replay/java/`. The replays run headlessly. Add `--print-project` after either syntax name to print the selected project root.

To replay the IDE protocol on a disposable Beacon Run checkout, pass the shared IDE runner and a `sarga.build.json` created with the active SDK.

```sh
python3 tools/cli-replay.py ide kotlin \
  --runner /path/to/ide/run-ide-replay.py \
  --identity /path/to/sarga.build.json \
  --blender-settings /path/to/blender-package.local.properties \
  --reports build/ide-replay
```

Add `--native-run build/cli-replay/<run>/report.json` after a successful ordinary replay on the selected SDK. The IDE replay uses that run's disposable game content and editor binaries, runs the reviewed Automation pipeline, and retains the native test receipt and logs. It also starts a JVM test of the course handoff, stages the actual Unreal map after the expected first failure, and retries the same reviewed test cell. The report retains both sets of assertions and test-cell timings.

## Package and launch the game

From the Kotlin or Java project root, after generating the course content, run:

```sh
sarga run -pipeline :beacon-package
sarga run --component :beacon-launch
sarga run -pipeline :beacon-tests
```

Packaging writes the native distribution to `build/results/beacon-package/package`. The launch selector uses that directory by default. `BEACON_RUN_PACKAGE` selects a different staged macOS package.

## Debug the packaged course

Use the IDE's `plan-archive` build action for `:beacon-debug`. Set `BEACON_RUN_BUILD_RECEIPT` to the macOS Development package receipt before compiling the archive, or place the receipt at `build/BeaconRun-build.json`. Debug Launch uses the packaged course and its native symbols. It requests an Unreal Insights trace with an offscreen screenshot.

## Run the native Functional Testing case

Run these from `kotlin/` with the installed Unreal editor. Sarga generates the test map in the project’s `Content/Tests` folder. The test map and the editor module are outside the packaged game.

```sh
sarga compile tests/functional --output build/replay/plans
sarga run build/replay/plans/beacon-functional-map.splan
sarga run build/replay/plans/beacon-functional-test.splan
```

## Run the packaged Gauntlet case

From `kotlin/`, use the macOS Development package receipt at `build/BeaconRun-build.json` or set
`BEACON_RUN_BUILD_RECEIPT` before compiling the plans.

```sh
sarga compile tests/gauntlet --output build/replay/plans
sarga run build/replay/plans/beacon-gauntlet.splan
```

Copy the printed Gauntlet receipt to `build/BeaconRun-gauntlet.json` for the
linked retry, or set `BEACON_RUN_GAUNTLET_PRIOR` to its path before compiling
the plans. Run `sarga run build/replay/plans/beacon-gauntlet-retry.splan` to
create a new attempt for the same test cell.
