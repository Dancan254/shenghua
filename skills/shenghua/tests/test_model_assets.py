import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest import mock
import wave
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import enhance_voice
import model_assets


class WhisperAssetTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.snapshot = self.root / "snapshot"
        self.snapshot.mkdir()
        self.data = {"config.json": b"config\n", "model.bin": b"model\n"}
        for name, data in self.data.items():
            (self.snapshot / name).write_bytes(data)
        self.lock_path = self.root / "models.lock.json"
        self.lock_path.write_text(json.dumps({
            "whisper": {
                "Systran/faster-whisper-test": {
                    "revision": "a" * 40,
                    "files": {
                        name: {"sha256": hashlib.sha256(data).hexdigest()}
                        for name, data in self.data.items()
                    },
                },
            },
            "deepfilter": {},
        }))
        self.repo = "Systran/faster-whisper-test"
        self.lock = model_assets.WHISPER_ALIASES.copy()
        self.lock["test"] = self.repo
        self.alias = mock.patch.object(model_assets, "WHISPER_ALIASES", self.lock)
        self.alias.start()

    def tearDown(self):
        self.alias.stop()
        self.temp.cleanup()

    def prepare(self, download):
        module = types.SimpleNamespace(download_model=download)
        with mock.patch.dict(sys.modules, {"faster_whisper": module}):
            return model_assets.prepare_whisper("test", self.lock_path)

    def test_valid_cached_model_is_reused_offline(self):
        calls = []
        def download(repo, revision, local_files_only):
            calls.append((repo, revision, local_files_only))
            return str(self.snapshot)
        self.assertEqual(self.prepare(download), str(self.snapshot))
        self.assertEqual(calls, [(self.repo, "a" * 40, True)])

    def test_incomplete_cache_is_filled_at_the_locked_revision(self):
        (self.snapshot / "model.bin").unlink()
        calls = []
        def download(repo, revision, local_files_only=False):
            calls.append(local_files_only)
            if not local_files_only:
                (self.snapshot / "model.bin").write_bytes(self.data["model.bin"])
            return str(self.snapshot)
        self.assertEqual(self.prepare(download), str(self.snapshot))
        self.assertEqual(calls, [True, False])

    def test_corrupt_cache_fails_without_using_the_network(self):
        (self.snapshot / "model.bin").write_bytes(b"corrupt")
        download = mock.Mock(return_value=str(self.snapshot))
        with self.assertRaisesRegex(model_assets.ModelError, "sha256 mismatch") as raised:
            self.prepare(download)
        self.assertIn(str(self.snapshot / "model.bin"), str(raised.exception))
        self.assertIn("Next: remove", str(raised.exception))
        download.assert_called_once_with(self.repo, revision="a" * 40, local_files_only=True)

    def test_unknown_remote_model_requires_a_lock(self):
        with self.assertRaisesRegex(model_assets.ModelError, "no committed digest lock"):
            model_assets.prepare_whisper("unreviewed/model", self.lock_path)

    def test_local_folder_is_used_as_is(self):
        self.assertEqual(model_assets.prepare_whisper(str(self.snapshot), self.root / "missing"), str(self.snapshot))


class DeepFilterAssetTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.files = {"config.ini": b"config\n", "checkpoints/model.ckpt.best": b"checkpoint\n"}
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as bundle:
            for name, data in self.files.items():
                bundle.writestr(f"{model_assets.DEEPFILTER_NAME}/{name}", data)
        self.archive = buffer.getvalue()
        self.lock_path = self.root / "models.lock.json"
        self.lock_path.write_text(json.dumps({
            "whisper": {},
            "deepfilter": {
                "archive": "DeepFilterNet3.zip",
                "url": "https://example.test/model.zip",
                "sha256": hashlib.sha256(self.archive).hexdigest(),
                "files": {
                    name: {"sha256": hashlib.sha256(data).hexdigest()}
                    for name, data in self.files.items()
                },
            },
        }))

    def tearDown(self):
        self.temp.cleanup()

    def response(self):
        return mock.MagicMock(
            __enter__=lambda value: io.BytesIO(self.archive),
            __exit__=lambda *args: None,
        )

    def test_archive_is_verified_extracted_and_reused_offline(self):
        cache = self.root / "cache"
        with mock.patch("urllib.request.urlopen", return_value=self.response()) as opening:
            path = model_assets.deepfilter_path(cache, self.lock_path)
        self.assertEqual(Path(path), cache / model_assets.DEEPFILTER_NAME)
        for name, data in self.files.items():
            self.assertEqual((Path(path) / name).read_bytes(), data)
        self.assertTrue((cache / "DeepFilterNet3.zip").is_file())
        with mock.patch("urllib.request.urlopen", side_effect=AssertionError("network used")):
            self.assertEqual(model_assets.deepfilter_path(cache, self.lock_path), path)
        opening.assert_called_once()

    def test_corrupt_extracted_checkpoint_fails_loud(self):
        model_dir = self.root / "cache" / model_assets.DEEPFILTER_NAME
        for name, data in self.files.items():
            path = model_dir / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        (model_dir / "checkpoints/model.ckpt.best").write_bytes(b"corrupt")
        with self.assertRaisesRegex(model_assets.ModelError, "sha256 mismatch"):
            model_assets.deepfilter_path(self.root / "cache", self.lock_path)


class EnhanceVoiceTest(unittest.TestCase):
    def test_cleanup_uses_the_verified_model_directory(self):
        with tempfile.TemporaryDirectory() as temporary:
            work = Path(temporary)
            with wave.open(str(work / "voice.wav"), "wb") as handle:
                handle.setnchannels(1)
                handle.setsampwidth(2)
                handle.setframerate(48000)
                handle.writeframes(b"\0\0" * 4800)
            calls = []
            def run(command, **kwargs):
                calls.append(command)
                output = Path(command[command.index("--output-dir") + 1])
                with wave.open(str(output / "voice_deepfilternet3.wav"), "wb") as handle:
                    handle.setnchannels(1)
                    handle.setsampwidth(2)
                    handle.setframerate(48000)
                    handle.writeframes(b"\0\0" * 4800)
                return types.SimpleNamespace(returncode=0, stderr="")
            with mock.patch.object(sys, "argv", ["enhance_voice.py", str(work)]), \
                 mock.patch("shutil.which", return_value="/usr/bin/deepFilter"), \
                 mock.patch.object(enhance_voice.model_assets, "deepfilter_path", return_value="/locked/model") as model, \
                 mock.patch.object(enhance_voice.subprocess, "run", side_effect=run):
                self.assertEqual(enhance_voice.main(), 0)
            model.assert_called_once()
            self.assertEqual(calls[0][calls[0].index("--model-base-dir") + 1], "/locked/model")
            self.assertTrue((work / "voice-clean.wav").is_file())


class CommittedModelLockTest(unittest.TestCase):
    def test_every_faster_whisper_alias_has_an_immutable_complete_lock(self):
        lock = model_assets.load_lock()
        self.assertEqual(set(model_assets.WHISPER_ALIASES.values()), set(lock["whisper"]))
        for repo, spec in lock["whisper"].items():
            self.assertRegex(spec["revision"], r"^[0-9a-f]{40}$", repo)
            self.assertIn("model.bin", spec["files"], repo)
            self.assertIn("config.json", spec["files"], repo)
            for source in spec["files"].values():
                self.assertRegex(source["sha256"], r"^[0-9a-f]{64}$", repo)
        self.assertRegex(lock["deepfilter"]["sha256"], r"^[0-9a-f]{64}$")
        self.assertIn("config.ini", lock["deepfilter"]["files"])


if __name__ == "__main__":
    unittest.main()
