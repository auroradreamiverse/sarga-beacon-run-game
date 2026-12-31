# Beacon Run

Beacon Run is an Unreal time trial. Collect three beacons in order, then reach the exit. Use WASD to move, the mouse to look, and Space to jump. The game saves each collected beacon and resumes at that checkpoint when reopened. Press R to clear the saved run and restart.

The Kotlin and Java projects live in `kotlin/` and `java/`. Both build the same Unreal course and import a Blender beacon and checkpoint chime. Separate authored plans package the game, launch the published build, collect a debug trace, and run Automation, Functional Testing, and Gauntlet.

A multiplayer session shares one course. The server decides checkpoint order, and connected players see the same gate, timer, and finish result. Save, resume, and R to restart are available in standalone play.

## Project layout

- In each dialect, `components/` holds beacon export and checkpoint-chime input authoring.
- `assemblies/beacon-course/` owns course assembly and its nested Unreal project. Open `unreal/BeaconRun.uproject` from that assembly to edit the course.
- `delivery/package/` owns the package pipeline and plan. `delivery/launch/` and `delivery/debug/` own launch and debug. `tests/automation/` owns the test pipeline and plan, beside the Functional Testing and Gauntlet modules.
- `shared/components/` holds the beacon and chime generators. `shared/assemblies/beacon-course/storyboards/` holds the route board and its image for both dialects.
- `tests/ide-fixtures/course-preview/` holds the IDE fixture projects. The replay prepares their route board from the shared course assembly.

## Package and launch the game

Use the installed Sarga SDK, Unreal 5.8.4 with macOS build support, Xcode, and the reviewed Blender 5.2.3 package configured for Sarga. Supply the Blender executable and its local tool package properties. Use `java` instead of `kotlin` to test the Java authoring.

```sh
project=$(python3 tools/cli-replay.py kotlin --prepare \
  --blender /path/to/Blender.app/Contents/MacOS/Blender \
  --blender-settings /path/to/blender-package.local.properties)
cd "$project"
sarga compile --target :beacon-content
sarga run --component :beacon-content
sarga run -pipeline :beacon-package
sarga run --component :beacon-launch
sarga run -pipeline :beacon-tests
```

By default the prepared projects live under `$HOME/sarga-workspaces/beacon-run`. Set `SARGA_BEACON_WORKSPACE` to use a different external location. Run the preparation command again after editing the authored project. The installed SDK writes the packaged game to `build/results/beacon-package/package` in the prepared project. `BEACON_RUN_PACKAGE` selects a different staged macOS package.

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

The runner uses `~/.local/bin/sarga` by default. It exercises project setup, compilation, YAML pipeline execution, module discovery, plan and archive execution, packaging, and Unreal Automation. It records wall times, CLI output, and native artifact receipt paths under `cli-replay/<run>/report.json` in the external workspace. Use `--through content` for the editor and Blender asset handoff.

Java reports live under `cli-replay/java/` in the external workspace. The replays run headlessly. Add `--print-project` after either dialect name to print its prepared project path.

To replay the IDE protocol on a disposable Beacon Run checkout, pass the shared IDE runner and a `sarga.build.json` created with the active SDK.

```sh
python3 tools/cli-replay.py ide kotlin \
  --runner /path/to/ide/run-ide-replay.py \
  --identity /path/to/sarga.build.json \
  --blender-settings /path/to/blender-package.local.properties \
  --reports "$HOME/sarga-workspaces/beacon-run/ide-replay"
```

Pass the completed Kotlin replay's external `report.json` to `--native-run` after a successful replay on the selected SDK. The IDE replay uses that run's disposable game content and editor binaries, runs Automation, and retains the native test receipt and logs. It also stages the Unreal map after the expected first JVM test failure and retries the same test cell.

## Debug the packaged course

Use the IDE's `plan-archive` build action for `:beacon-debug`. Set `BEACON_RUN_BUILD_RECEIPT` to the macOS Development package receipt before compiling the archive, or place the receipt at `build/BeaconRun-build.json`. Debug Launch uses the packaged course and its native symbols. It requests an Unreal Insights trace with an offscreen screenshot.

## Run the native Functional Testing case

Run these from the prepared Kotlin project with the installed Unreal editor. Sarga generates the test map in the project’s `Content/Tests` folder. The test map and the editor module are outside the packaged game.

```sh
sarga compile tests/functional --output build/replay/plans
sarga run build/replay/plans/beacon-functional-map.splan
sarga run build/replay/plans/beacon-functional-test.splan
```

## Run the packaged Gauntlet case

From the prepared Kotlin project, use the macOS Development package receipt at `build/BeaconRun-build.json` or set
`BEACON_RUN_BUILD_RECEIPT` before compiling the plans.

```sh
sarga compile tests/gauntlet --output build/replay/plans
sarga run build/replay/plans/beacon-gauntlet.splan
```

Copy the printed Gauntlet receipt to `build/BeaconRun-gauntlet.json` for the
linked retry, or set `BEACON_RUN_GAUNTLET_PRIOR` to its path before compiling
the plans. Run `sarga run build/replay/plans/beacon-gauntlet-retry.splan` to
create a new attempt for the same test cell.
