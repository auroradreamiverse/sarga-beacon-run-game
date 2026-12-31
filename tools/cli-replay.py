#!/usr/bin/env python3
"""Replay Beacon Run with the active home SDK and retain native evidence."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import shlex
import shutil
import signal
import subprocess
import sys
from tempfile import NamedTemporaryFile
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
NATIVE_PROJECT = Path("assemblies/beacon-course/unreal")
COURSE_SOURCE = Path("assemblies/beacon-course/src/main/sarga/beaconrun/BeaconContent.sarga")
IDE_FIXTURES = ROOT / "tests/ide-fixtures"
ROUTE_BOARD = ROOT / "shared/assemblies/beacon-course/storyboards/beacon-route"
WORKSPACE = Path(os.environ.get("SARGA_BEACON_WORKSPACE", Path.home() / "sarga-workspaces/beacon-run")).expanduser().resolve()
SYNTAXES = ("kotlin", "java")
PLATFORM = {
    "ipad": "Requires the Unreal iOS game target and an available iPad simulator.",
    "android": "Requires the Unreal Android target, SDK/NDK and a qualified tablet emulator or device.",
    "console": "Requires an authorized Unreal console provider, platform SDK and devkit.",
}


def write_json(path, value):
    with NamedTemporaryFile("w", dir=path.parent, encoding="utf-8", delete=False) as pending:
        json.dump(value, pending, indent=2)
        pending.write("\n")
    Path(pending.name).replace(path)


def configure(args, work):
    project = work / "project"
    project.mkdir(parents=True, exist_ok=True)
    for name in ("sarga.build.json", "sarga.project.json", "sarga.run.json"):
        shutil.copy2(args.project / name, project / name)
    for name in ("components", "assemblies", "delivery", "tests"):
        subprocess.run(["rsync", "-a", "--delete", "--exclude=unreal/", "--exclude=build/",
                        f"{args.project / name}/", f"{project / name}/"], check=True)
    native = project / NATIVE_PROJECT
    native.mkdir(parents=True, exist_ok=True)
    shutil.copy2(args.project / NATIVE_PROJECT / "BeaconRun.uproject", native / "BeaconRun.uproject")
    for name in ("Config", "Source"):
        subprocess.run(["rsync", "-a", "--delete", f"{args.project / NATIVE_PROJECT / name}/",
                        f"{native / name}/"], check=True)
    shutil.copy2(args.blender_settings, project / "blender-package.local.properties")
    inputs = project / "build/source"
    inputs.mkdir(parents=True, exist_ok=True)
    env = os.environ | {
        "BEACON_RUN_UPROJECT": str(native / "BeaconRun.uproject"),
        "BEACON_RUN_PACKAGE": str(project / "build/results/beacon-package/package"),
        "BEACON_RUN_BLEND": str(inputs / "Beacon.blend"),
        "BEACON_RUN_CHIME": str(inputs / "BeaconChime.wav"),
        "BEACON_RUN_GAUNTLET_PRIOR": str(project / "build/replay/BeaconRun-gauntlet.json"),
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    return project, env


def asset_commands(blender, env):
    return (
        [str(blender), "--background", "--factory-startup", "--python-exit-code", "31",
         "--python", str(ROOT / "shared/components/beacon/create-beacon.py"), "--", env["BEACON_RUN_BLEND"]],
        [sys.executable, str(ROOT / "shared/components/checkpoint-chime/create-chime.py"), env["BEACON_RUN_CHIME"]],
    )


def install_project_scaffold(starter, project):
    for name in ("sarga.build.json", "settings.gradle.kts", "build.gradle.kts", "gradle.properties",
                 "settings-gradle.lockfile", "gradle.lockfile", "gradle", "gradlew", "gradlew.bat"):
        source = starter / name
        if source.is_dir():
            shutil.copytree(source, project / name, dirs_exist_ok=True)
        elif source.is_file():
            shutil.copy2(source, project / name)


def command_matrix(args, work, project, env, sdk_project):
    launcher = str(args.sdk)
    plans = project / "build/replay/plans"
    archive = project / "build/replay/BeaconRun.jar"
    authored = project / COURSE_SOURCE
    ordered = []

    def case(key, label, *command):
        ordered.append((key, label, "", [launcher, *map(str, command)]))

    def pair(key, label, *command):
        for phase in ("cold", "warm"):
            ordered.append((key + "-" + phase, label, phase, [launcher, *map(str, command)]))

    case("version", "sarga --version", "--version")
    case("help", "sarga --help", "--help")
    case("modules-help", "sarga modules --help", "modules", "--help")
    case("modules-list", "sarga modules list", "modules", "list", "--page-size", 100)
    case("modules-search", "sarga modules search", "modules", "search", "blender")
    case("run-help", "sarga run --help", "run", "--help")
    case("init", "sarga init", "init", sdk_project)
    seed, chime = asset_commands(args.blender, env)
    ordered.append(("seed", "Generate Blender source prop", "", seed))
    ordered.append(("chime", "Generate checkpoint chime", "", chime))
    pair("compile", "sarga compile :beacon-content", "compile", "--target", ":beacon-content",
         "--output", plans / "beacon-content.splan")
    if args.syntax == "java":
        pair("compile-target", "sarga compile --target :beacon-content", "compile", "--target", ":beacon-content",
             "--output", work / "source-plans" / "beacon-content.splan")
    else:
        pair("compile-source", "sarga compile BeaconContent.sarga", "compile", authored, "--output", work / "source-plans")
    package_source = project / "delivery/package/src/main/sarga/beaconrun/BeaconPackage.sarga"
    dialect = ("--dialect", "java") if args.syntax == "java" else ()
    pair("compile-jar", "sarga compile BeaconPackage.sarga --jar", "compile", package_source,
         *dialect, "--jar", archive)
    pair("resolve", "sarga resolve", "resolve")
    pair("inspect", "sarga inspect --target :beacon-content", "inspect", "--target", ":beacon-content")
    case("content", "sarga run --component :beacon-content", "run", "--component", ":beacon-content")
    pair("package", "sarga run -pipeline :beacon-package", "run", "-pipeline", ":beacon-package")
    case("launch", "sarga run --component :beacon-launch", "run", "--component", ":beacon-launch")
    pair("run-class-test", "sarga run -class beaconrun.BeaconAutomation", "run", "-class", "beaconrun.BeaconAutomation")
    pair("run-jar", "sarga run -jar BeaconRun.jar", "run", "-jar", archive)
    pair("run-class-package", "sarga run -class beaconrun.BeaconPackage", "run", "-class", "beaconrun.BeaconPackage")
    case("automation", "sarga run -pipeline :beacon-tests", "run", "-pipeline", ":beacon-tests")
    return plans, ordered

def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("syntax", nargs="?", choices=SYNTAXES, default="kotlin")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-project", action="store_true", help="Print the prepared project path")
    mode.add_argument("--prepare", action="store_true", help="Prepare a reusable project outside the checkout")
    parser.add_argument("--sdk", type=Path, default=Path.home() / ".local/bin/sarga")
    parser.add_argument("--blender", type=Path)
    parser.add_argument("--blender-settings", type=Path)
    parser.add_argument("--dashboard", type=Path)
    parser.add_argument("--through", choices=("compile", "content", "package", "launch", "automation"))
    args = parser.parse_args()
    args.project = ROOT / args.syntax
    work = WORKSPACE / args.syntax
    if args.print_project:
        print(work / "project")
        return 0
    if WORKSPACE.is_relative_to(ROOT):
        parser.error("Choose a Beacon Run workspace outside the checkout.")
    if args.prepare:
        if not args.blender_settings:
            parser.error("--prepare requires --blender-settings.")
        project, env = configure(args, work)
        if args.blender:
            for command in asset_commands(args.blender.resolve(), env):
                subprocess.run(command, cwd=project, env=env, stdout=sys.stderr, check=True)
        print(project)
        return 0
    if not (args.blender and args.blender_settings):
        parser.error("The replay requires --blender and --blender-settings for either dialect.")
    args.through = args.through or "automation"
    args.sdk = args.sdk.absolute()
    receipt_path = args.sdk.parent.parent / "local-install.json"
    if args.sdk == Path.home() / ".local/bin/sarga":
        release = (Path.home() / ".local/lib/sarga/current").resolve(strict=True)
        args.sdk = release / "bin/sarga"
        receipt_path = release / "local-install.json"
    receipt = json.loads(receipt_path.read_text())
    run_id = datetime.now().astimezone().strftime("%Y%m%dT%H%M%S%z")
    reports = WORKSPACE / "cli-replay"
    if args.syntax == "java":
        reports /= "java"
    work = reports / run_id
    work.mkdir(parents=True)
    project, env = configure(args, work)
    sdk_project = work / "sdk-project"
    plans, ordered = command_matrix(args, work, project, env, sdk_project)
    ending = {"compile": "compile-warm", "package": "package-warm"}.get(args.through, args.through)
    cut = next(i+1 for i, stage in enumerate(ordered) if stage[0] == ending)
    selected = ordered[:cut]
    report = {"id": run_id, "revision": receipt["sourceRevision"], "syntax": args.syntax, "running": True, "cases": {}}
    dashboard_key = "replayJava" if args.syntax == "java" else "replay"
    platform = PLATFORM
    history = []
    if args.dashboard:
        expected_cases = {key for key, *_ in selected} | platform.keys()
        terminal = {"pass", "fail", "unavailable"}
        history = [r for r in json.loads(args.dashboard.read_text()).get(dashboard_key, {}).get("runs", [])
                   if not r.get("running")
                   and any(r["cases"].get(key, {}).get("state") in terminal for key in expected_cases)]
    cases = [[case, label, phase] for case, label, phase, _ in selected]
    cases += [[key, "Platform qualification · " + key, ""] for key in platform]

    def publish():
        snapshot = {"project": "Beacon Run", "syntax": args.syntax, "through": args.through,
                    "runs": [report, *history[:2]], "cases": cases}
        write_json(work / "report.json", snapshot)
        if args.dashboard:
            import fcntl
            with args.dashboard.with_suffix(".replay.lock").open("a") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                batch = json.loads(args.dashboard.read_text())
                batch[dashboard_key] = snapshot
                write_json(args.dashboard, batch)

    result_code = 0
    try:
        for key, label, _, cmd in selected:
            out, err = work / (key + ".log"), work / (key + ".stderr.log")
            phase = {"state": "running", "seconds": 0.0, "command": shlex.join(cmd)}
            report["cases"][key] = phase
            publish()
            start = monotonic()
            with out.open("w") as stdout, err.open("w") as stderr:
                child = subprocess.Popen(cmd, cwd=project, env=env, stdout=stdout, stderr=stderr,
                                         start_new_session=True)
                try:
                    while True:
                        try:
                            code = child.wait(timeout=5)
                            break
                        except subprocess.TimeoutExpired:
                            phase["seconds"] = monotonic() - start
                            publish()
                except BaseException:
                    os.killpg(child.pid, signal.SIGTERM)
                    child.wait()
                    raise
            phase.update(state="pass" if code == 0 else "fail", exit=code, seconds=monotonic() - start,
                         result="PASSED" if code == 0 else "FAILED", stdout=str(out), stderr=str(err))
            if code == 0:
                if key == "init":
                    install_project_scaffold(sdk_project, project)
                if key in {"compile-cold", "compile-warm"}:
                    if not (plans / "beacon-content.splan").is_file():
                        phase.update(state="fail", exit=1, result="Plan output missing")
                if key == "content":
                    expected = {"BeaconCourse.umap", "Beacon.uasset", "BP_BeaconMarker.uasset", "BeaconChime.uasset"}
                    published = {p.name for line in out.read_text().splitlines() if (p := Path(line)).is_file() and p.stat().st_size}
                    if not expected <= published:
                        phase.update(state="fail", exit=1, result="Missing " + ", ".join(sorted(expected - published)))
                if key in {"package-cold", "package-warm"}:
                    package = Path(env["BEACON_RUN_PACKAGE"])
                    outputs = out.read_text().splitlines()
                    if str(package) in outputs and package.is_dir():
                        phase["package"] = str(package)
                    else:
                        phase.update(state="fail", exit=1, result="Native package directory missing")
            print(f"{label}: {phase['result']} in {phase['seconds']:.3f} s", flush=True)
            publish()
            if phase["state"] == "fail":
                result_code = phase["exit"] or 1
                if key in {"init", "seed", "chime", "compile-cold"}:
                    break
    finally:
        report["running"] = False
        for key, reason in platform.items():
            report["cases"][key] = {"state": "unavailable", "result": reason}
        publish()
        print(work / "report.json", flush=True)
    return result_code


def run_ide(arguments):
    parser = argparse.ArgumentParser(description="Replay the IDE protocol on a copy of the Beacon Run project.")
    parser.add_argument("syntax", nargs="?", choices=SYNTAXES, default="kotlin")
    parser.add_argument("--runner", type=Path, required=True, help="Shared Sarga IDE replay runner")
    parser.add_argument("--identity", type=Path, required=True)
    parser.add_argument("--reports", type=Path, required=True)
    parser.add_argument("--blender-settings", type=Path, required=True)
    parser.add_argument("--native-run", type=Path, help="Report from a completed Beacon run on the selected SDK")
    parser.add_argument("--operation", action="append", default=[])
    options = parser.parse_args(arguments)
    if options.reports.resolve().is_relative_to(ROOT):
        parser.error("Choose a reports directory outside the Beacon Run checkout.")
    if options.syntax == "java":
        parser.error("Use cli-replay.py java for the Java game. The shared IDE fixture uses the Kotlin project.")
    source_project = ROOT / options.syntax
    project = source_project
    native = []
    if options.native_run:
        report = options.native_run.resolve()
        replay_root = WORKSPACE / "cli-replay"
        if report.name != "report.json" or report.parent.parent != replay_root:
            parser.error("Select a report.json from the external Beacon Run cli-replay directory.")
        if not report.is_file():
            parser.error("The selected Beacon Run report does not exist.")
        selected = json.loads(report.read_text())["runs"][0]
        sdk = Path(os.environ.get("SARGA_REPLAY_SDK", Path.home() / ".local/lib/sarga/current"))
        revision = json.loads((sdk / "local-install.json").read_text())["sourceRevision"]
        prerequisites = ("compile-cold", "content", "automation")
        if selected["running"] or selected["revision"] != revision or any(
                selected["cases"].get(key, {}).get("state") != "pass" for key in prerequisites):
            parser.error("The native fixture requires a completed run on this SDK with passing compile, content and Automation.")
        project = report.parent / "project"
        if not all((project / NATIVE_PROJECT / directory).is_dir() for directory in ("Content", "Binaries")):
            parser.error("The completed Beacon run is missing its native content or editor binaries.")
        native += ["--prepare-native-pipeline",
            "--beacon-matrix-source", str(IDE_FIXTURES / "BeaconCourseMatrix.sarga")]
        packaged = selected["cases"].get("package-cold", {})
        if packaged.get("state") == "pass" and packaged.get("receipt"):
            receipt = Path(packaged["receipt"]).resolve()
            if receipt.is_relative_to(project) and receipt.is_file():
                native += ["--beacon-package-receipt", str(receipt)]
        for case in ("CheckpointOrder", "CourseWorld", "MultiplayerCourse"):
            native += ["--native-case", f"BeaconRun.Gameplay.{case}"]
    creative = options.reports / "course-preview"
    shutil.copytree(IDE_FIXTURES / "course-preview", creative, dirs_exist_ok=True)
    boards = creative / "boards/src/main"
    (boards / "storyboards").mkdir(parents=True, exist_ok=True)
    (boards / "resources").mkdir(parents=True, exist_ok=True)
    for name in ("library.json", "route.json"):
        shutil.copy2(ROUTE_BOARD / name, boards / "storyboards" / name)
    shutil.copy2(ROUTE_BOARD / "media/course.png", boards / "resources/course.png")
    command = [sys.executable, str(options.runner), "--project", str(project),
        "--identity", str(options.identity), "--target", ":beacon-content",
        "--source", str(COURSE_SOURCE), "--pipeline", ":beacon-tests",
        "--reports", str(options.reports), "--blender-settings", str(options.blender_settings),
        "--beacon-creative-fixtures", str(creative), *native]
    for operation in options.operation:
        command += ["--operation", operation]
    return subprocess.call(command)


if __name__ == "__main__":
    raise SystemExit(run_ide(sys.argv[2:]) if sys.argv[1:2] == ["ide"] else run())
