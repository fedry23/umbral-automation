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

    def test_calendar_audit_flags_missing_and_duplicated_slots_beside_archive(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            row = {"publish_date": "2027-01-02", "title": "Dato", "series": "archive"}
            (root/"stories.json").write_text(json.dumps([row]))
            (root/"stories_morning.json").write_text(json.dumps([row, row]))
            self.assertEqual(story_motion.audit("2027-01-02", "2027-01-03", root), [
                ("2027-01-02", "09", "Fecha duplicada", False),
                ("2027-01-03", "09", "Falta guion", False),
                ("2027-01-03", "21", "Falta guion", False)])

    def test_clip_identity_and_timing_must_match_the_manifest(self):
        from unittest.mock import patch
        movie, gif = b"movie", b"GIF89a-test"
        spec = {"clip": "a.mp4", "shot": 2, "gif": "story-motion-02.gif"}
        clip = dict(spec, start=12, end=15)
        def read(name):
            if name == "story_motion.json":
                return json.dumps({"version": "in-frame-3d-v1", "title": "T", "clips": [current],
                    "identity": [spec], "video_sha256": hashlib.sha256(movie).hexdigest(),
                    "gifs": {spec["gif"]: hashlib.sha256(gif).hexdigest()}})
            return movie if name == "video" else gif
        with patch.object(story_motion, "identities", return_value=[spec]):
            for current in (clip, dict(clip, clip="retimed-3d-02.mp4")):
                self.assertEqual(story_motion.verify({"title":"T"}, "video", read),
                                 ("story_motion.json", spec["gif"]))
            for change in ({"shot": 1}, {"clip": "b.mp4"}, {"gif": "other.gif"},
                           {"start": float("nan")}, {"end": 11}, {"start": -1}):
                current = dict(clip, **change)
                with self.assertRaises(ValueError):
                    story_motion.verify({"title":"T"}, "video", read)
