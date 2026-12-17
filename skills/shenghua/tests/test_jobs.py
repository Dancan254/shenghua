import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import jobs


SOURCE = Path(jobs.__file__)


class JobIntegrationTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.scripts = self.root / "scripts"
        self.scripts.mkdir()
        shutil.copyfile(SOURCE, self.scripts / "jobs.py")
        self.work = self.root / "work"
        self.work.mkdir()
        self.input = self.root / "voice.wav"
        self.input.write_bytes(b"audio")
        self.controller = self.scripts / "jobs.py"

    def tearDown(self):
        try:
            jobs.cancel_job(self.work, "transcribe", timeout=.2)
        except (RuntimeError, OSError):
            pass
        self.temp.cleanup()

    def fake_step(self, delay=.1):
        (self.scripts / "transcribe.py").write_text(f"""import pathlib, sys, time
out = pathlib.Path(sys.argv[sys.argv.index('--outdir') + 1])
for n in range(2):
    print('progress %d/2 frames' % n, flush=True)
    time.sleep({delay})
(out / 'words.json').write_text('[]')
(out / 'transcript.txt').write_text('done')
print('transcribed voice.wav')
print('Next: trim the take')
""", encoding="utf-8")

    def cli(self, *arguments):
        return subprocess.run(
            [sys.executable, str(self.controller), *map(str, arguments)],
            text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=15,
        )

    def status(self):
        result = self.cli("status", self.work, "transcribe", "--json")
        self.assertEqual(result.returncode, 0, result.stdout)
        return json.loads(result.stdout)

    def wait(self, wanted, timeout=8):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            state = self.status()
            if state["status"] in wanted:
                return state
            time.sleep(.05)
        self.fail(f"job did not reach {wanted}: {state}")

    def start(self):
        result = self.cli("start", "--json-events", self.work, "transcribe", self.input)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_success_progress_logs_events_and_artifacts(self):
        self.fake_step()
        self.start()
        state = self.wait({"succeeded"})
        self.assertEqual(state["returncode"], 0)
        self.assertEqual(state["progress"]["completed"], 1)
        self.assertTrue(all(item["exists"] for item in state["artifacts"]))
        self.assertEqual(len(state["inputs"]), 1)
        self.assertRegex(state["fingerprint"], r"^[0-9a-f]{64}$")
        logs = self.cli("logs", self.work, "transcribe")
        self.assertIn("Next: trim the take", logs.stdout)
        events = self.cli("logs", self.work, "transcribe", "--events")
        self.assertIn('"type": "progress"', events.stdout)
        self.assertIn('"type": "succeeded"', events.stdout)
        listing = self.cli("list", self.work, "--json")
        self.assertEqual(json.loads(listing.stdout)[0]["step"], "transcribe")

    def test_duplicate_start_cannot_create_a_second_writer(self):
        self.fake_step(delay=1)
        self.start()
        self.wait({"running"})
        duplicate = self.cli("start", self.work, "transcribe", self.input)
        self.assertEqual(duplicate.returncode, 1)
        self.assertIn("already", duplicate.stdout)
        jobs.cancel_job(self.work, "transcribe", timeout=1)
        self.assertEqual(self.status()["status"], "cancelled")

    def test_cancel_terminates_process_group_and_can_resume(self):
        self.fake_step(delay=2)
        self.start()
        state = self.wait({"running"})
        self.assertGreater(state["pgid"], 0)
        result = self.cli("cancel", self.work, "transcribe")
        self.assertEqual(result.returncode, 0, result.stdout)
        state = self.status()
        self.assertEqual(state["status"], "cancelled")
        self.assertFalse(jobs.alive(state))
        self.assertFalse(Path(state["lock"]).exists())
        self.start()
        self.assertEqual(self.wait({"succeeded"})["status"], "succeeded")

    def test_failure_returns_result_error(self):
        (self.scripts / "transcribe.py").write_text(
            "import sys\nprint('bad input')\nprint('Next: supply audio')\nsys.exit(3)\n", encoding="utf-8"
        )
        self.start()
        state = self.wait({"failed"})
        self.assertEqual(state["returncode"], 3)
        self.assertIn("status 3", state["error"])
        self.assertIn("Next: supply audio", self.cli("logs", self.work, "transcribe").stdout)

    def test_stale_running_state_becomes_interrupted(self):
        state_path, _, _, lock = jobs.paths_for(self.work, "transcribe")
        lock.parent.mkdir(parents=True)
        lock.touch()
        jobs.atomic_json(state_path, {
            "id": "old", "step": "transcribe", "work": str(self.work), "status": "running",
            "pid": 999999, "pgid": 999999, "lock": str(lock), "log": "old.log",
        })
        state = jobs.refresh(state_path)
        self.assertEqual(state["status"], "interrupted")
        self.assertFalse(lock.exists())

    def test_transcribe_rejects_missing_input_and_foreign_outdir(self):
        with self.assertRaisesRegex(RuntimeError, "recording not found"):
            jobs.build_command(self.work, "transcribe", [str(self.root / "none.wav")])
        with self.assertRaisesRegex(RuntimeError, "controller owns"):
            jobs.build_command(self.work, "transcribe", [str(self.input), "--outdir", "/tmp/other"])


if __name__ == "__main__":
    unittest.main()
