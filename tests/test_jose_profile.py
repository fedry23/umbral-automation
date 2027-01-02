import copy
import datetime as dt
import json
from pathlib import Path
import unittest
from scripts import jose_profile
from scripts.editorial_engine import compile_draft, inventory
from scripts.editorial_preflight import inspect
from scripts.archive_art import pinned_assets

ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads((ROOT/p).read_text())
class JoseTests(unittest.TestCase):
    def pair(self,slot):
        rows=read("stories_morning.json" if slot=="09" else "stories.json")
        full=next(r for r in rows if r.get("publish_date")=="2027-01-03")
        return full,read("cinematic5/scheduled.json")["2027-01-03_"+slot]
    def test_premiere_both_slots(self):
        for slot in ("09","21"):
            full,short=self.pair(slot)
            jose_profile.validate_pair(full,short)
            self.assertEqual(full["protagonist"],jose_profile.IDENTITY)
            self.assertEqual(full["caption"],short["caption"])
            self.assertEqual(len(pinned_assets(full,ROOT)),6)
            self.assertEqual(len(pinned_assets(short,ROOT)),6)
        self.assertEqual(inspect(dt.date(2027,1,3),1,root=ROOT),[])
    def test_compile_character(self):
        draft=read("editorial/drafts/2027-01-03_09.json")
        full,short=compile_draft(draft,"2027-01-03_09",set())
        jose_profile.validate_pair(full,short)
        self.assertEqual(full["storyboard"]["cast"],["jose"])
        self.assertEqual(sum("jose" in s["visible_cast"] for s in full["storyboard"]["shots"]),1)
    def test_identity_change_rejected(self):
        full,short=self.pair("09")
        broken=copy.deepcopy(short);broken["storyboard"]["continuity"]["jose"]="different actor"
        with self.assertRaises(ValueError):jose_profile.validate_pair(full,broken)
        broken=copy.deepcopy(full);broken.pop("protagonist")
        with self.assertRaises(ValueError):jose_profile.validate_pair(broken,short)
    def test_archive_excluded(self):
        self.assertFalse(jose_profile.required("2027-01-03",{"series":"archive"}))
        self.assertFalse(jose_profile.required("2027-01-02",{}))
        self.assertTrue(jose_profile.required("2027-01-03",{}))
    def test_inventory(self):
        result=dict(inventory(ROOT,dt.date(2027,1,2)))
        self.assertEqual(result["2027-01-03_09"],"occupied")
        self.assertEqual(result["2027-01-03_21"],"occupied")
        self.assertIn(result["2027-01-04_09"],("jose_migration","occupied"))
if __name__=="__main__":unittest.main()
