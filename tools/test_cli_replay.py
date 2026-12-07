import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from zipfile import ZipFile


SCRIPT = Path(__file__).with_name("cli-replay.py")
SPEC = importlib.util.spec_from_file_location("beacon_replay", SCRIPT)
replay = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(replay)


class ReplaySdkSelectionTest(unittest.TestCase):
    def test_selects_workspace_root_or_aliased_launcher_and_reads_its_receipt(self):
        with TemporaryDirectory() as work:
            root = Path(work).resolve()
            sdk = root / "performance" / "sdk"
            native = sdk / "Sarga.app/Contents/MacOS/Sarga"
            native.parent.mkdir(parents=True)
            native.touch(mode=0o700)
            launcher = sdk / "bin/sarga"
            launcher.parent.mkdir()
            launcher.symlink_to(native)
            alias = root / "sarga"
            alias.symlink_to(native)
            receipt = {"sourceRevision": "performance-revision"}
            (sdk / "local-install.json").write_text(json.dumps(receipt))
            for path in (sdk, launcher, alias):
                with self.subTest(path=path):
                    self.assertEqual((launcher, receipt), replay.select_sdk(path))
            registry = sdk.parent / ".local/share/sarga"
            registry.mkdir(parents=True)
            (registry / "installed-tools.json").touch()
            self.assertEqual((registry, f'-Duser.home="{sdk.parent}"'), replay.sdk_tool_state(launcher))


class AutomationSchedulingTest(unittest.TestCase):
    def test_registered_engine_aliases_share_the_lock(self):
        with TemporaryDirectory() as work:
            root = Path(work).resolve()
            engine = root / "Install" / "Engine"
            assembly = engine / "Binaries/DotNET/AutomationTool/AutomationTool.dll"
            assembly.parent.mkdir(parents=True)
            assembly.touch()
            tool = {"tool": "unreal", "location": str(engine.parent)}
            registry = {"release": {"sourceRevision": "current"},
                        "profileRegistrations": {"local": {"tool": tool}}}
            receipt = root / "installed-tools.json"
            receipt.write_text(json.dumps(registry))
            first = replay.automation_lock_path(root, "current")
            tool["location"] = str(engine)
            receipt.write_text(json.dumps(registry))
            self.assertEqual(first, replay.automation_lock_path(root, "current"))
            with self.assertRaisesRegex(ValueError, "selected replay SDK revision"):
                replay.automation_lock_path(root, "old")

    def test_only_the_shared_engine_queues(self):
        child_code = """
import fcntl
import sys
from pathlib import Path

with Path(sys.argv[1]).open('a') as lock:
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print('queued')
    else:
        print('acquired')
"""
        with TemporaryDirectory() as work:
            engine = Path(work) / "engine.lock"
            other = Path(work) / "other.lock"
            def attempt(lock):
                return subprocess.check_output(
                    [sys.executable, "-c", child_code, str(lock)], text=True, timeout=5,
                ).strip()
            with replay.automation_turn(engine):
                self.assertEqual("queued", attempt(engine))
                self.assertEqual("acquired", attempt(other))
                with replay.automation_turn(None) as delay:
                    self.assertEqual(0, delay)
            self.assertEqual("acquired", attempt(engine))


class ReplayTimingTest(unittest.TestCase):
    def test_named_target_requires_both_the_plan_and_jvm_classes(self):
        with TemporaryDirectory() as work:
            plan = Path(work) / "beacon-content.splan"
            with ZipFile(plan.with_suffix(".jar"), "w") as archive:
                archive.writestr("beaconrun/BeaconRun.class", b"fixture code")
            with self.assertRaisesRegex(ValueError, "Named-target output unavailable"):
                replay.compile_target_outputs(plan)
            plan.write_bytes(b"fixture plan")
            first = replay.compile_target_outputs(plan)
            self.assertEqual({"beacon-content.jar", "beacon-content.splan"}, first.keys())
            plan.write_bytes(b"changed plan bytes")
            second = replay.compile_target_outputs(plan)
            self.assertEqual(first["beacon-content.jar"], second["beacon-content.jar"])
            self.assertNotEqual(first["beacon-content.splan"], second["beacon-content.splan"])

    def test_mutex_progress_is_a_bound_and_keeps_native_times_separate(self):
        with TemporaryDirectory() as work:
            log_dir = Path(work)
            sdk = log_dir / "unreal-sdk-stdout.log"
            build = log_dir / "unreal-tool-stdout.log"
            sdk.write_text("Waiting for other UAT to finish...\n"
                           "Still waiting for Mutex. 15 seconds has passed...\n"
                           "Still waiting for Mutex. 30 seconds has passed...\n"
                           "AutomationTool executed for 0h 0m 32s\n")
            build.write_text("Build command time: 12.57 s\n"
                             "Cook command time: 6,5 s\n"
                             "Package command time: 3.2 s\n")
            report = replay.unreal_timings({sdk, build})
            self.assertEqual(30, report["mutexWaitLowerBoundSeconds"])
            self.assertTrue(report["mutexContentionObserved"])
            self.assertEqual(32, report["sdkVerificationSecondsIncludingMutex"])
            self.assertEqual({"build": 12.57, "cook": 6.5, "package": 3.2}, report["commandSeconds"])

    def test_both_dialects_measure_the_same_cli_commands(self):
        project = Path("project")
        seed = {"BEACON_RUN_BLEND": "seed.blend", "BEACON_RUN_CHIME": "seed.wav"}
        cases = []
        for syntax in ("kotlin", "java"):
            args = SimpleNamespace(sdk=Path("sdk/sarga"), blender=Path("blender"), syntax=syntax)
            _, matrix = replay.command_matrix(args, Path("report"), project, seed, Path("starter"))
            cases.append({case[0]: case[1:] for case in matrix})
        self.assertEqual(list(cases[0]), list(cases[1]))
        for key in cases[0]:
            kotlin_label, kotlin_phase, kotlin_args = cases[0][key]
            java_label, java_phase, java_args = cases[1][key]
            self.assertEqual((kotlin_label, kotlin_phase), (java_label, java_phase), key)
            if "--dialect" in java_args:
                java_args[java_args.index("--dialect") + 1] = "kotlin"
            self.assertEqual(kotlin_args, java_args, key)
