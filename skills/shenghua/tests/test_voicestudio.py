import http.server
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import wave

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import speak


def wav_bytes():
    with io.BytesIO() as buffer:
        with wave.open(buffer, "wb") as handle:
            handle.setnchannels(1)
            handle.setsampwidth(2)
            handle.setframerate(24000)
            handle.writeframes(b"\x01\x02" * 2400)
        return buffer.getvalue()


class Handler(http.server.BaseHTTPRequestHandler):
    requests = []

    def do_GET(self):
        if self.path == "/health":
            body = b'{"status":"ok"}'
        elif self.path == "/v1/audio/voices":
            body = json.dumps({"voices": [{"type": "profile", "voice_id": "profile1"}]}).encode()
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        type(self).requests.append((self.path, self.headers.get("Authorization"), json.loads(body)))
        audio = wav_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "audio/wav")
        self.send_header("Content-Length", str(len(audio)))
        self.end_headers()
        self.wfile.write(audio)

    def log_message(self, *args):
        pass


class VoiceStudioTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.url = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def test_health_voice_list_and_speech(self):
        studio = speak.VoiceStudio(self.url)
        self.assertIsNone(studio.check("profile1"))
        self.assertIn("no voice profile", studio.check("unknown"))
        audio = studio.speak("hello", "profile1", "tts-1", 1.0)
        self.assertEqual(audio[:4], b"RIFF")
        self.assertEqual(Handler.requests[-1][2]["voice"], "profile1")

    def test_unreachable_and_remote_backend_fail(self):
        self.assertIn("not reachable", speak.VoiceStudio("http://127.0.0.1:1").check("profile1"))
        with self.assertRaisesRegex(ValueError, "loopback"):
            speak.VoiceStudio("https://example.test")
        with self.assertRaisesRegex(ValueError, "loopback HTTP string"):
            speak.VoiceStudio(None)

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg not installed")
    def test_voicestudio_only_script_never_requires_kokoro(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            script = root / "script.txt"
            script.write_text("Narrator: Hello from my permitted voice.\n", encoding="utf-8")
            cast = root / "cast.json"
            cast.write_text(json.dumps({"narrator": {"engine": "voicestudio", "voice": "profile1", "url": self.url}}), encoding="utf-8")
            work = root / "work"
            test_credential = "-".join(("synthetic", "voicestudio", "fixture"))
            env = dict(os.environ, VOICESTUDIO_API_KEY=test_credential)
            result = subprocess.run(
                [sys.executable, str(Path(speak.__file__)), str(script), str(work), "--cast", str(cast), "--no-align"],
                text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env, timeout=30,
            )
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertIn("VoiceStudio", result.stdout)
            self.assertTrue((work / "voice.wav").is_file())
            self.assertEqual(json.loads((work / "speech.json").read_text())[0]["text"], "Hello from my permitted voice.")
            self.assertNotIn(test_credential, (work / "cast.json").read_text())
            self.assertEqual(Handler.requests[-1][1], f"Bearer {test_credential}")
            self.assertEqual(Handler.requests[-1][2]["input"], "Hello from my permitted voice.")


if __name__ == "__main__":
    unittest.main()
