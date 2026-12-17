from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import render_fingerprint


class RenderFingerprintTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.work = self.root / "work"
        self.scripts = self.root / "scripts"
        self.work.mkdir()
        self.scripts.mkdir()
        self.html = self.work / "index.html"
        self.html.write_text("<html>first shot</html>", encoding="utf-8")
        (self.work / "render.json").write_text('{"scale": 1}', encoding="utf-8")
        (self.scripts / "render.js").write_text("renderer", encoding="utf-8")
        (self.scripts / "render-frames.sh").write_text("frames", encoding="utf-8")
        self.out = self.root / "out.mp4"
        self.settings = {"duration": "2", "quality": "high"}

    def tearDown(self):
        self.temp.cleanup()

    def value(self, **settings):
        return render_fingerprint.fingerprint(
            self.html, self.work, self.out, self.scripts, settings or self.settings
        )

    def test_identical_inputs_are_stable(self):
        self.assertEqual(self.value(), self.value())

    def test_composition_and_nested_visual_assets_are_covered(self):
        original = self.value()
        media = self.work / "media" / "photo.jpg"
        media.parent.mkdir()
        media.write_bytes(b"first image")
        with_media = self.value()
        self.assertNotEqual(original, with_media)
        media.write_bytes(b"edited image")
        self.assertNotEqual(with_media, self.value())
        before_edit = self.value()
        self.html.write_text("<html>edited shot</html>", encoding="utf-8")
        self.assertNotEqual(before_edit, self.value())

    def test_settings_renderer_and_resolution_are_covered(self):
        original = self.value()
        self.assertNotEqual(original, self.value(duration="3", quality="high"))
        (self.work / "render.json").write_text('{"scale": 2}', encoding="utf-8")
        self.assertNotEqual(original, self.value())
        before_renderer = self.value()
        (self.scripts / "render.js").write_text("new renderer", encoding="utf-8")
        self.assertNotEqual(before_renderer, self.value())

    def test_audio_and_generated_outputs_do_not_invalidate_video(self):
        original = self.value()
        (self.work / "voice.wav").write_bytes(b"new narration")
        (self.work / "verify.jpg").write_bytes(b"verification")
        (self.work / "step.log").write_text("progress", encoding="utf-8")
        (self.work / "chunks").mkdir()
        (self.work / "chunks" / "chunk-000.mp4").write_bytes(b"encoded")
        self.out.write_bytes(b"muxed output")
        self.assertEqual(original, self.value())


if __name__ == "__main__":
    unittest.main()
