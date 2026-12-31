"""Private candidate generation must never compete with reviewed image packs."""
import datetime as dt
import unittest
from unittest.mock import Mock, patch

from scripts import umbral3_refill_gate as gate


class PinnedVisualsTests(unittest.TestCase):
    def test_exact_pinned_slots_never_offer_generic_media(self):
        for slot in ("09", "21"):
            for day in range(1, 5):
                target = dt.date(2027, 1, day)
                with self.subTest(slot=slot, day=day), patch.object(gate, "find") as find:
                    result = gate.check(Mock(), target - dt.timedelta(days=7), slot)
                    self.assertTrue(result["pinned_visuals"])
                    self.assertFalse(result["generate"])
                    self.assertFalse(result["ready_to_publish"])
                    self.assertNotIn("stored_full_candidate", result)
                    find.assert_not_called()

    def test_stale_pinned_story_is_an_error_not_a_fallback(self):
        data = gate.catalogs()
        row = next(s for s in data["09"] if s.get("publish_date") == "2027-01-01")
        row["visual_pack"] = "plomada-laton"
        with patch.object(gate, "find") as find, self.assertRaises(ValueError):
            gate.check(Mock(), dt.date(2026, 12, 25), "09", data)
        find.assert_not_called()

    def test_backlog_keeps_looking_after_pinned_dates(self):
        def fake(store, past, slot, catalogs):
            day = past + dt.timedelta(days=7)
            if day.day < 5:
                return {"generate": False, "pinned_visuals": True}
            return {"date": day.isoformat(), "generate": True}

        with patch.object(gate, "check", side_effect=fake):
            result = gate.recover_backlog(Mock(), dt.date(2026, 12, 31), "09")
        self.assertEqual(result["date"], "2027-01-05")
        self.assertEqual(result["checked_future_dates"], 5)
        self.assertEqual(len(result["finished_reserve_dates"]), 4)
        self.assertFalse(result["all_slots_complete"])

    def test_pins_are_not_verified_video_packages(self):
        with patch.object(gate, "check", return_value={"generate": False, "pinned_visuals": True}):
            result = gate.recover_backlog(Mock(), dt.date(2026, 12, 31), "21")
        self.assertEqual(len(result["finished_reserve_dates"]), 7)
        self.assertFalse(result["generate"])
        self.assertFalse(result["all_slots_complete"])
