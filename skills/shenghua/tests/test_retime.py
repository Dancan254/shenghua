import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import retime


SCRIPT = Path(retime.__file__)
PAGE = """<!-- BEGIN SHOTS --><section id="s1"></section><!-- END SHOTS -->
// BEGIN TIMELINE
shot("s1",0,2); hit(1,.5); SFX.push({t:1.5,type:"hit"});
// END TIMELINE
const NOCAP = [[0,2]];"""


def words(tokens, scale=1, offset=0):
    result = []
    for index, token in enumerate(tokens):
        start = index * scale + offset
        result.append({"t": token, "s": start, "e": start + .8 * scale})
    return result


class RetimeTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.old = Path(self.temp.name) / "old"
        self.new = Path(self.temp.name) / "new"
        self.old.mkdir()
        self.new.mkdir()
        (self.old / "index.html").write_text(PAGE, encoding="utf-8")
        (self.new / "index.html").write_text(PAGE.replace('id="s1"', 'id="demo"'), encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def run_retime(self):
        return subprocess.run([sys.executable, str(SCRIPT), str(self.old), str(self.new)],
                              text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=10)

    def test_timeline_sfx_nocap_fixes_and_keywords_move(self):
        tokens = ["hello", "world", "again"]
        (self.old / "words.json").write_text(json.dumps(words(tokens)), encoding="utf-8")
        (self.new / "words.json").write_text(json.dumps(words(tokens, 2, 1)), encoding="utf-8")
        (self.old / "fixes.json").write_text(json.dumps({"bad@1.0": "fixed", "Plain": "kept"}), encoding="utf-8")
        (self.old / "keywords.json").write_text(json.dumps(["world@1.0", "hello"]), encoding="utf-8")
        result = self.run_retime()
        self.assertEqual(result.returncode, 0, result.stdout)
        html = (self.new / "index.html").read_text(encoding="utf-8")
        self.assertIn('shot("s1",1,5)', html)
        self.assertIn("hit(3,.5)", html)
        self.assertIn("t:4", html)
        self.assertIn("const NOCAP = [[1,5]]", html)
        self.assertEqual(json.loads((self.new / "fixes.json").read_text()), {"bad@3": "fixed", "Plain": "kept"})
        self.assertEqual(json.loads((self.new / "keywords.json").read_text()), ["world@3", "hello"])

    def test_ad_lib_is_reported(self):
        (self.old / "words.json").write_text(json.dumps(words(["hello", "world"])), encoding="utf-8")
        (self.new / "words.json").write_text(json.dumps(words(["hello", "brave", "new", "world"])), encoding="utf-8")
        result = self.run_retime()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("passages differ", result.stdout)
        self.assertIn("brave new", result.stdout)

    def test_unrelated_take_fails_without_rewriting(self):
        (self.old / "words.json").write_text(json.dumps(words(["old", "words"])), encoding="utf-8")
        (self.new / "words.json").write_text(json.dumps(words(["different", "entirely"])), encoding="utf-8")
        before = (self.new / "index.html").read_text(encoding="utf-8")
        result = self.run_retime()
        self.assertEqual(result.returncode, 1)
        self.assertIn("not a retake", result.stdout)
        self.assertEqual((self.new / "index.html").read_text(encoding="utf-8"), before)

    def test_times_inside_strings_are_not_rewritten(self):
        block = 'hit(1); swap("#x",2,"hit(9)"); // hit(8)'
        changed, count = retime.retime_js(block, lambda value: value + 1)
        self.assertEqual(changed, 'hit(2); swap("#x",3,"hit(9)"); // hit(8)')
        self.assertEqual(count, 2)


if __name__ == "__main__":
    unittest.main()
