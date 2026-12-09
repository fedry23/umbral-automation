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

    def test_reference_breaks_only_close_semantic_ties(self):
        from scripts.umbral3_semantic import choose_candidate, appearance_similarity
        def row(margin,sim,reasons=()):
            return dict(semantic_margin=margin, semantic_score=None if margin is None else 20,score=10,reasons=list(reasons),
                        reference_similarity=sim)
        close=[row(2.0,.62),row(1.7,.83),row(.9,.99),row(-.2,.999)]
        self.assertEqual(choose_candidate(close),1)
        self.assertEqual(choose_candidate([row(2.0,None),row(.3,.99)]),0)
        self.assertEqual(choose_candidate([row(None,None),row(1.5,.9)]),1)
        self.assertEqual(choose_candidate([row(2.0,.99,['near_duplicate']),row(1.5,.8)]),1)
        self.assertAlmostEqual(appearance_similarity([1,.5],[2,1]),1.0)
        self.assertEqual(appearance_similarity([1,0],[0,2]),0.0)

    def test_unpinned_story_descends_from_same_cast_in_both_cuts(self):
        cut=json.loads((ROOT / "cinematic5/scheduled.json").read_text())["2026-12-08_21"]
        long=next(s for s in json.loads((ROOT / "stories.json").read_text())
                  if s.get("publish_date")=="2026-12-08")
        self.assertNotIn("visual_pack",cut)
        self.assertEqual(cast_identity(cut),cast_identity(long))
        self.assertEqual([i+1 for i,s in enumerate(validate_storyboard(cut)) if s["visible_cast"]],[3,5])

    def test_backup_renderer_prefers_first_character_reference_among_matching_shots(self):
        import os
        import sys
        import tempfile
        from types import SimpleNamespace
        from unittest.mock import patch
        from PIL import Image
        from render import generate_images

        story=next(s for s in json.loads((ROOT / "stories.json").read_text())
                   if s.get("publish_date")=="2026-12-08")
        class Seed:
            def __init__(self,*args):pass
            def manual_seed(self,seed):self.seed=seed;return self
        prompts=[]
        class Pipe:
            def __init__(self):
                self.tokenizer=lambda *a,**k:SimpleNamespace(input_ids=[0,1])
                self.tokenizer.model_max_length=77
            def __call__(self,*,generator,**kwargs):
                prompts.append(kwargs['prompt'])
                return SimpleNamespace(images=[Image.new('RGB',(16,16),(generator.seed%255,20,30))])
        class Ranker:
            mode = "normal"
            def __init__(self,*args):pass
            def measure(self,image,i):
                attempt=(image.getpixel((0,0))[0]-(7300+i))%255
                if i==2:
                    if self.mode == "rescued":
                        return 21, 2.0 if attempt == (2*1009)%255 else -1, [1,0]
                    if self.mode == "all_mismatch":
                        return 21, -1, [1,0]
                    return 21,2.0,[1,0] if not attempt else [0,1]
                if not attempt:return 21,1.9,[0,1]
                return 21,1.7,[1,0]
        fake=dict(torch=SimpleNamespace(set_num_threads=lambda *a:None,float32=None,Generator=Seed),
                  diffusers=SimpleNamespace(AutoPipelineForText2Image=SimpleNamespace(from_pretrained=lambda *a,**k:Pipe())),
                  huggingface_hub=SimpleNamespace(model_info=lambda *a,**k:SimpleNamespace(sha='e'*40)))
        for mode,limit,count,match,next_selection in (
            ("normal",3,2,True,1),
            ("rescued",3,3,True,1),
            ("all_mismatch",3,3,False,0),
            ("rescued",2,2,False,0),
        ):
            with self.subTest(mode=mode, limit=limit), tempfile.TemporaryDirectory() as d, \
                    patch.dict(sys.modules, fake), \
                    patch.dict(os.environ, {'UMBRAL_SEMANTIC_RANKING':'0','UMBRAL_IMAGE_ATTEMPTS':str(limit)}), \
                    patch('image_quality.assess_image',return_value=(50,[])), \
                    patch('scripts.umbral3_semantic.SceneRanker',Ranker):
                Ranker.mode=mode
                prompts.clear()
                self.assertEqual(len(generate_images(story,Path(d))),6)
                report=json.loads((Path(d)/'image_quality_report.json').read_text())
                self.assertEqual(len(report[2]['attempts']),count)
                self.assertEqual(report[2]['attempts'][-1].get('action_retry',False),count==3)
                if count==3:
                    board=story['storyboard']
                    shot=board['shots'][2]
                    self.assertTrue(prompts[4].startswith(shot['action']))
                    self.assertIn(board['continuity']['driver'],prompts[4])
                    self.assertNotEqual(prompts[4],prompts[3])
                self.assertEqual(report[2]['semantic_match'],match)
                self.assertEqual(report[2].get('visual_review_required',False),not match)
                self.assertEqual(report[2]['selected_candidate'],2 if match and count==3 else 0)
                self.assertEqual(report[4]['selected_candidate'],next_selection)
                self.assertEqual(len(report[4]['attempts']),2)
                self.assertTrue(report[4]['semantic_match'])
                self.assertNotIn('selected_candidate',report[0])
