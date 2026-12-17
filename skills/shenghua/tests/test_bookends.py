import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "extract_face.sh"


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg is required")
class BookendExtractionTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.video = self.root / "take.mp4"
        self.work = self.root / "work"
        self.work.mkdir()
        subprocess.run([
            "ffmpeg", "-v", "error", "-y",
            "-f", "lavfi", "-i", "color=c=red:s=64x64:r=30:d=1",
            "-f", "lavfi", "-i", "color=c=blue:s=64x64:r=30:d=1",
            "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]", "-map", "[v]",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", str(self.video),
        ], check=True)

    def tearDown(self):
        self.temp.cleanup()

    def test_trim_shifts_source_but_frames_keep_edit_numbers(self):
        (self.work / "take.json").write_text(json.dumps({"firstFrame": 30, "duration": 1.0}), encoding="utf-8")
        result = subprocess.run(
            ["bash", str(SCRIPT), str(self.video), str(self.work), "vertical", "0", "0.2"],
            text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout)
        frames = sorted((self.work / "face").glob("f*.jpg"))
        self.assertEqual([path.name for path in frames], [f"f{number:05d}.jpg" for number in range(7)])
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(frames[0]), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                             capture_output=True, check=True).stdout
        red = sum(raw[0::3]) / (len(raw) / 3)
        blue = sum(raw[2::3]) / (len(raw) / 3)
        self.assertGreater(blue, red * 2, "trimmed edit frame 0 should read the blue source at frame 30")

    def test_invalid_second_range_leaves_no_partial_extraction(self):
        (self.work / "take.json").write_text(json.dumps({"firstFrame": 30, "duration": 1.0}), encoding="utf-8")
        result = subprocess.run(
            ["bash", str(SCRIPT), str(self.video), str(self.work), "vertical", "0", "0.2", "0.8", "2"],
            text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("ends at 2", result.stdout)
        self.assertFalse((self.work / "face").exists())


if __name__ == "__main__":
    unittest.main()
