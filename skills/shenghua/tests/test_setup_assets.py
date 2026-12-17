import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import setup_assets


class AssetFetchTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.data = b"locked asset\n"
        self.sha256 = hashlib.sha256(self.data).hexdigest()
        self.path = self.root / "asset.bin"

    def tearDown(self):
        self.temp.cleanup()

    def response(self, data):
        return mock.MagicMock(
            read=mock.Mock(side_effect=[data, b""]),
            __enter__=lambda value: value,
            __exit__=lambda *args: None,
        )

    def test_download_is_verified_and_atomically_activated(self):
        with mock.patch("urllib.request.urlopen", return_value=self.response(self.data)) as opening:
            self.assertTrue(setup_assets.fetch("https://example.test/asset", self.path, self.sha256))
        self.assertEqual(self.path.read_bytes(), self.data)
        self.assertFalse(self.path.with_name("asset.bin.part").exists())
        opening.assert_called_once()

    def test_valid_cache_is_reused_offline(self):
        self.path.write_bytes(self.data)
        with mock.patch("urllib.request.urlopen", side_effect=AssertionError("network used")):
            self.assertFalse(setup_assets.fetch("https://example.test/asset", self.path, self.sha256))

    def test_corrupt_cache_names_file_and_repair(self):
        self.path.write_bytes(b"corrupt")
        with self.assertRaisesRegex(setup_assets.AssetError, "sha256 mismatch") as raised:
            setup_assets.fetch("https://example.test/asset", self.path, self.sha256)
        self.assertIn(str(self.path), str(raised.exception))
        self.assertIn("Next: remove", str(raised.exception))

    def test_bad_download_never_replaces_destination(self):
        with mock.patch("urllib.request.urlopen", return_value=self.response(b"wrong")):
            with self.assertRaisesRegex(setup_assets.AssetError, "downloaded sha256 mismatch"):
                setup_assets.fetch("https://example.test/asset", self.path, self.sha256)
        self.assertFalse(self.path.exists())
        self.assertFalse(self.path.with_name("asset.bin.part").exists())

    def test_every_locked_asset_has_a_url_and_digest(self):
        lock_path = Path(__file__).resolve().parent.parent / "scripts" / "assets.lock.json"
        lock = json.loads(lock_path.read_text(encoding="utf-8"))
        sources = [lock["gsap"]]
        sources.extend(lock["fonts"]["files"].values())
        for group in ("kokoro", "yunet"):
            sources.extend(lock[group]["files"].values())
        self.assertEqual(len(sources), 18)
        for source in sources:
            self.assertTrue(source["url"].startswith("https://"))
            self.assertRegex(source["sha256"], r"^[0-9a-f]{64}$")


class NodeRequirementTest(unittest.TestCase):
    def test_setup_rejects_node_18_before_installing(self):
        scripts = Path(__file__).resolve().parent.parent / "scripts"
        with tempfile.TemporaryDirectory() as temporary:
            bin_dir = Path(temporary) / "bin"
            bin_dir.mkdir()
            node = bin_dir / "node"
            node.write_text("#!/bin/sh\necho v18.20.0\n", encoding="utf-8")
            node.chmod(0o755)
            env = dict(os.environ, PATH=f"{bin_dir}:{os.environ['PATH']}")
            result = subprocess.run(
                ["bash", str(scripts / "setup.sh")],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                env=env,
                timeout=20,
            )
        self.assertEqual(result.returncode, 1)
        self.assertIn("node >= 20", result.stdout)
        self.assertIn("Playwright 1.63.0 requires Node 20+", result.stdout)


if __name__ == "__main__":
    unittest.main()
