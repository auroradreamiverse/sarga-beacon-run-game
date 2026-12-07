import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


SCRIPT = Path(__file__).with_name("cli-replay.py")
SPEC = importlib.util.spec_from_file_location("beacon_replay", SCRIPT)
replay = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(replay)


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
