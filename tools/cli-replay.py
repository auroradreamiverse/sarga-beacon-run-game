#!/usr/bin/env python3
"""Replay Beacon Run with the selected Sarga SDK and retain native evidence."""
import argparse
from contextlib import contextmanager
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import signal
import subprocess
import sys
from tempfile import NamedTemporaryFile
from time import monotonic
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parents[1]
SYNTAXES = ("kotlin", "java")
AUTOMATION_CASES = {"content"} | {
    f"{key}-{phase}"
    for key in ("package", "run-jar", "run-class-package", "pipeline-package")
    for phase in ("cold", "warm")
}
MUTEX_WAIT = re.compile(r"Still waiting for Mutex\. ([0-9]+) seconds has passed")
COMMAND_TIME = re.compile(r"(Build|Cook|Stage|Package|Archive) command time:\s*([0-9]+(?:[.,][0-9]+)?) s")
UAT_TIME = re.compile(r"AutomationTool executed for ([0-9]+)h ([0-9]+)m ([0-9]+)s")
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


def select_sdk(path):
    selected = path.resolve(strict=True)
    if selected.is_dir():
        installation = selected
        selected = (installation / "bin/sarga").resolve(strict=True)
    elif selected.parts[-4:] == ("Sarga.app", "Contents", "MacOS", "Sarga"):
        installation = selected.parents[3]
    else:
        installation = selected.parent.parent
    launcher = installation / "bin/sarga"
    if launcher.resolve(strict=True) != selected or not selected.is_file() or not os.access(selected, os.X_OK):
        raise ValueError(f"{path} does not select an executable Sarga installation")
    receipt = json.loads((installation / "local-install.json").read_text())
    return launcher, receipt


def sdk_tool_state(launcher):
    workspace = launcher.parents[2]
    local = workspace / ".local/share/sarga"
    if (local / "installed-tools.json").is_file():
        return local, f'-Duser.home="{workspace}"'
    return Path.home() / ".local/share/sarga", None


def configure(args, work, name="project"):
    project = work / name
    project.mkdir()
    (project / "replay-output").mkdir()
    for name in ("BeaconRun.uproject", "sarga.project.json", "sarga.run.json"):
        shutil.copy2(args.project / name, project / name)
    for name in ("Config", "Source", "src"):
        shutil.copytree(args.project / name, project / name)
    shutil.copy2(args.blender_settings, project / "blender-package.local.properties")
    env = os.environ | {
        "BEACON_RUN_UPROJECT": str(project / "BeaconRun.uproject"),
        "BEACON_RUN_BUILD_RECEIPT": str(project / "build/replay/BeaconRun-build.json"),
        "BEACON_RUN_BLEND": str(work / "Beacon.blend"),
        "BEACON_RUN_CHIME": str(work / "BeaconChime.wav"),
        "BEACON_RUN_GAUNTLET_PRIOR": str(project / "build/replay/BeaconRun-gauntlet.json"),
        "PYTHONDONTWRITEBYTECODE": "1",
        "SARGA_BUILD_TRACE": "1",
    }
    return project, env


def compile_target_outputs(plan):
    archive = plan.with_suffix(".jar")
    try:
        with ZipFile(archive) as code:
            if not any(member.endswith(".class") for member in code.namelist()):
                raise ValueError(f"No JVM classes in {archive.name}")
        if plan.stat().st_size == 0:
            raise ValueError(f"Empty plan {plan.name}")
        digests = {}
        for file in (archive, plan):
            with file.open("rb") as stream:
                digests[file.name] = hashlib.file_digest(stream, "sha256").hexdigest()
        return digests
    except (OSError, BadZipFile) as failure:
        raise ValueError(f"Named-target output unavailable: {failure}") from failure


def install_project_scaffold(starter, project):
    for name in ("sarga.build.json", "settings.gradle.kts", "build.gradle.kts", "gradle.properties",
                 "settings-gradle.lockfile", "gradle.lockfile", "gradle", "gradlew", "gradlew.bat"):
        source = starter / name
        if source.is_dir():
            shutil.copytree(source, project / name, dirs_exist_ok=True)
        elif source.is_file():
            shutil.copy2(source, project / name)


def automation_lock_path(state_directory, sdk_revision):
    registry = json.loads((state_directory / "installed-tools.json").read_text())
    if registry["release"]["sourceRevision"] != sdk_revision:
        raise ValueError("The Unreal registration must belong to the selected replay SDK revision.")
    engines = [profile["tool"] for profile in registry["profileRegistrations"].values()
               if profile["tool"]["tool"] == "unreal"]
    if len(engines) != 1:
        raise ValueError("Register exactly one Unreal installation for the Beacon Run replay.")
    location = Path(engines[0]["location"]).resolve(strict=True)
    engine = location / "Engine" if (location / "Engine").is_dir() else location
    assembly = (engine / "Binaries/DotNET/AutomationTool/AutomationTool.dll").resolve(strict=True)
    identity = hashlib.sha256(str(assembly).upper().encode()).hexdigest()
    locks = state_directory / "replay-locks"
    locks.mkdir(mode=0o700, exist_ok=True)
    return locks / f"unreal-{identity}.lock"


