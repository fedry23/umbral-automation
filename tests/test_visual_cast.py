import json
from pathlib import Path
import unittest

from scripts.storyboard import cast_identity, validate_storyboard
from scripts.visual_feedback import semantic_targets

ROOT = Path(__file__).resolve().parents[1]


def episode():
    return json.loads((ROOT / "cinematic5/scheduled.json").read_text())["2026-12-07_21"]


class VisualCastTests(unittest.TestCase):
    def test_same_person_in_both_versions_and_three_essential_shots(self):
        cut = episode()
        original = next(row for row in json.loads((ROOT / "stories.json").read_text())
                        if row.get("publish_date") == "2026-12-07")
        self.assertEqual(cast_identity(cut), cast_identity(original))
        self.assertEqual(set(cast_identity(cut)), {"caretaker"})
        for variant in (cut, original):
            shots = validate_storyboard(variant)
            self.assertEqual([i+1 for i,s in enumerate(shots) if s["visible_cast"]], [2,4,5])
            self.assertEqual([s.get("character_framing") for s in shots if s["visible_cast"]],
                             ["full","full","occluded"])

    def test_declared_person_may_not_disappear_from_required_shot(self):
        cut = episode()
        cut['storyboard']['shots'][1]['visible_cast'] = []
        with self.assertRaisesRegex(ValueError, "Visible cast"):
            validate_storyboard(cut)

    def test_required_person_must_be_named_in_the_prompt_with_same_look(self):
        cut = episode()
        shot = cut['storyboard']['shots'][3]
        shot['prompt'] = shot['prompt'].replace(cast_identity(cut)["caretaker"], "another person")
        with self.assertRaisesRegex(ValueError, "continuity anchor"):
            validate_storyboard(cut)

    def test_require_intentional_character_framing(self):
        cut = episode()
        cut['storyboard']['shots'][1].pop('character_framing')
        with self.assertRaisesRegex(ValueError, "intentional character framing"):
            validate_storyboard(cut)

    def test_semantic_targets_include_same_cast_only_when_they_should_be_visible(self):
        cut=episode()
        shots=validate_storyboard(cut)
        targets=semantic_targets(shots, cut["storyboard"]["continuity"])
        ident=cast_identity(cut)["caretaker"]
        self.assertEqual([i+1 for i,t in enumerate(targets) if ident in t], [2,4,5])
        self.assertTrue(all(t.startswith(s["action"]) for t,s in zip(targets,shots)))
