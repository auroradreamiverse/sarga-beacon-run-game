#!/usr/bin/env python3
"""Replay Beacon Run with the active home SDK and retain native evidence."""
import argparse
from datetime import datetime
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
from urllib.parse import parse_qs, urlsplit
from urllib.request import ProxyHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]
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
    project.mkdir()
    (project / "replay-output").mkdir()
    if args.syntax == "java":
        shutil.copy2(args.project / "sarga.project.json", project / "sarga.project.json")
        shutil.copytree(args.project / "src", project / "src")
        return project, os.environ.copy()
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
    }
    return project, env


def install_project_scaffold(starter, project):
    for name in ("sarga.build.json", "settings.gradle.kts", "build.gradle.kts", "gradle.properties",
                 "settings-gradle.lockfile", "gradle.lockfile", "gradle", "gradlew", "gradlew.bat"):
        source = starter / name
        if source.is_dir():
            shutil.copytree(source, project / name, dirs_exist_ok=True)
        elif source.is_file():
            shutil.copy2(source, project / name)


def verify_view(log):
    text = log.read_text()
    line = next((line[6:].strip() for line in text.splitlines() if line.startswith("Open: http://127.0.0.1:")), None)
    if line is None:
        return False
    url = urlsplit(line)
    if url.scheme != "http" or url.netloc != f"127.0.0.1:{url.port}" or url.port is None:
        raise ValueError("The viewer advertised an unexpected host.")
    token, = parse_qs(url.fragment)["access_token"]
    opener = build_opener(ProxyHandler({}))

    def request(endpoint, method="GET"):
        return opener.open(Request(f"http://{url.netloc}/{endpoint}",
            headers={"Authorization": f"Bearer {token}"}, method=method), timeout=5)

    try:
        with request("api/session") as response:
            session = json.load(response)
        assert {"id": "sarga.project.viewer", "version": 1} in session["capabilities"]
        with request("api/snapshot?limit=1") as response:
            assert json.load(response)["projection"]["view"] == "catalogue"
        for asset in ("style.css", "viewer.css", "app.js", "sarga-logo.png"):
            with request(asset) as response:
                assert response.read(1), asset
    finally:
        try:
            request("api/session", "DELETE").close()
        finally:
            log.write_text(re.sub(r"(access_token=)[\w.%+~-]+", r"\1[redacted]", log.read_text()))
    return True


