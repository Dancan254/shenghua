import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import mcp_server


SCRIPTS = Path(mcp_server.__file__).parent


class MCPClient:
    def __init__(self, root, scripts):
        self.process = subprocess.Popen(
            [sys.executable, str(scripts / "mcp_server.py"), "--allow-root", str(root)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        self.next_id = 1

    def request(self, method, params=None):
        identifier = self.next_id
        self.next_id += 1
        message = {"jsonrpc": "2.0", "id": identifier, "method": method}
        if params is not None:
            message["params"] = params
        self.process.stdin.write(json.dumps(message) + "\n")
        self.process.stdin.flush()
        reply = json.loads(self.process.stdout.readline())
        self.assert_id(identifier, reply["id"])
        return reply

    @staticmethod
    def assert_id(expected, actual):
        if expected != actual:
            raise AssertionError(f"response id {actual}, wanted {expected}")

    def call(self, name, arguments):
        reply = self.request("tools/call", {"name": name, "arguments": arguments})
        if "error" in reply:
            raise AssertionError(reply["error"])
        return reply["result"]

    def close(self):
        if self.process.poll() is None:
            self.process.terminate()
        self.process.wait(timeout=5)
        self.process.stdin.close()
        self.process.stdout.close()
        self.process.stderr.close()


class MCPProtocolTest(unittest.TestCase):
    def test_tool_schemas_are_narrow_and_pinned(self):
        names = [tool["name"] for tool in mcp_server.TOOLS]
        self.assertEqual(names, [
            "shenghua_doctor", "shenghua_transcribe", "shenghua_trim", "shenghua_validate_shots",
            "shenghua_job_start", "shenghua_job_status", "shenghua_job_logs", "shenghua_job_cancel",
            "shenghua_deliver", "shenghua_delivery",
        ])
        for tool in mcp_server.TOOLS:
            self.assertFalse(tool["inputSchema"]["additionalProperties"])
        self.assertNotIn("shell", " ".join(names))

    def test_structured_error_and_path_boundary(self):
        with tempfile.TemporaryDirectory() as temporary:
            adapter = mcp_server.Adapter([Path(temporary)])
            reply = mcp_server.handle(adapter, {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                "params": {"name": "shenghua_delivery", "arguments": {"work": "/outside"}}})
            self.assertTrue(reply["result"]["isError"])
            self.assertIn("outside the allowed roots", reply["result"]["structuredContent"]["error"])
            traversal = mcp_server.handle(adapter, {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                "params": {"name": "shenghua_job_start", "arguments": {"work": temporary, "step": "render", "arguments": ["1", "../voice.wav", "out.mp4"]}}})
            self.assertTrue(traversal["result"]["isError"])
            missing = mcp_server.handle(adapter, {"jsonrpc": "2.0", "id": 2, "method": "unknown"})
            self.assertEqual(missing["error"]["code"], -32601)


class MCPFlowTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.scripts = self.root / "scripts"
        self.scripts.mkdir()
        for name in ("jobs.py", "mcp_server.py", "shots.py", "brand_kit.py"):
            shutil.copyfile(SCRIPTS / name, self.scripts / name)
        self.work = self.root / "work"
        self.work.mkdir()
        (self.work / "index.html").write_text("composition", encoding="utf-8")
        (self.work / "voice.wav").write_bytes(b"audio")
        (self.root / "voice.wav").write_bytes(b"audio")
        (self.scripts / "transcribe.py").write_text("""import pathlib, sys
out=pathlib.Path(sys.argv[sys.argv.index('--outdir')+1])
(out/'words.json').write_text('[]'); (out/'transcript.txt').write_text('hello')
print('transcribed')
""", encoding="utf-8")
        (self.scripts / "trim_take.py").write_text("""import pathlib, sys
work=pathlib.Path(sys.argv[2]); (work/'voice.wav').write_bytes(b'audio'); (work/'take.json').write_text('{}')
print('trimmed')
""", encoding="utf-8")
        (self.scripts / "render-chunks.sh").write_text("""#!/bin/bash
set -euo pipefail
echo 'progress 1/1 frames'
printf video > "$5"
echo 'Next: deliver'
""", encoding="utf-8")
        (self.scripts / "deliver.sh").write_text("""#!/bin/bash
set -euo pipefail
mkdir -p "$1/delivery"
printf master > "$1/delivery/master.mp4"
printf 'Example / CC0' > "$1/delivery/credits.txt"
printf verified > "$1/verify.jpg"
""", encoding="utf-8")
        self.client = MCPClient(self.root, self.scripts)

    def tearDown(self):
        self.client.close()
        self.temp.cleanup()

    def wait(self, step):
        for _ in range(100):
            result = self.client.call("shenghua_job_status", {"work": str(self.work), "step": step})
            if result["structuredContent"]["status"] in {"succeeded", "failed"}:
                self.assertEqual(result["structuredContent"]["status"], "succeeded")
                return
            import time
            time.sleep(.03)
        self.fail("job did not finish")

    def test_cancel_and_reconnect_status(self):
        (self.scripts / "render-chunks.sh").write_text("#!/bin/bash\nsleep 30\n", encoding="utf-8")
        result = self.client.call("shenghua_job_start", {"work": str(self.work), "step": "render", "arguments": ["1", "voice.wav", "master.mp4"]})
        self.assertFalse(result["isError"])
        for _ in range(100):
            state = self.client.call("shenghua_job_status", {"work": str(self.work), "step": "render"})["structuredContent"]
            if state["status"] == "running":
                break
            import time
            time.sleep(.03)
        cancelled = self.client.call("shenghua_job_cancel", {"work": str(self.work), "step": "render"})
        self.assertEqual(cancelled["structuredContent"]["status"], "cancelled")
        self.client.close()
        self.client = MCPClient(self.root, self.scripts)
        state = self.client.call("shenghua_job_status", {"work": str(self.work), "step": "render"})["structuredContent"]
        self.assertEqual(state["status"], "cancelled")

    def test_real_client_prepares_validates_renders_and_delivers(self):
        initialized = self.client.request("initialize", {"capabilities": {}})
        self.assertEqual(initialized["result"]["protocolVersion"], mcp_server.PROTOCOL)
        self.assertEqual(len(self.client.request("tools/list")["result"]["tools"]), 10)
        transcribed = self.client.call("shenghua_transcribe", {"work": str(self.work), "audio": str(self.root / "voice.wav")})
        self.assertFalse(transcribed["isError"])
        self.wait("transcribe")
        trimmed = self.client.call("shenghua_trim", {"work": str(self.work), "audio": str(self.root / "voice.wav")})
        self.assertTrue(trimmed["structuredContent"]["ok"])
        plan = self.work / "shots.json"
        plan.write_text(json.dumps({"version": 1, "shots": [{"id": "one", "in": 0, "out": 1, "block": "slam", "text": "ONE"}]}), encoding="utf-8")
        validated = self.client.call("shenghua_validate_shots", {"work": str(self.work), "plan": str(plan), "duration": 1})
        self.assertTrue(validated["structuredContent"]["valid"])
        rendered = self.client.call("shenghua_job_start", {"work": str(self.work), "step": "render", "arguments": ["1", "voice.wav", "master.mp4"]})
        self.assertFalse(rendered["isError"])
        self.wait("render")
        logs = self.client.call("shenghua_job_logs", {"work": str(self.work), "step": "render"})
        self.assertIn("Next: deliver", logs["structuredContent"]["text"])
        delivered = self.client.call("shenghua_deliver", {"work": str(self.work), "out": str(self.work / "master.mp4")})
        self.assertTrue(delivered["structuredContent"]["ok"])
        delivery = self.client.call("shenghua_delivery", {"work": str(self.work)})
        self.assertIn("delivery/master.mp4", delivery["structuredContent"]["delivery"])
        self.assertTrue(delivery["structuredContent"]["verify_frame"])
        self.assertIn("CC0", delivery["structuredContent"]["credits"])


if __name__ == "__main__":
    unittest.main()
