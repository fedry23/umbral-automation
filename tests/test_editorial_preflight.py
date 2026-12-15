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


class ReserveCommandTests(unittest.TestCase):
    def invoke(self, issues, *args):
        import contextlib
        import io
        from unittest.mock import patch
        from scripts import editorial_preflight as check

        output = io.StringIO()
        with patch.object(check, "inspect", return_value=issues) as run, \
                patch("sys.argv", ["preflight", "--date", "2026-12-15", *args]), \
                contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            code = check.main()
        return code, output.getvalue(), run

    def test_strict_detects_both_slots_missing_on_last_day(self):
        missing = [(6, "2026-12-22", slot, "Falta relato") for slot in ("09", "21")]
        code, log, run = self.invoke(missing, "--reserve", "--strict")
        self.assertEqual(code, 1)
        self.assertIn("12/14", log)
        self.assertEqual(log.count("::error::"), 2)
        run.assert_called_once_with(dt.date(2026, 12, 16), 7)

    def test_existing_warning_window_is_unchanged(self):
        code, log, _ = self.invoke([(3, "2026-12-19", "09", "Falta")], "--reserve")
        self.assertEqual(code, 0)
        self.assertIn("::warning::", log)
        self.assertIn("13/14", log)
        code, log, _ = self.invoke([(2, "2026-12-18", "09", "Falta")], "--reserve")
        self.assertEqual(code, 1)
        self.assertIn("::error::", log)

    def test_complete_editorial_queue_does_not_claim_ready_media(self):
        code, log, _ = self.invoke([], "--reserve", "--strict")
        self.assertEqual(code, 0)
        self.assertIn("14/14", log)
        self.assertIn("no valida los MP4", log)

    def test_slot_still_checks_the_long_version_independently(self):
        code, _, run = self.invoke([], "--slot", "09")
        self.assertEqual(code, 0)
        run.assert_called_once_with(dt.date(2026, 12, 15), 1, ("09",),
                                    require_cinematic=False)

    def test_strict_cannot_be_used_for_a_single_slot(self):
        with self.assertRaises(SystemExit) as error:
            self.invoke([], "--slot", "21", "--strict")
        self.assertEqual(error.exception.code, 2)
