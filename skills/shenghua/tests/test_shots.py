import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import shots


def plan(block="slam", **changes):
    shot = {"id": "hook", "in": 0, "out": 2, "block": block, "text": "HELLO", "params": {}}
    shot.update(changes)
    return {"version": 1, "shots": [shot]}


class ShotValidationTest(unittest.TestCase):
    def test_valid_plan(self):
        self.assertEqual(shots.validate(plan(), duration=2)["shots"][0]["id"], "hook")

    def test_all_documented_entries_validate(self):
        for enter in sorted(shots.ENTRIES):
            self.assertEqual(shots.validate(plan(enter=enter))["shots"][0]["enter"], enter)

    def test_error_names_shot_and_field(self):
        with self.assertRaisesRegex(shots.ShotError, r"shot 1 \(hook\) field 'out'"):
            shots.validate(plan(out=0), duration=2)

    def test_overlap_gap_and_duration_rules(self):
        value = plan()
        value["shots"].append({"id": "next", "in": 1.5, "out": 3, "block": "quote", "text": "next"})
        with self.assertRaisesRegex(shots.ShotError, "overlaps"):
            shots.validate(value, duration=3)
        value["shots"][1]["in"] = 2
        with self.assertRaisesRegex(shots.ShotError, "exceeds"):
            shots.validate(value, duration=2.5)

    def test_duplicate_id_and_unknown_enum_fail(self):
        value = plan(block="unknown")
        with self.assertRaisesRegex(shots.ShotError, "field 'block'"):
            shots.validate(value)
        value = plan()
        value["shots"].append(dict(value["shots"][0]))
        with self.assertRaisesRegex(shots.ShotError, "must be unique"):
            shots.validate(value)

    def test_terminal_and_parameter_times_are_checked(self):
        with self.assertRaisesRegex(shots.ShotError, "params.at"):
            shots.validate(plan(params={"at": 3}), duration=2)
        terminal = plan("terminal", params={"lines": [{"t": 1, "e": 3, "html": "late"}]})
        with self.assertRaisesRegex(shots.ShotError, "params.lines"):
            shots.validate(terminal, duration=2)
        terminal["shots"][0]["params"]["lines"][0]["e"] = 2
        shots.validate(terminal, duration=2)

    def test_sound_must_be_a_known_cue_inside_the_shot(self):
        with self.assertRaisesRegex(shots.ShotError, "sound"):
            shots.validate(plan(sound=[{"type": "unknown", "t": 1}]))
        with self.assertRaisesRegex(shots.ShotError, "inside the shot"):
            shots.validate(plan(sound=[{"type": "hit", "t": 3}]))

    def test_missing_photo_and_clip_frames_fail_before_render(self):
        with tempfile.TemporaryDirectory() as temporary:
            work = Path(temporary)
            with self.assertRaisesRegex(shots.ShotError, "required asset is missing"):
                shots.validate(plan("photo", params={"src": "media/a.jpg"}), work, 2)
            (work / "media").mkdir()
            (work / "media" / "a.jpg").write_bytes(b"image")
            shots.validate(plan("photo", params={"src": "media/a.jpg"}), work, 2)
            with self.assertRaisesRegex(shots.ShotError, "lacks edit frame 0"):
                shots.validate(plan("clip", params={"name": "demo"}), work, 2)
            clip = work / "clips" / "demo"
            clip.mkdir(parents=True)
            for frame in range(60):
                (clip / f"f{frame:05d}.jpg").write_bytes(b"frame")
            shots.validate(plan("clip", params={"name": "demo"}), work, 2)


class ShotCompilerTest(unittest.TestCase):
    def test_compiler_emits_standard_timeline_and_nocap(self):
        compiled = shots.compile_plan(plan(enter="zoom", captions="off", sound=[{"type": "hit", "t": 1}]))
        self.assertIn('shot("s_hook",0,2, "zoom");', compiled["timeline"])
        self.assertIn('slam("#s_hook_text",0,1);', compiled["timeline"])
        self.assertIn('SFX.push({"type": "hit", "t": 1});', compiled["timeline"])
        self.assertEqual(compiled["nocap"], [[0, 2]])

    def test_presenter_cut_turns_the_speaker_off(self):
        compiled = shots.compile_plan(plan(layout="cut"))
        self.assertIn("presenterOff(0);", compiled["timeline"])
        self.assertNotIn('presenter("cut"', compiled["timeline"])

    def test_raw_scene_is_an_explicit_escape_hatch(self):
        raw = plan("raw", markup='<section id="custom"></section>', timeline='shot("custom",0,2);')
        compiled = shots.compile_plan(raw)
        self.assertEqual(compiled["markup"], '<section id="custom"></section>')
        self.assertEqual(compiled["timeline"], 'shot("custom",0,2);')

    def test_splice_round_trip_is_stable(self):
        source = """<!-- BEGIN SHOTS -->old<!-- END SHOTS -->
// BEGIN TIMELINE
old
// END TIMELINE
const NOCAP = [[0,1]];
window.renderAt = renderAt;"""
        first = shots.splice(source, shots.compile_plan(plan()))
        second = shots.splice(first, shots.compile_plan(plan()))
        self.assertEqual(first, second)
        self.assertIn("window.renderAt = renderAt", first)
        self.assertNotIn(">old<", first)

    def test_worked_example_is_valid(self):
        example = Path(__file__).resolve().parent.parent / "examples" / "declarative" / "shots.json"
        value = json.loads(example.read_text(encoding="utf-8"))
        self.assertEqual(len(shots.validate(value, duration=6)["shots"]), 3)


if __name__ == "__main__":
    unittest.main()
