import json
from pathlib import Path
import tempfile
import unittest

from scripts.visual_feedback import load_prior, targeted_prompt, semantic_targets


class VisualFeedbackTest(unittest.TestCase):
    def test_only_reviewed_unique_media_ids_count(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'review.json'
            p.write_text(json.dumps({'version': 1, 'reviews': [
                {'instagram_media_id': '10001', 'status':'reviewed','labels':['anatomy','anatomy']},
                {'instagram_media_id': '10001', 'status':'reviewed','labels':['anatomy']},
                {'instagram_media_id': '10002', 'status':'draft','labels':['anatomy']},
                {'instagram_media_id': '10003', 'status':'reviewed','labels':['mismatch']},
                {'instagram_media_id': 'not evidence', 'status':'reviewed','labels':['anatomy']},
                {'instagram_media_id': '10004', 'status':'reviewed','labels':[{}, 'unknown']},
            ]}))
            self.assertEqual(load_prior(p), {'anatomy':1,'abstract':0,'continuity':0,'mismatch':1})
            p.write_text('broken')
            self.assertEqual(load_prior(p), {})

    def test_only_recurring_labels_change_prompts_without_removing_action(self):
        shot = {'action':'An adult stands in a dark hallway','camera':'full wide shot',
                'prompt':'An adult stands in a dark hallway, worn oak floor, film still'}
        self.assertEqual(targeted_prompt(shot, {'anatomy':1}), shot['prompt'])
        v=targeted_prompt(shot, {'anatomy':3, 'mismatch':4,'continuity':3})
        self.assertTrue(v.startswith(shot['prompt']))
        self.assertIn('natural proportions',v)
        self.assertIn('single photographic image',v)
        self.assertNotIn('consistent practical',v)
        self.assertNotIn('natural proportions',targeted_prompt(
            {**shot,'action':'Warehouse door opens'}, {'anatomy':3}))

    def test_one_cue_fits_when_two_would_truncate(self):
        shot = {'action':'An adult stands in a dark hallway','camera':'full wide shot',
                'prompt':'A person standing in a hallway'}
        selected=targeted_prompt(shot, {'anatomy':4,'continuity':3},
                                 fits=lambda value: len(value.split())<=12)
        self.assertIn('natural proportions',selected)
        self.assertNotIn('consistent practical',selected)
        self.assertEqual(targeted_prompt(shot, {'anatomy':8}, fits=lambda _: False), shot['prompt'])

    def test_semantic_targets_focus_on_distinct_narration_actions(self):
        shots=[dict(action='Wet rope on a hatch',prompt='A'),dict(action='Candle in a window',prompt='B')]
        self.assertEqual(semantic_targets(shots),['Wet rope on a hatch','Candle in a window'])
        self.assertEqual(semantic_targets([shots[0],{**shots[1],'action':shots[0]['action']}]),['A','B'])

    def test_reviewed_history_pack_is_used_by_the_real_image_entrypoint(self):
        from render import generate_images
        from scripts.archive_art import ROOT
        cut = json.loads((ROOT / "cinematic5/scheduled.json").read_text())["2026-12-06_21"]
        long = next(x for x in json.loads((ROOT / "stories.json").read_text())
                    if x.get("publish_date") == "2026-12-06")
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)
            for story in [cut,long]:
                self.assertEqual(len(generate_images(story,folder)),6)
                report=json.loads((folder/"image_quality_report.json").read_text())
                self.assertEqual(len({x["source_sha256"] for x in report}),6)
                self.assertTrue(all(x["source"]=="pinned_original_illustration" for x in report))
            with self.assertRaisesRegex(ValueError,"episode series"):
                generate_images({**cut,"series":"archive"},folder)
            with self.assertRaisesRegex(ValueError,"exact title and shot list"):
                generate_images({**cut,"scenes":list(reversed(cut["scenes"]))},folder)


class ReviewedShotFocus(unittest.TestCase):
    def test_exact_framing_keeps_targets_and_acceptance(self):
        from scripts.reserve_shot_retry import prompts
        from scripts.visual_feedback import focus_cues
        root = Path(__file__).resolve().parents[1]
        morning = next(x for x in json.loads((root / "stories_morning.json").read_text())
                       if x.get("publish_date") == "2026-12-16")
        evening = json.loads((root / "cinematic5/scheduled.json").read_text())["2026-12-16_21"]
        for story, index in ((morning, 0), (evening, 2)):
            board = story["storyboard"]
            shots = board["shots"]
            targets = semantic_targets(shots, board["continuity"])
            self.assertEqual([i for i, s in enumerate(shots) if focus_cues(s)], [index])
            shot = shots[index]
            revised = targeted_prompt(shot, {})
            self.assertNotEqual(revised, shot["prompt"])
            self.assertIn(shot["action"], revised)
            self.assertEqual(targeted_prompt(shot, {}, fits=lambda s: False), shot["prompt"])
            variants = prompts(shot, board["continuity"], revised, lambda s: True)
            self.assertTrue(all(shot["action"] in v for v in variants[:4]))
            self.assertEqual(len(set(variants[:4])), 4)
            self.assertEqual(semantic_targets(shots, board["continuity"]), targets)
            self.assertFalse(focus_cues(dict(shot, prompt=shot["prompt"]+" changed")))
