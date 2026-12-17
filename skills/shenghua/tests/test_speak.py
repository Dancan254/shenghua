from pathlib import Path
from types import SimpleNamespace
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import speak


class VoiceRosterTest(unittest.TestCase):
    def test_default_rotation_has_twelve_distinct_voices(self):
        voices = [spec["voice"] for spec in speak.DEFAULT_VOICES]
        self.assertEqual(len(voices), 12)
        self.assertEqual(len(set(voices)), 12)


class ScriptParsingTest(unittest.TestCase):
    def test_cast_pauses_scene_breaks_and_narrator(self):
        items, speakers = speak.parse(
            "# comment\nMama Log: Hello Pip.\nPip: Ready!\n---\n(pause 1.2)\nNarration follows.",
            {"mama-log": {"voice": "af_heart"}, "pip": {"voice": "am_puck"}}, "mama-log",
        )
        self.assertEqual(speakers, ["mama-log", "pip"])
        self.assertEqual([item[0] for item in items], ["line", "line", "scene", "pause", "line"])
        self.assertEqual(items[-1], ("line", "mama-log", "Narration follows."))

    def test_unknown_speaker_is_narrated_and_missing_narrator_fails(self):
        items, _ = speak.parse("Unknown: words", {"pip": {}}, "pip")
        self.assertEqual(items, [("line", "pip", "Unknown: words")])
        items, speakers = speak.parse("Words without a voice", {"pip": {}}, None)
        self.assertIsNone(items)
        self.assertIsNone(speakers)


class ScriptAlignmentTest(unittest.TestCase):
    def heard(self, word, start, end, probability=.95):
        return SimpleNamespace(word=word, start=start, end=end, probability=probability)

    def test_alignment_uses_script_spelling_and_interpolates_missing_tokens(self):
        result = speak.align_line(
            [self.heard("hello", 0.1, .4), self.heard("world", 1.0, 1.4)],
            "Hello brave new world", 0, 1.6,
        )
        self.assertEqual([word["t"] for word in result], ["Hello", "brave", "new", "world"])
        self.assertEqual(result[0]["s"], .1)
        self.assertEqual(result[-1]["e"], 1.4)
        self.assertGreater(result[1]["e"], result[1]["s"])

    def test_low_confidence_or_insufficient_matches_use_fallback(self):
        heard = [self.heard("hello", 0, .5, probability=.2)]
        self.assertIsNone(speak.align_line(heard, "hello world", 0, 1))
        self.assertIsNone(speak.align_line([], "hello world", 0, 1))

    def test_estimated_word_times_cover_line_monotonically(self):
        result = speak.word_times("One short sentence.", 1, 3)
        self.assertEqual(result[0]["s"], 1)
        self.assertLessEqual(result[-1]["e"], 3)
        self.assertTrue(all(a["s"] <= a["e"] for a in result))
        self.assertTrue(all(a["s"] >= b["s"] for a, b in zip(result[1:], result)))

    def test_recognition_passes_local_wav_to_model(self):
        class Model:
            def transcribe(self, path, **options):
                self.path, self.options = path, options
                return [SimpleNamespace(words=[])], None
        import numpy as np
        model = Model()
        self.assertEqual(speak.recognise(model, np.zeros(4800, dtype=np.float32)), [])
        self.assertTrue(model.options["word_timestamps"])
        self.assertFalse(model.options["vad_filter"])


if __name__ == "__main__":
    unittest.main()