@contextmanager
def automation_turn(lock_path):
    if lock_path is None:
        yield 0.0
        return
    import fcntl
    started = monotonic()
    with lock_path.open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield monotonic() - started


def unreal_log_paths(project):
    runs = project / "build/sarga/run"
    return set(runs.glob("execution-*/native-*/unreal-*-stdout.log"))


def unreal_timings(logs):
    mutex_wait = 0
    sdk_verification = 0
    sdk_duration_recorded = False
    contention = False
    operations = {}
    for log in sorted(logs):
        wait_in_log = 0
        is_sdk_check = log.name == "unreal-sdk-stdout.log"
        with log.open(errors="replace") as stream:
            for line in stream:
                if "Waiting for other UAT to finish" in line:
                    contention = True
                if wait := MUTEX_WAIT.search(line):
                    wait_in_log = max(wait_in_log, int(wait[1]))
                if is_sdk_check and (duration := UAT_TIME.search(line)):
                    hours, minutes, seconds = map(int, duration.groups())
                    sdk_verification += hours * 3600 + minutes * 60 + seconds
                    sdk_duration_recorded = True
                if match := COMMAND_TIME.search(line):
                    key = match[1].lower()
                    operations[key] = operations.get(key, 0) + float(match[2].replace(",", "."))
        mutex_wait += wait_in_log
    evidence = {"mutexWaitLowerBoundSeconds": mutex_wait, "mutexContentionObserved": contention,
                "commandSeconds": operations, "logs": [str(log) for log in sorted(logs)]}
    if sdk_duration_recorded:
        evidence["sdkVerificationSecondsIncludingMutex"] = sdk_verification
    return evidence


def command_matrix(args, work, project, env, sdk_project):
    launcher = str(args.sdk)
    plans = project / "build/replay/plans"
    archive = project / "build/replay/BeaconRun.jar"
    sources = project / "src/main/sarga"
    pipeline = project / "src/main/pipelines/beacon-package.yaml"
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
    ordered.append(("seed", "Generate Blender source prop", "", [str(args.blender), "--background", "--factory-startup",
        "--python-exit-code", "31", "--python", str(ROOT / "kotlin/tools/create-beacon.py"), "--", env["BEACON_RUN_BLEND"]]))
    ordered.append(("chime", "Generate checkpoint chime", "", [sys.executable, str(ROOT / "kotlin/tools/create-chime.py"), env["BEACON_RUN_CHIME"]]))
    dialect = ("--dialect", args.syntax)
    pair("compile", "sarga compile src/main/sarga", "compile", sources, *dialect, "--output", plans)
    pair("compile-source", "sarga compile src/main/sarga/beaconrun", "compile", sources / "beaconrun",
         *dialect, "--output", work / "source-plans")
    pair("compile-target", "sarga compile --target :beacon-content", "compile", "--target", ":beacon-content",
         "--output", work / "named-target" / "beacon-content.splan")
    pair("compile-jar", "sarga compile --target :beacon-package --jar", "compile", "--target", ":beacon-package", "--jar", archive)
    pair("convert", "sarga convert --pipeline", "convert", "--pipeline", pipeline,
         "--to", "sarga", "--output", project / "replay-output/beacon-package.sarga")
    pair("resolve", "sarga resolve", "resolve")
    pair("inspect", "sarga inspect --target :beacon-content", "inspect", "--target", ":beacon-content")
    case("content", "sarga run beacon-content.splan", "run", plans / "beacon-content.splan")
    pair("package", "sarga run beacon-package.splan", "run", plans / "beacon-package.splan")
    case("launch", "sarga run beacon-launch.splan", "run", plans / "beacon-launch.splan")
    pair("run-class-test", "sarga run -class beaconrun.BeaconAutomation", "run", "-class", "beaconrun.BeaconAutomation")
    pair("run-jar", "sarga run -jar BeaconRun.jar", "run", "-jar", archive)
    pair("run-class-package", "sarga run -class beaconrun.BeaconPackage", "run", "-class", "beaconrun.BeaconPackage")
    pair("pipeline-package", "sarga run -pipeline :beacon-package", "run", "-pipeline", ":beacon-package")
    pair("pipeline-tests", "sarga run -pipeline :beacon-tests", "run", "-pipeline", ":beacon-tests")
    case("automation", "sarga run beacon-automation.splan", "run", plans / "beacon-automation.splan")
    return plans, ordered

