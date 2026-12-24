import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from scripts import story_motion, route_poll


class MotionTest(unittest.TestCase):
    def test_selects_exact_shot_and_rejects_replaced_bytes(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            store=root/'story_motion'
            (store/'assets').mkdir(parents=True)
            clip=store/'assets/example.mp4'
            clip.write_bytes(b'local-fixture')
            scene={"action":"One rope travels across a dark bench",
                   "narration":"Tiró de la cuerda. La cuerda se tensó sola."}
            shots=[scene.copy() for _ in range(6)]
            data={"Una cuerda":{"version":1,"clips":[{
                "shot":1,"cue":"La cuerda se tensó",
                "action":scene["action"],"asset":clip.name,
                "sha256":hashlib.sha256(clip.read_bytes()).hexdigest()}]}}
            (store/'index.json').write_text(json.dumps(data))
            row={"title":"Una cuerda"}
            self.assertEqual(story_motion.find_plan(row,shots,root),((0,"La cuerda se tensó",clip),))
            self.assertEqual(story_motion.find_plan(dict(row,series="archive"),shots,root),())
            with self.assertRaises(ValueError):
                story_motion.find_plan(row,[dict(scene,action="wrong"),*shots[1:]],root)
            clip.write_bytes(b'changed')
            with self.assertRaises(ValueError):
                story_motion.find_plan(row,shots,root)

    def test_cue_across_subtitle_chunks(self):
        self.assertEqual(story_motion.cue_start("La cuerda se tensó", [
            (1,1.8,"Otro plano"),(3,3.8,"Tiró de ella."),
            (4,4.7,"La cuerda se"),(4.7,5.3,"tensó sola.")
        ],3,6),4)
        with self.assertRaises(ValueError):
            story_motion.cue_start("Nada coincide", [(3,4,"Otro texto")],3,6)

    def test_existing_index_matches_complete_scheduled_stories(self):
        root=story_motion.ROOT
        p=root/'story_motion/index.json'
        if not p.exists():self.skipTest('No motion catalog is configured')
        index=json.loads(p.read_text())
        rows={}
        for name in ('stories.json','stories_morning.json'):
            for row in json.loads((root/name).read_text()):
                if row.get('storyboard'):rows[row['title']]=row
        arc=json.loads((root/'interactive/el-saco.json').read_text())
        for row,_ in arc["branches"].values():rows[row['title']]=row
        # A voted continuation may displace a planned standalone title. The
        # immutable reserved pair still proves its approved 3D action.
        archived=json.loads((root/"interactive/reserved-fallbacks.json").read_text())
        self.assertEqual(set(archived),set(arc["reserve"]))
        for day,(row,cut) in archived.items():
            self.assertEqual(row["publish_date"],day)
            self.assertEqual(row["title"],cut["title"])
            self.assertEqual(route_poll.fingerprint(row,cut),arc["reserve"][day])
            if row["title"] in index:
                self.assertTrue(story_motion.find_plan(row,row["storyboard"]["shots"]))
            rows.setdefault(row["title"],row)
        for title in index:
            with self.subTest(title=title):
                row=rows[title]
                self.assertTrue(story_motion.find_plan(row,row['storyboard']['shots']))
