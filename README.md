# Beacon Run

Beacon Run is an Unreal time trial. Collect three beacons in order, then reach the exit. Use WASD to move, the mouse to look, and Space to jump. The game saves each collected beacon and resumes at that checkpoint when reopened. Press R to clear the saved run and restart.

The Kotlin game lives in `kotlin/`. Its plans in `kotlin/src/main/sarga/beaconrun/BeaconRun.sarga` build the Unreal editor target, create the course, and import the Blender beacon and checkpoint chime. Separate plans cook and package the game, launch the published build, and run Unreal Automation. `java/` is a separate Sarga project with a compilable Java starter for the Java authoring pass.

A multiplayer session shares one course. The server decides checkpoint order, and connected players see the same gate, timer, and finish result. Save, resume, and R to restart are available in standalone play.

## Run the macOS replay

Use the installed Sarga SDK, Unreal 5.8.3, Xcode, and the reviewed Blender 5.2.3 package configured for Sarga. Supply the Blender executable and its local tool package properties.

```sh
python3 tools/cli-replay.py kotlin \
  --blender /path/to/Blender.app/Contents/MacOS/Blender \
  --blender-settings /path/to/blender-package.local.properties
```

The runner uses `~/.local/bin/sarga` by default. It exercises project setup, compilation, pipeline conversion, module discovery, the viewer, plan and archive execution, packaging, and Unreal Automation. It records wall times, CLI output, and native artifact receipt paths under `build/cli-replay/<run>/report.json`. Use `--through content` for the editor and Blender asset handoff. A packaged run requires macOS build support in the installed Unreal engine.

Run `python3 tools/cli-replay.py java` for the Java starter's cold and warm JVM compilation cases. Its reports live under `build/cli-replay/java/`. Add `--print-project` after either syntax name to print the selected project root.

Viewer checks use `SARGA_VIEW_NO_BROWSER=1` and verify the loopback session and its assets over HTTP.

To replay the IDE protocol on a disposable Beacon Run checkout, pass the shared IDE runner and a `sarga.build.json` created with the active SDK.

```sh
python3 tools/cli-replay.py ide kotlin \
  --runner /path/to/ide/run-ide-replay.py \
  --identity /path/to/sarga.build.json \
  --blender-settings /path/to/blender-package.local.properties \
  --reports build/ide-replay
```

Add `--native-run build/cli-replay/<run>/report.json` after a successful ordinary replay on the selected SDK. The IDE replay uses that run's disposable game content and editor binaries, runs the reviewed Automation pipeline, and retains the native test receipt and logs. It also starts a JVM test of the course handoff, stages the actual Unreal map after the expected first failure, and retries the same reviewed test cell. The report retains both sets of assertions and test-cell timings.

## Debug the packaged course

Use the IDE's `plan-archive` build action for `:beacon-debug`. Set `BEACON_RUN_BUILD_RECEIPT` to the macOS Development package receipt before compiling the archive, or place the receipt at `build/BeaconRun-build.json`. Debug Launch uses the packaged course and its native symbols. It requests an Unreal Insights trace with an offscreen screenshot.

## Run the native Functional Testing case

Run these from `kotlin/` with the installed Unreal editor. Sarga generates the test map in the project’s `Content/Tests` folder. The test map and the editor module are outside the packaged game.

```sh
sarga compile src/main/sarga --output build/replay/plans
sarga run build/replay/plans/beacon-functional-map.splan
sarga run build/replay/plans/beacon-functional-test.splan
```

## Run the packaged Gauntlet case

From `kotlin/`, use the macOS Development package receipt at `build/BeaconRun-build.json` or set
`BEACON_RUN_BUILD_RECEIPT` before compiling the plans.

```sh
sarga compile src/main/sarga --output build/replay/plans
sarga run build/replay/plans/beacon-gauntlet.splan
```

Copy the printed Gauntlet receipt to `build/BeaconRun-gauntlet.json` for the
linked retry, or set `BEACON_RUN_GAUNTLET_PRIOR` to its path before compiling
the plans. Run `sarga run build/replay/plans/beacon-gauntlet-retry.splan` to
create a new attempt for the same test cell.