def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("syntax", nargs="?", choices=SYNTAXES, default="kotlin")
    parser.add_argument("--print-project", action="store_true", help="Print the selected project root and exit")
    parser.add_argument("--sdk", type=Path, help="SDK installation directory or executable launcher")
    parser.add_argument("--blender", type=Path)
    parser.add_argument("--blender-settings", type=Path)
    parser.add_argument("--dashboard", type=Path)
    parser.add_argument("--reports", type=Path, help="Override the local report directory")
    parser.add_argument("--through", choices=("compile", "source-compile", "content", "package", "launch", "automation"))
    args = parser.parse_args()
    args.project = ROOT / args.syntax
    if args.print_project:
        print(args.project)
        return 0
    if args.sdk is None:
        parser.error("Pass --sdk with the Sarga installation directory or executable launcher.")
    if not (args.blender and args.blender_settings):
        parser.error("The replay requires --blender and --blender-settings for either dialect.")
    args.through = args.through or "automation"
    try:
        args.sdk, receipt = select_sdk(args.sdk)
    except (OSError, ValueError) as failure:
        parser.error(str(failure))
    run_id = datetime.now().astimezone().strftime("%Y%m%dT%H%M%S%z")
    reports = args.reports or ROOT / "build/cli-replay"
    if args.syntax == "java":
        reports /= "java"
    work = reports / run_id
    work.mkdir(parents=True)
    project, env = configure(args, work)
    target_project, target_env = configure(args, work, "target-compile-project")
    tool_state, java_account = sdk_tool_state(args.sdk)
    if java_account:
        for environment in (env, target_env):
            environment["JAVA_TOOL_OPTIONS"] = " ".join(
                filter(None, (environment.get("JAVA_TOOL_OPTIONS"), java_account))
            )
    sdk_project = work / "sdk-project"
    plans, ordered = command_matrix(args, work, project, env, sdk_project)
    ending = {"compile": "compile-warm", "source-compile": "compile-source-warm",
              "package": "package-warm"}.get(args.through, args.through)
    cut = next(i+1 for i, stage in enumerate(ordered) if stage[0] == ending)
    selected = ordered[:cut]
    lock_path = None
    if any(key in AUTOMATION_CASES for key, *_ in selected):
        try:
            lock_path = automation_lock_path(tool_state, receipt["sourceRevision"])
        except (OSError, ValueError, KeyError) as failure:
            parser.error(str(failure))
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
    target_outputs = None
    target_plan = work / "named-target/beacon-content.splan"
    try:
        for key, label, _, cmd in selected:
            out, err = work / (key + ".log"), work / (key + ".stderr.log")
            uses_automation = key in AUTOMATION_CASES
            selected_target = key.startswith("compile-target-")
            cwd, command_env = (target_project, target_env) if selected_target else (project, env)
            phase = {"state": "running", "seconds": 0.0, "command": shlex.join(cmd), "workingDirectory": str(cwd)}
            if selected_target:
                phase["cacheCondition"] = "empty project cache" if key.endswith("-cold") else "same named-target project"
            if uses_automation:
                phase["result"] = "Waiting for the replay AutomationTool slot"
            if selected_target and key.endswith("-warm"):
                target_plan.unlink(missing_ok=True)
                target_plan.with_suffix(".jar").unlink(missing_ok=True)
            report["cases"][key] = phase
            publish()
            with automation_turn(lock_path if uses_automation else None) as replay_wait:
                if uses_automation:
                    phase.update(result="RUNNING", replayWaitSeconds=replay_wait)
                    publish()
                    previous_logs = unreal_log_paths(project)
                start = monotonic()
                with out.open("w") as stdout, err.open("w") as stderr:
                    child = subprocess.Popen(cmd, cwd=cwd, env=command_env, stdout=stdout, stderr=stderr,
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
                elapsed = monotonic() - start
                if uses_automation:
                    phase["unreal"] = unreal_timings(unreal_log_paths(project) - previous_logs)
            phase.update(state="pass" if code == 0 else "fail", exit=code, seconds=elapsed,
                         result="PASSED" if code == 0 else "FAILED", stdout=str(out), stderr=str(err))
            if code == 0:
                if key == "init":
                    install_project_scaffold(sdk_project, project)
                    install_project_scaffold(sdk_project, target_project)
                if key in {"compile-cold", "compile-warm"}:
                    expected = [plans / f"beacon-{name}.splan" for name in ("content", "package", "launch", "automation")]
                    if not all(p.is_file() for p in expected):
                        phase.update(state="fail", exit=1, result="Plan output missing")
                if key.startswith("compile-source-"):
                    output = work / "source-plans"
                    if not all(path.is_file() for path in (output / "beacon-content.splan", output / "beaconrun/BeaconContent.class")):
                        phase.update(state="fail", exit=1, result="Selected source class or plan missing")
                if selected_target:
                    try:
                        summary = compile_target_outputs(target_plan)
                        phase["outputsSha256"] = summary
                        if key.endswith("-cold"):
                            target_outputs = summary
                        elif target_outputs != summary:
                            raise ValueError("Warm compile did not reproduce the cold classes and plan")
                    except ValueError as failure:
                        phase.update(state="fail", exit=1, result=str(failure))
                if key == "content":
                    expected = {"BeaconCourse.umap", "Beacon.uasset", "BP_BeaconMarker.uasset", "BeaconChime.uasset"}
                    published = {p.name for line in out.read_text().splitlines() if (p := Path(line)).is_file() and p.stat().st_size}
                    if not expected <= published:
                        phase.update(state="fail", exit=1, result="Missing " + ", ".join(sorted(expected - published)))
                if key == "package-cold":
                    outputs = [Path(line) for line in out.read_text().splitlines() if line.endswith("BeaconRun-build.json")]
                    if len(outputs) == 1 and outputs[0].is_file():
                        shutil.copy2(outputs[0], env["BEACON_RUN_BUILD_RECEIPT"])
                        phase["receipt"] = str(outputs[0])
                    else:
                        phase.update(state="fail", exit=1, result="Native package receipt missing")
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
    parser.add_argument("--sdk", type=Path, required=True, help="SDK installation directory or executable launcher")
    parser.add_argument("--runner", type=Path, required=True, help="Shared Sarga IDE replay runner")
    parser.add_argument("--identity", type=Path, required=True)
    parser.add_argument("--reports", type=Path, required=True)
    parser.add_argument("--blender-settings", type=Path, required=True)
    parser.add_argument("--native-run", type=Path, help="Report from a completed Beacon run on the selected SDK")
    parser.add_argument("--operation", action="append", default=[])
    options = parser.parse_args(arguments)
    try:
        launcher, sdk_receipt = select_sdk(options.sdk)
    except (OSError, ValueError) as failure:
        parser.error(str(failure))
    source_project = ROOT / options.syntax
    project = source_project
    native = []
    if options.native_run:
        report = options.native_run.resolve()
        replay_root = (ROOT / "build/cli-replay").resolve()
        if report.name != "report.json" or report.parent.parent != replay_root:
            parser.error("Select a report.json from Beacon Run's build/cli-replay.")
        if not report.is_file():
            parser.error("The selected Beacon Run report does not exist.")
        selected = json.loads(report.read_text())["runs"][0]
        revision = sdk_receipt["sourceRevision"]
        prerequisites = ("compile-cold", "content", "automation")
        if selected["running"] or selected["revision"] != revision or any(
                selected["cases"].get(key, {}).get("state") != "pass" for key in prerequisites):
            parser.error("The native fixture requires a completed run on this SDK with passing compile, content and Automation.")
        project = report.parent / "project"
        if not all((project / directory).is_dir() for directory in ("Content", "Binaries")):
            parser.error("The completed Beacon run is missing its native content or editor binaries.")
        native += ["--prepare-native-pipeline",
            "--beacon-matrix-source", str(source_project / "tools/ide-fixtures/BeaconCourseMatrix.sarga")]
        packaged = selected["cases"].get("package-cold", {})
        if packaged.get("state") == "pass" and packaged.get("receipt"):
            receipt = Path(packaged["receipt"]).resolve()
            if receipt.is_relative_to(project) and receipt.is_file():
                native += ["--beacon-package-receipt", str(receipt)]
        for case in ("CheckpointOrder", "CourseWorld", "MultiplayerCourse"):
            native += ["--native-case", f"BeaconRun.Gameplay.{case}"]
    source = "BeaconContent.sarga" if options.syntax == "java" else "BeaconRun.sarga"
    command = [sys.executable, str(options.runner), "--sdk", str(launcher), "--syntax", options.syntax,
        "--project", str(project), "--identity", str(options.identity), "--target", ":beacon-content",
        "--source", f"src/main/sarga/beaconrun/{source}", "--pipeline", ":beacon-tests",
        "--reports", str(options.reports), "--blender-settings", str(options.blender_settings), *native]
    creative = source_project / "tools/ide-fixtures/creative"
    if creative.is_dir():
        command += ["--beacon-creative-fixtures", str(creative)]
    for operation in options.operation:
        command += ["--operation", operation]
    return subprocess.call(command)


if __name__ == "__main__":
    raise SystemExit(run_ide(sys.argv[2:]) if sys.argv[1:2] == ["ide"] else run())
