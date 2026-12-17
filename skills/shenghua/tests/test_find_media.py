import argparse
import http.server
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import find_media


PNG = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360000000020001e221bc330000000049454e44ae426082")


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/bad.png":
            body, content = b"not an image", "text/plain"
        else:
            body, content = PNG, "image/png"
        self.send_response(200)
        self.send_header("Content-Type", content)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class MediaSearchTest(unittest.TestCase):
    def args(self, work, **changes):
        value = argparse.Namespace(work=work, query="test", kind="image", source=None, licensed_only=True, limit=6)
        return argparse.Namespace(**{**vars(value), **changes})

    def test_licensed_only_skips_web_and_non_commercial(self):
        with tempfile.TemporaryDirectory() as temporary:
            work = Path(temporary)
            commercial = {"source": "commons", "kind": "image", "title": "Free", "author": "A", "license": "CC BY 4.0",
                          "page_url": "page", "file_url": "file", "width": 1000, "height": 800, "duration": None, "about": ""}
            nc = {**commercial, "title": "NC", "license": "CC BY-NC 4.0"}
            web = mock.Mock(return_value=[{**commercial, "source": "web", "title": "Web"}])
            with mock.patch.dict(find_media.SEARCHERS, {"commons": mock.Mock(return_value=[commercial, nc]), "web": web}, clear=True):
                result = find_media.search(self.args(work, source="commons,web"))
            self.assertEqual(result, 0)
            web.assert_not_called()
            index = json.loads((work / "media" / "index.json").read_text())
            self.assertEqual(index["results"]["m1"]["license"], "CC BY 4.0")
            self.assertEqual(index["next"], 2)

    def test_no_results_is_a_failure_with_next_guidance(self):
        with tempfile.TemporaryDirectory() as temporary, mock.patch.dict(find_media.SEARCHERS, {"commons": lambda *args: []}, clear=True):
            self.assertEqual(find_media.search(self.args(Path(temporary), source="commons")), 1)


class MediaFetchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def args(self, work, url, licence="CC0"):
        return argparse.Namespace(work=work, result=None, name="picture", section=None, url=url,
                                  license=licence, author="Local Author", kind="image")

    def test_local_fetch_writes_exact_credit_and_replaces_duplicate(self):
        with tempfile.TemporaryDirectory() as temporary, mock.patch("find_media.photo_face", return_value=None):
            work = Path(temporary)
            args = self.args(work, self.base + "/image.png")
            self.assertEqual(find_media.fetch(args), 0)
            self.assertEqual(find_media.fetch(args), 0)
            credits = json.loads((work / "credits.json").read_text())
            self.assertEqual(credits, [{
                "file": "assets/picture.png", "title": self.base + "/image.png", "author": "Local Author",
                "license": "CC0", "source": self.base + "/image.png", "section": None, "unlicensed": False,
            }])
            self.assertEqual((work / "assets" / "picture.png").read_bytes(), PNG)

    def test_unlicensed_url_and_bad_response(self):
        with tempfile.TemporaryDirectory() as temporary, mock.patch("find_media.photo_face", return_value=None):
            work = Path(temporary)
            self.assertEqual(find_media.fetch(self.args(work, self.base + "/image.png", None)), 0)
            credit = json.loads((work / "credits.json").read_text())[0]
            self.assertTrue(credit["unlicensed"])
            self.assertEqual(credit["license"], "unknown (supplied URL)")
            bad_work = work / "bad"
            self.assertEqual(find_media.fetch(self.args(bad_work, self.base + "/bad.png")), 1)
            self.assertFalse((bad_work / "credits.json").exists())


class MediaCacheTest(unittest.TestCase):
    def test_full_video_download_is_reused_for_later_sections(self):
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "clip.mp4"
            full = target.parent / ".cache" / (find_media.re.sub(r"[^A-Za-z0-9_-]+", "_", "https://example.test/talk")[-90:] + ".mp4")
            def download(command, check):
                full.write_bytes(b"video")
            with mock.patch("find_media.shutil.which", return_value="yt-dlp"), \
                 mock.patch("find_media.subprocess.run", side_effect=download) as run, \
                 mock.patch("find_media.fetch_video_section") as cut:
                find_media.fetch_with_ytdlp("https://example.test/talk", target, (1, 3), 100)
                find_media.fetch_with_ytdlp("https://example.test/talk", target, (5, 7), 100)
            run.assert_called_once()
            self.assertEqual([call.args[2][0] for call in cut.call_args_list], [1, 5])

    def test_missing_ytdlp_fails_loudly(self):
        with mock.patch("find_media.shutil.which", return_value=None):
            with self.assertRaisesRegex(RuntimeError, "yt-dlp is not installed"):
                find_media.fetch_with_ytdlp("https://example.test/talk", Path("clip.mp4"), (1, 2), None)


if __name__ == "__main__":
    unittest.main()
