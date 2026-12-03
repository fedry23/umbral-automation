import datetime as dt
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zoneinfo import ZoneInfo
from scripts.publication_reliability import morning_generation

class MorningGenerationGateTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.receipt = self.root / "docs/published/2026-12-03_09.json"
        self.receipt.parent.mkdir(parents=True)
    def clock(self, hour, minute=0, day=3):
        return dt.datetime(2026,12,day,hour,minute,tzinfo=ZoneInfo("Europe/Madrid"))
    def test_late_schedule_does_not_render_old_or_future_slot(self):
        self.assertEqual(morning_generation(self.clock(22,42,day=2),self.root),("2026-12-02",False))
        self.assertEqual(morning_generation(self.clock(15),self.root),("2026-12-03",False))
    def test_local_midnight_and_open_recovery_window(self):
        for hour,minute in ((0,0),(1,17),(14,59)):
            self.assertEqual(morning_generation(self.clock(hour,minute),self.root),("2026-12-03",True))
    def test_verified_receipt_skips_current_slot(self):
        self.receipt.write_text(json.dumps({"date":"2026-12-03","slot":"09","instagram_media_id":"123","permalink":"https://www.instagram.com/reel/demo/","verification":"published_media_read_back"}))
        self.assertEqual(morning_generation(self.clock(10),self.root),("2026-12-03",False))
    def test_unverified_receipt_is_not_treated_as_success(self):
        self.receipt.write_text("{}")
        self.assertEqual(morning_generation(self.clock(10),self.root),("2026-12-03",True))