def command_matrix(args, work, project, env, sdk_project):
    launcher = str(args.sdk)
    plans = project / "build/replay/plans"
    archive = project / "build/replay/BeaconRun.jar"
    authored = project / "src/main/sarga/beaconrun/BeaconRun.sarga"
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
    case("view-help", "sarga view --help", "view", "--help")
    if args.syntax == "java":
        pair("compile-java", "sarga compile Java starter", "compile", project / "src/main/java",
             "--dialect", "java", "--output", plans)
        return plans, ordered
    case("init", "sarga init", "init", sdk_project)
    ordered.append(("seed", "Generate Blender source prop", "", [str(args.blender), "--background", "--factory-startup",
        "--python-exit-code", "31", "--python", str(args.project / "tools/create-beacon.py"), "--", env["BEACON_RUN_BLEND"]]))
    ordered.append(("chime", "Generate checkpoint chime", "", [sys.executable, str(args.project / "tools/create-chime.py"), env["BEACON_RUN_CHIME"]]))
    pair("compile", "sarga compile src/main/sarga", "compile", project / "src/main/sarga", "--output", plans)
    pair("compile-source", "sarga compile BeaconRun.sarga", "compile", authored, "--output", work / "source-plans")
    pair("compile-jar", "sarga compile --target :beacon-package --jar", "compile", "--target", ":beacon-package", "--jar", archive)
    pair("convert", "sarga convert --pipeline", "convert", "--pipeline", pipeline,
         "--to", "sarga", "--output", project / "replay-output/beacon-package.sarga")
    pair("resolve", "sarga resolve", "resolve")
    pair("inspect", "sarga inspect --target :beacon-content", "inspect", "--target", ":beacon-content")
    case("content", "sarga run beacon-content.splan", "run", plans / "beacon-content.splan")
    pair("package", "sarga run beacon-package.splan", "run", plans / "beacon-package.splan")
    case("launch", "sarga run beacon-launch.splan", "run", plans / "beacon-launch.splan")
    pair("view", "sarga view", "view")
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
    parser.add_argument("--sdk", type=Path, default=Path.home() / ".local/bin/sarga")
    parser.add_argument("--blender", type=Path)
    parser.add_argument("--blender-settings", type=Path)
    parser.add_argument("--dashboard", type=Path)
    parser.add_argument("--through", choices=("compile", "content", "package", "launch", "automation"))
    args = parser.parse_args()
    args.project = ROOT / args.syntax
    if args.print_project:
        print(args.project)
        return 0
    if args.syntax == "kotlin" and not (args.blender and args.blender_settings):
        parser.error("The Kotlin replay requires --blender and --blender-settings.")
    if args.syntax == "java" and args.through not in (None, "compile"):
        parser.error("The Java starter currently supports replay through compilation.")
    args.through = args.through or ("compile" if args.syntax == "java" else "automation")
    args.sdk = args.sdk.absolute()
    receipt_path = args.sdk.parent.parent / "local-install.json"
    if args.sdk == Path.home() / ".local/bin/sarga":
        receipt_path = Path.home() / ".local/lib/sarga/current/local-install.json"
    receipt = json.loads(receipt_path.read_text())
    run_id = datetime.now().astimezone().strftime("%Y%m%dT%H%M%S%z")
    reports = ROOT / "build/cli-replay"
    if args.syntax == "java":
        reports /= "java"
    work = reports / run_id
    work.mkdir(parents=True)
    project, env = configure(args, work)
    sdk_project = work / "sdk-project"
    plans, ordered = command_matrix(args, work, project, env, sdk_project)
    compile_end = "compile-java-warm" if args.syntax == "java" else "compile-warm"
    ending = {"compile": compile_end, "package": "package-warm"}.get(args.through, args.through)
    cut = next(i+1 for i, stage in enumerate(ordered) if stage[0] == ending)
    selected = ordered[:cut]
    report = {"id": run_id, "revision": receipt["sourceRevision"], "syntax": args.syntax, "running": True, "cases": {}}
    dashboard_key = "replayJava" if args.syntax == "java" else "replay"
    platform = PLATFORM if args.syntax == "kotlin" else {}
    history = []
    if args.dashboard:
        expected_cases = {key for key, *_ in selected} | platform.keys()
        terminal = {"pass", "fail", "unavailable"}
        history = [r for r in json.loads(args.dashboard.read_text()).get(dashboard_key, {}).get("runs", [])
                   if not r.get("running")
                   and all(r["cases"].get(key, {}).get("state") in terminal for key in expected_cases)
                   and any(r["cases"][key]["state"] == "pass" for key in expected_cases)]
    cases = [[case, label, phase] for case, label, phase, _ in selected]
    cases += [[key, "Platform qualification · " + key, ""] for key in platform]

    def publish():
        snapshot = {"project": "Beacon Run", "syntax": args.syntax, "through": args.through,
                    "runs": [report, *history[:2]], "cases": cases}
        write_json(work / "report.json", snapshot)
        if args.dashboard:
            batch = json.loads(args.dashboard.read_text())
            batch[dashboard_key] = snapshot
            write_json(args.dashboard, batch)

    result_code = 0
    try:
        for key, label, _, cmd in selected:
            out, err = work / (key + ".log"), work / (key + ".stderr.log")
            viewer = key in {"view-cold", "view-warm"}
            if viewer and "SARGA_VIEW_NO_BROWSER" not in (work / "view-help.log").read_text():
                reason = "The selected SDK lacks headless viewer support."
                report["cases"][key] = {"state": "unavailable", "result": reason}
                print(f"{label}: {reason}", flush=True)
                publish()
                continue
            command_env = env | {"SARGA_VIEW_NO_BROWSER": "1"} if viewer else env
            viewer_verified = False
            phase = {"state": "running", "seconds": 0.0, "command": shlex.join(cmd)}
            report["cases"][key] = phase
            publish()
            start = monotonic()
            with out.open("w") as stdout, err.open("w") as stderr:
                child = subprocess.Popen(cmd, cwd=project, env=command_env, stdout=stdout, stderr=stderr,
                                         start_new_session=True)
                try:
                    while True:
                        try:
                            code = child.wait(timeout=0.25 if viewer else 5)
                            break
                        except subprocess.TimeoutExpired:
                            phase["seconds"] = monotonic() - start
                            if viewer:
                                try:
                                    if verify_view(out):
                                        viewer_verified = True
                                        code = child.wait(timeout=15)
                                        break
                                    if phase["seconds"] > 30:
                                        raise TimeoutError("The project viewer did not advertise its local address.")
                                except Exception as failure:
                                    print(f"Viewer proof failed: {failure}", file=stderr, flush=True)
                                    os.killpg(child.pid, signal.SIGTERM)
                                    child.wait(timeout=15)
                                    code = 1
                                    break
                            publish()
                except BaseException:
                    os.killpg(child.pid, signal.SIGTERM)
                    child.wait()
                    raise
            if viewer and code == 0 and not viewer_verified:
                with err.open("a") as stderr:
                    print("Viewer exited before the headless HTTP check completed.", file=stderr)
                code = 1
            phase.update(state="pass" if code == 0 else "fail", exit=code, seconds=monotonic() - start,
                         result="PASSED" if code == 0 else "FAILED", stdout=str(out), stderr=str(err))
            if code == 0:
                if key == "init":
                    install_project_scaffold(sdk_project, project)
                if key in {"compile-cold", "compile-warm"}:
                    expected = [plans / f"beacon-{name}.splan" for name in ("content", "package", "launch", "automation")]
                    if not all(p.is_file() for p in expected):
                        phase.update(state="fail", exit=1, result="Plan output missing")
                if key in {"compile-java-cold", "compile-java-warm"}:
                    sample_class = plans / "beaconrun/BeaconJavaSample.class"
                    if not sample_class.is_file():
                        phase.update(state="fail", exit=1, result="Java class output missing")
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
                if key in {"init", "seed", "chime", "compile-cold", "compile-java-cold"}:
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
    if options.syntax == "java":
        parser.error("The Java starter has no native Beacon Run IDE fixtures yet. Use cli-replay.py java.")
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
        sdk = Path(os.environ.get("SARGA_REPLAY_SDK", Path.home() / ".local/lib/sarga/current"))
        revision = json.loads((sdk / "local-install.json").read_text())["sourceRevision"]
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
    command = [sys.executable, str(options.runner), "--project", str(project),
        "--identity", str(options.identity), "--target", ":beacon-content",
        "--source", "src/main/sarga/beaconrun/BeaconRun.sarga", "--pipeline", ":beacon-tests",
        "--reports", str(options.reports), "--blender-settings", str(options.blender_settings),
        "--beacon-creative-fixtures", str(source_project / "tools/ide-fixtures/creative"), *native]
    for operation in options.operation:
        command += ["--operation", operation]
    return subprocess.call(command)


if __name__ == "__main__":
    raise SystemExit(run_ide(sys.argv[2:]) if sys.argv[1:2] == ["ide"] else run())
