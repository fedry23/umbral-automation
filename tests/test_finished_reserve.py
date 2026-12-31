from contextlib import redirect_stdout
import datetime as dt
import io
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
import zipfile

from scripts import finished_reserve as reserve
from scripts.editorial_preflight import MADRID


class FinishedReserveTests(unittest.TestCase):
    def setUp(self):
        self.plan = dict(version=1, date="2026-12-11", slot="09", number=51,
                         profile={"id": "standard"}, story={"title": "Original"}, cut=None)

    def test_forecast_does_not_consume_official_numbers_and_keeps_series_separate(self):
        start = dt.datetime(2026, 12, 11, 7, tzinfo=MADRID)
        given = {"2026-12-11_09":"history", "2026-12-11_21":"archive",
                 "2026-12-12_09":"history", "2026-12-12_21":"archive"}
        with patch.object(reserve, "inventory", return_value=(50, {"previous":
                    {"series":"archive","episode_number":3}})), \
             patch.object(reserve, "dated_story", side_effect=lambda r,d,s: {"series":given[f"{d}_{s}"]}), \
             patch.object(reserve.editorial, "inspect", return_value=[]), \
             patch.object(reserve, "spec", side_effect=lambda r,d,s,n,story: (d,s,n)):
            got=list(reserve.forecast(Path("."), start, days=2))
        self.assertEqual(got, [("2026-12-11","09",51),("2026-12-11","21",4),
                               ("2026-12-12","09",52),("2026-12-12","21",5)])

    def test_late_morning_can_still_consume_number_without_replanning_that_slot(self):
        def project(hour):
            now = dt.datetime(2026, 12, 11, hour, 10, tzinfo=MADRID)
            with patch.object(reserve, "inventory", return_value=(50, {})), \
                 patch.object(reserve, "dated_story", return_value={"series":"history"}), \
                 patch.object(reserve.editorial, "inspect", return_value=[]), \
                 patch.object(reserve, "spec", side_effect=lambda r,d,s,n,story: (d,s,n)):
                return list(reserve.forecast(Path("."), now, days=1))
        self.assertEqual(project(10)[0], ("2026-12-11","21",52))
        self.assertEqual(project(15)[0], ("2026-12-11","21",51))

    def test_unknown_slot_does_not_guess_subsequent_number(self):
        start = dt.datetime(2026, 12, 11, 7, tzinfo=MADRID)
        with patch.object(reserve, "inventory", return_value=(50, {})), \
             patch.object(reserve, "dated_story", side_effect=ValueError("no catalog")):
            got=list(reserve.forecast(Path("."), start))
        self.assertEqual(len(got), 1)
        self.assertIn("error", got[0])

    def test_render_logs_dated_slot_before_rejected_scene(self):
        fake = SimpleNamespace(render_story_media=Mock(side_effect=RuntimeError("scene rejected")))
        stream = io.StringIO()
        with patch.object(reserve, "read", return_value=self.plan), \
             patch.dict("sys.modules", {"render": fake}), \
             patch("sys.argv", ["reserve", "--mode", "render", "--plan-file", "plan.json",
                                 "--directory", "unused"]), redirect_stdout(stream):
            with self.assertRaises(RuntimeError):
                reserve.main()
        self.assertIn("UMBRAL_FINISHED_RENDERING=2026-12-11 09:00", stream.getvalue())
        fake.render_story_media.assert_called_once()

    def test_batch_never_replans_a_confirmed_morning_or_counts_it_as_ready(self):
        day = "2026-12-11"
        with tempfile.TemporaryDirectory() as d:
            output = Path(d) / "output"
            env = dict(BOOTSTRAP="true", OFFSET="0", PUSHED_AT=day+"T13:00:00Z",
                       GITHUB_OUTPUT=str(output))
            now = dt.datetime(2026, 12, 11, 16, tzinfo=MADRID)
            log = io.StringIO()
            receipts = {day+"_09": {"verification": "published_media_read_back"}}
            with patch.dict("os.environ", env), patch("sys.argv", [
                    "reserve", "--mode", "plan", "--date", day, "--slot", "09"]), \
                 patch.object(reserve, "require_batch") as batch, \
                 patch.object(reserve, "inventory", return_value=(51, receipts)), \
                 patch("scripts.umbral3_hf_storage.HfBucketStore.from_oidc") as oidc, \
                 patch.object(reserve, "forecast", return_value=[]) as forecast, \
                 patch.object(reserve.dt, "datetime", wraps=dt.datetime) as clock, redirect_stdout(log):
                clock.now.return_value = now
                reserve.main()
                batch.assert_called_once()
                self.assertEqual(output.read_text(), "render=false\n")
                self.assertNotIn("UMBRAL_RESERVE_READY", log.getvalue())
                oidc.assert_not_called()
                forecast.assert_not_called()
                # Neither a different slot nor an unverified receipt is sufficient.
                for row in ({day: receipts[day+"_09"]}, {day+"_09": {}}):
                    with patch.object(reserve, "inventory", return_value=(51, row)), \
                            self.assertRaisesRegex(ValueError, "Franja de la tanda"):
                        reserve.main()

    def test_key_changes_on_new_profile_number_or_series(self):
        for changed in ({"number":52}, {"profile":{}}, {"slot":"21"}, {"story":{}}, {"cut":{}}):
            self.assertNotEqual(reserve.key(self.plan), reserve.key({**self.plan, **changed}))

    def test_requires_matching_action_or_verified_pinned_source(self):
        reserve.visual_gate([{"scene":1,"semantic_match":True},
                             {"scene":2,"source":"pinned_original_illustration"}], 2)
        for row in ({"scene":1}, {"scene":1,"semantic_match":False},
                    {"scene":1,"semantic_match":True,"visual_review_required":True},
                    {"scene":2,"semantic_match":True}):
            with self.assertRaises(ValueError):
                reserve.visual_gate([row], 1)

    def test_media_package_rejects_stale_number_and_bad_or_duplicate_members(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            for name in (*reserve.FILES,reserve.video_name(self.plan)):
                (folder/name).write_bytes(name.encode())
            with patch.object(reserve, "validate_media", return_value=66.3):
                raw=reserve.pack(folder,self.plan)
                dest=folder/"restored"
                self.assertEqual(reserve.unpack(raw,self.plan,dest)["duration"],66.3)
                self.assertEqual((dest/"cover.jpg").read_bytes(),b"cover.jpg")
            with self.assertRaisesRegex(ValueError, "otra fecha"):
                reserve.unpack(raw,{**self.plan,"number":53})
            changed=io.BytesIO()
            with zipfile.ZipFile(io.BytesIO(raw)) as z, zipfile.ZipFile(changed,"w") as out:
                for name in z.namelist():
                    out.writestr(name,b"changed" if name=="cover.jpg" else z.read(name))
            with self.assertRaisesRegex(ValueError,"Hash"):
                reserve.unpack(changed.getvalue(),self.plan)
            with self.assertRaises(FileExistsError):
                reserve.unpack(raw,self.plan,dest)


if __name__ == "__main__":
    unittest.main()
