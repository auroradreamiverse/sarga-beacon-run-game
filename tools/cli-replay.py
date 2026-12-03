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
PLAN_SOURCE = ROOT / "src/main/sarga"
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
    for name in ("BeaconRun.uproject", "sarga.project.json", "sarga.run.json"):
        shutil.copy2(ROOT / name, project / name)
    for name in ("Config", "Source"):
        shutil.copytree(ROOT / name, project / name)
    shutil.copy2(args.blender_settings, project / "blender-package.local.properties")
    env = os.environ | {
        "BEACON_RUN_UPROJECT": str(project / "BeaconRun.uproject"),
        "BEACON_RUN_BLEND": str(work / "Beacon.blend"),
        "BEACON_RUN_CHIME": str(work / "BeaconChime.wav"),
    }
    return project, env


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk", type=Path, default=Path.home() / ".local/bin/sarga")
    parser.add_argument("--blender", type=Path, required=True)
    parser.add_argument("--blender-settings", type=Path, required=True)
    parser.add_argument("--dashboard", type=Path)
    parser.add_argument("--through", choices=("compile", "content", "package", "launch", "automation"),
                        default="automation")
    args = parser.parse_args()
    args.sdk = args.sdk.absolute()
    receipt_path = args.sdk.parent.parent / "local-install.json"
    if args.sdk == Path.home() / ".local/bin/sarga":
        receipt_path = Path.home() / ".local/lib/sarga/current/local-install.json"
    receipt = json.loads(receipt_path.read_text())
    run_id = datetime.now().astimezone().strftime("%Y%m%dT%H%M%S%z")
    work = ROOT / "build/cli-replay" / run_id
    work.mkdir(parents=True)
    project, env = configure(args, work)
    plans = work / "plans"
    sdk_project = work / "sdk-project"
    ordered = (
        ("init", "sarga init for Beacon Run", "", [str(args.sdk), "init", str(sdk_project)]),
        ("seed", "Generate Blender source prop", "", [str(args.blender), "--background", "--factory-startup",
            "--python-exit-code", "31", "--python", str(ROOT / "tools/create-beacon.py"), "--", env["BEACON_RUN_BLEND"]]),
        ("chime", "Generate checkpoint chime", "", [sys.executable, str(ROOT / "tools/create-chime.py"), env["BEACON_RUN_CHIME"]]),
        ("compile", "sarga compile src/main/sarga", "cold", [str(args.sdk), "compile", str(PLAN_SOURCE), "--output", str(plans)]),
        ("compile-warm", "sarga compile src/main/sarga", "warm", [str(args.sdk), "compile", str(PLAN_SOURCE), "--output", str(plans)]),
        ("content", "sarga run beacon-content.splan", "", [str(args.sdk), "run", str(plans / "beacon-content.splan")]),
        ("package", "sarga run beacon-package.splan", "", [str(args.sdk), "run", str(plans / "beacon-package.splan")]),
        ("compile-launch", "sarga compile with packaged build receipt", "", [str(args.sdk), "compile", str(PLAN_SOURCE), "--output", str(plans)]),
        ("launch", "sarga run beacon-launch.splan", "", [str(args.sdk), "run", str(plans / "beacon-launch.splan")]),
        ("automation", "sarga run beacon-automation.splan", "", [str(args.sdk), "run", str(plans / "beacon-automation.splan")]),
    )
    cut = next(i+1 for i, stage in enumerate(ordered)
               if stage[0] == ("compile-warm" if args.through == "compile" else args.through))
    selected = ordered[:cut]
    report = {"id": run_id, "revision": receipt["sourceRevision"], "running": True, "cases": {}}
    history = []
    if args.dashboard:
        history = [r for r in json.loads(args.dashboard.read_text()).get("replay", {}).get("runs", [])
                   if not r.get("running") and any(c.get("state") == "pass" for c in r["cases"].values())
                   and not any(c.get("state") == "fail" for c in r["cases"].values())]
    cases = [[case, label, phase] for case, label, phase, _ in selected]
    cases += [[key, "Platform qualification · " + key, ""] for key in PLATFORM]

    def publish():
        snapshot = {"project": "Beacon Run", "runs": [report, *history[:2]], "cases": cases}
        write_json(work / "report.json", snapshot)
        if args.dashboard:
            batch = json.loads(args.dashboard.read_text())
            batch["replay"] = snapshot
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
                    shutil.copy2(sdk_project / "sarga.build.json", project / "sarga.build.json")
                if key == "compile-warm":
                    expected = [plans / f"beacon-{name}.splan" for name in ("content", "package", "launch", "automation")]
                    if not all(p.is_file() for p in expected):
                        phase.update(state="fail", exit=1, result="Plan output missing")
                if key == "content":
                    expected = {"BeaconCourse.umap", "Beacon.uasset", "BP_BeaconMarker.uasset", "BeaconChime.uasset"}
                    published = {p.name for line in out.read_text().splitlines() if (p := Path(line)).is_file() and p.stat().st_size}
                    if not expected <= published:
                        phase.update(state="fail", exit=1, result="Missing " + ", ".join(sorted(expected - published)))
                if key == "package":
                    outputs = [Path(line) for line in out.read_text().splitlines() if line.endswith("BeaconRun-build.json")]
                    if len(outputs) == 1 and outputs[0].is_file():
                        env["BEACON_RUN_BUILD_RECEIPT"] = str(outputs[0])
                        phase["receipt"] = str(outputs[0])
                    else:
                        phase.update(state="fail", exit=1, result="Native package receipt missing")
            print(f"{label}: {phase['result']} in {phase['seconds']:.3f} s", flush=True)
            publish()
            if phase["state"] == "fail":
                result_code = phase["exit"] or 1
                break
    finally:
        report["running"] = False
        for key, reason in PLATFORM.items():
            report["cases"][key] = {"state": "unavailable", "result": reason}
        publish()
        print(work / "report.json", flush=True)
    return result_code


if __name__ == "__main__":
    raise SystemExit(run())
