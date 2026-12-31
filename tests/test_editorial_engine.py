import copy
import datetime as dt
import json
from pathlib import Path
import tempfile
import unittest
from scripts.editorial_engine import compile_draft, inventory, stage
from scripts.editorial_fidelity import target_prompts, appearance_key

ROOT=Path(__file__).resolve().parents[1]
DRAFT=json.loads((ROOT/'editorial/drafts/2027-01-02_09.json').read_text())
KEY="2027-01-02_09"
class EngineTests(unittest.TestCase):
    def test_pair(self):
        story,cut=compile_draft(DRAFT,KEY,set())
        self.assertEqual(story["title"],cut["title"])
        self.assertEqual(story["caption"],cut["caption"])
        self.assertEqual(story["scenes"],cut["scenes"])
        self.assertNotEqual(story["image_seed_base"],cut["image_seed_base"])
        self.assertNotIn("episode_number",story)
        self.assertNotIn("publish_date",cut)
        self.assertEqual(story["editorial_engine"],"causal-v1")
    def test_causal_disconnection(self):
        d=copy.deepcopy(DRAFT);d["beats"][2]["cause"]="otra cosa"
        with self.assertRaisesRegex(ValueError,"Disconnected"):compile_draft(d,KEY,set())
    def test_length(self):
        d=copy.deepcopy(DRAFT);d["beats"][2]["long"]="Nada."
        with self.assertRaises(ValueError):compile_draft(d,KEY,set())
    def test_protected(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            for name,data in {"stories.json":[],"stories_morning.json":[],
                "cinematic5/scheduled.json":{},"archive/trial-slots.json":{"archive":[]}}.items():
                p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(data))
            today=dt.date(2026,12,28)
            self.assertIn((KEY,"missing"),inventory(root,today))
            with self.assertRaisesRegex(ValueError,"protected"):
                stage(root,KEY,DRAFT,today,blocked=[KEY])
            p=root/"docs/pending/2027-01-02_09.json";p.parent.mkdir(parents=True);p.write_text("{}")
            with self.assertRaisesRegex(ValueError,"pending"):
                stage(root,KEY,DRAFT,today)
    def test_semantic_targets_include_prop(self):
        story,_=compile_draft(DRAFT,KEY,set());board=story["storyboard"]
        targets=target_prompts(board["shots"],board["continuity"])
        self.assertTrue(all(board["continuity"]["object"] in t.lower() for t in targets))
        self.assertEqual(appearance_key(story,board["shots"][0]),"__editorial_prop__")
        self.assertIsNone(appearance_key({},board["shots"][0]))
    def test_initial_and_subsequent_drafts_have_distinct_seeds(self):
        used=set()
        paths=sorted((ROOT/"editorial/drafts").glob("*.json"))
        initial={f"2027-01-0{day}_{slot}" for day in (2,3,4) for slot in ("09","21")}
        self.assertTrue(initial.issubset({p.stem for p in paths}))
        for p in paths:
            with self.subTest(slot=p.stem):
                compile_draft(json.loads(p.read_text()),p.stem,used)
        self.assertEqual(len(used),2*len(paths))
    def test_real_image_entrypoint_uses_prop_as_tiebreaker(self):
        import os, sys
        from types import SimpleNamespace
        from unittest.mock import patch
        from PIL import Image
        from render import generate_images
        story,_=compile_draft(DRAFT,KEY,set())
        first=story["image_seed_base"]
        captured=[]
        class Seed:
            def __init__(self,*args):pass
            def manual_seed(self,seed):self.seed=seed;return self
        class Pipe:
            def __init__(self):
                self.tokenizer=lambda *a,**k:SimpleNamespace(input_ids=[0,1])
                self.tokenizer.model_max_length=77
            def __call__(self,*,generator,**kwargs):
                return SimpleNamespace(images=[Image.new('RGB',(16,16),(generator.seed%255,20,30))])
        class Ranker:
            def __init__(self,targets,revision):captured.extend(targets)
            def measure_scene(self,image,i):
                attempt=(image.getpixel((0,0))[0]-(first+i))%255
                if i==0:return 21,2.0,1,[1,0] if not attempt else [0,1]
                return (21,1.9,1,[0,1]) if not attempt else (21,1.7,1,[1,0])
        fake=dict(torch=SimpleNamespace(set_num_threads=lambda *a:None,float32=None,Generator=Seed),
                  diffusers=SimpleNamespace(AutoPipelineForText2Image=SimpleNamespace(from_pretrained=lambda *a,**k:Pipe())),
                  huggingface_hub=SimpleNamespace(model_info=lambda *a,**k:SimpleNamespace(sha='e'*40)))
        with tempfile.TemporaryDirectory() as d,patch.dict(sys.modules,fake),patch.dict(os.environ,
               {'UMBRAL_SEMANTIC_RANKING':'0','UMBRAL_IMAGE_ATTEMPTS':'3'}),patch('image_quality.assess_image',
               return_value=(50,[])),patch('scripts.umbral3_semantic.SceneRanker',Ranker):
            self.assertEqual(len(generate_images(story,Path(d))),6)
            report=json.loads((Path(d)/'image_quality_report.json').read_text())
            self.assertEqual(report[1]["selected_candidate"],1)
            self.assertTrue(all(r["semantic_match"] for r in report))
            self.assertEqual(len(captured),6)
    def test_horror_style_keeps_scene_and_respects_token_limit(self):
        from scripts.editorial_fidelity import horror_prompt
        prefix="Copper tag turning on peg, side closeup, green steel locker, copper tag, cold light, "
        original=prefix+"realistic single film still, no text"
        changed=horror_prompt(original,lambda s: True)
        self.assertTrue(changed.startswith(prefix))
        self.assertIn("horror film",changed)
        self.assertIn("no text",changed)
        self.assertEqual(horror_prompt(original,lambda s: False),original)
        compact=horror_prompt(original,lambda s: len(s)<=len(original)+3)
        self.assertTrue(compact.startswith(prefix))
        self.assertNotIn("monster",changed)
