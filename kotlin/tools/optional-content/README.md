# Beacon optional content

This fixture creates a macOS base release registry, cooks a separate bonus map as an Unreal content plug-in, and publishes the resulting Pak and IoStore files to a local directory. Run it against a disposable copy of a completed Beacon CLIReplay project with its `Content`, macOS editor and game `Binaries`, and `sarga.build.json`. Use the same Sarga SDK, Unreal installation, and Xcode selection as that replay.

From the copied project, with `BEACON_SOURCE` pointing to the Beacon repository:

```sh
fixture="$BEACON_SOURCE/kotlin/tools/optional-content"
sdk="${SARGA_REPLAY_SDK:-$HOME/.local/lib/sarga/current}"
sarga="$sdk/bin/sarga"
export BEACON_RUN_UPROJECT="$PWD/BeaconRun.uproject"

mkdir -p tools/optional-content build/bonus-proof
cp "$fixture/BeaconBonus.xml" tools/optional-content/
cp "$fixture/BeaconBonusContent.sarga" src/main/sarga/beaconrun/

"$sarga" compile src/main/sarga --output build/replay/plans
"$sarga" run build/replay/plans/beacon-bonus-base.splan > build/bonus-proof/base-receipt.txt

mkdir -p Plugins/BeaconBonus/Content
cp "$fixture/BeaconBonus.uplugin" Plugins/BeaconBonus/
"$sarga" run build/replay/plans/beacon-bonus-dlc.splan > build/bonus-proof/dlc-receipt.txt
```

The first run cooks the base asset registry into `Releases/BeaconLocalBase/Mac`. Enable the add-on only after that cook. The second run authors the add-on map and cooks it against that registry. Its staged native files are under `build/bonus-release/Mac/BeaconRun/Plugins/BeaconBonus/Content/Paks/Mac`.

To publish the result locally, use the installed SDK's delivery provider. This checks the status and records the reviewed base build identity.

```sh
app="$sdk/Sarga.app/Contents/app"
java="$sdk/Sarga.app/Contents/runtime/Contents/Home/bin/java"
classpath=$(python3 -c 'from pathlib import Path; import sys; app = Path(sys.argv[1]); print(":".join(map(str, [*sorted(app.glob("*.jar")), app / "kotlin/lib/kotlin-stdlib.jar"])))' "$app")
"$java" -cp "$app/kotlin/lib/*" org.jetbrains.kotlin.cli.jvm.K2JVMCompiler \
  -kotlin-home "$app/kotlin" -classpath "$classpath" \
  -d build/bonus-proof/publisher.jar "$fixture/PublishBeaconBonus.kt"

base=$(head -n 1 build/bonus-proof/base-receipt.txt)
build_digest=$(jq -er .buildDigest "$base")
payload="$PWD/build/bonus-release/Mac/BeaconRun/Plugins/BeaconBonus/Content/Paks/Mac/BeaconBonusBeaconRun-Mac"
"$java" -cp "build/bonus-proof/publisher.jar:$classpath" PublishBeaconBonusKt \
  "$PWD/build/bonus-proof" "$base" "$build_digest" "$payload.pak" "$payload.utoc" "$payload.ucas"
```

The publication receipt and three containers are under `build/bonus-proof/published`. This proof covers cooking and local publication. Runtime download and mounting require a separate deployment workflow.
