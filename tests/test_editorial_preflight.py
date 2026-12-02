import copy
import datetime as dt
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.editorial_preflight import ROOT, inspect


class EditorialPreflightTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "cinematic5").mkdir()
        self.cut = json.loads((ROOT / "cinematic5/scheduled.json").read_text())["2026-12-01_21"]
        self.story = next(s for s in json.loads((ROOT / "stories.json").read_text())
                          if s.get("publish_date") == "2026-12-01")
        self.cut["caption"] = self.story["caption"]
        self.when = dt.date(2026, 12, 1)
        self.write("cinematic5/policy.json", {"version":1,"enabled":True})
        self.write("cinematic5/scheduled.json", {"2026-12-01_21":self.cut})
        self.write("stories.json", [self.story])
        self.write("stories_morning.json", [])

    def write(self, name, data):
        (self.root / name).write_text(json.dumps(data), encoding="utf-8")

    def test_exact_slot_and_date(self):
        issues = inspect(self.when, 2, root=self.root)
        self.assertEqual([(i[1], i[2]) for i in issues],
                         [("2026-12-01","09"),("2026-12-02","09"),("2026-12-02","21")])

    def test_bad_cut_does_not_disable_valid_long_fallback(self):
        self.cut["caption"] = "Diferente"
        self.write("cinematic5/scheduled.json", {"2026-12-01_21":self.cut})
        self.assertEqual(len(inspect(self.when, 1, ("21",), self.root)), 1)
        self.assertFalse(inspect(self.when, 1, ("21",), self.root, require_cinematic=False))

    def test_cross_slot_reuse_and_duplicate_date_fail(self):
        copy_story = {**copy.deepcopy(self.story), "publish_date":"2026-11-30"}
        self.write("stories_morning.json", [copy_story])
        self.assertIn("repetidos", inspect(self.when, 1, ("21",), self.root)[0][3])
        self.write("stories.json", [self.story, self.story])
        self.assertIn("2 relatos", inspect(self.when, 1, ("21",), self.root)[0][3])
