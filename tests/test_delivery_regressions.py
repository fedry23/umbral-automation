"""Simulated failures only. No live HTTP or Git writes."""
import datetime as dt
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import urllib.error

from PIL import Image, ImageDraw

from image_quality import assess_image
from scripts import finished_reserve as reserve
from scripts import publish_daily as release
from scripts import publication_reliability as guard


class DeliveryTests(unittest.TestCase):
    def clock(self, value):
        return dt.datetime.fromisoformat(value).replace(tzinfo=guard.MADRID)

    def test_release_clock_on_both_dst_transitions_and_late_rollover(self):
        for day in ("2027-03-28", "2027-10-31"):
            for slot, times in (("09", [("08:59", False), ("09:00", True), ("14:59", True),
                                        ("15:00", False), ("21:00", False)]),
                                ("21", [("09:00", False), ("20:59", False), ("21:00", True),
                                        ("23:59", True)])):
                for t, expected in times:
                    with patch.object(release, "SLOT", slot), patch.object(
                            release, "now_local", return_value=self.clock(day + "T" + t)):
                        self.assertEqual(release.slot_open(day, release=True), expected)

    def test_late_jobs_can_recover_until_their_own_cutoff(self):
        for at, result in (("14:59","09"), ("15:00",None), ("20:20",None),
                           ("23:58","21"), ("00:00",None)):
            self.assertEqual(guard.due_slot(self.clock("2026-12-14T"+at))[0], result)

    def test_early_watchdog_only_requests_dated_preparation_once(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, GITHUB_REPOSITORY="o/r"), \
                patch("scripts.editorial_preflight.inspect", return_value=[]), \
                patch.object(guard,"require_open_main") as check, \
                patch.object(guard,"active_publisher",side_effect=[False, True]), \
                patch.object(guard.subprocess,"run") as run:
            for minute in ("13", "43"):
                guard.watchdog(self.clock("2026-12-13T08:"+minute), Path(tmp))
            run.assert_called_once()
            check.assert_called_once_with("o/r", "2026-12-13_09")
            self.assertIn("publish_morning.yml",run.call_args.args[0])
            self.assertIn("recovery_day=2026-12-13",run.call_args.args[0])

    def test_missing_story_prevents_early_dispatch(self):
        with tempfile.TemporaryDirectory() as tmp, patch("scripts.editorial_preflight.inspect",
                return_value=[(0,"2026-12-02","09","missing")]), patch.object(guard.subprocess,"run") as run:
            with self.assertRaisesRegex(RuntimeError, "No valid dated story"):
                guard.watchdog(self.clock("2026-12-02T08:13"), Path(tmp))
            run.assert_not_called()

    def test_midnight_and_declared_offset_anchor_one_civil_week(self):
        for stamp in ("2026-12-15T20:01:00Z", "2026-12-15T23:10:00Z"):
            with patch.object(reserve.editorial, "inspect", return_value=[]) as inspect:
                reserve.require_batch(Path("."), stamp, "2026-12-22", 6)
                inspect.assert_called_once_with(dt.date(2026,12,16),7,root=Path("."))
        with patch.object(reserve.editorial, "inspect", return_value=[(6,"2026-12-22","09","missing")]):
            with self.assertRaisesRegex(ValueError, "13/14"):
                reserve.require_batch(Path("."), stamp, "2026-12-22", 6)
        with self.assertRaisesRegex(ValueError, "mismatch"):
            reserve.require_batch(Path("."), stamp, "2026-12-23", 6)

    def test_meta_transient_code_only_for_container_creation(self):
        for endpoint, retry in [("media",True), ("media_publish",False)]:
            err=urllib.error.HTTPError("https://example.invalid",400,"bad",{},io.BytesIO(b'{"error":{"code":1}}'))
            with patch.dict(os.environ, IG_ACCESS_TOKEN="dummy"), patch.object(
                    release.urllib.request, "urlopen", side_effect=err) as call:
                with self.assertRaises(RuntimeError) as caught:
                    release.api("POST", release.ACCOUNT+"/"+endpoint,{})
                self.assertEqual(isinstance(caught.exception, release.ContainerRejected),retry)
                self.assertEqual(call.call_count,1)

    def test_dec14_container_rechecks_inventory_before_retry(self):
        with patch.object(release,"slot_open",return_value=True), patch.object(
                release, "already_published",return_value=None) as verify, patch.object(
                release.time,"sleep") as pause, patch.object(release,"api",
                side_effect=[release.ContainerRejected(),{"id":"ok"}]) as call:
            self.assertEqual(release.create_container("2030-01-03",{}),{"id":"ok"})
            verify.assert_called_once()
            pause.assert_called_once_with(30)
            self.assertEqual(call.call_count,2)

    def test_duplicate_detected_or_retry_exhausted(self):
        for other,count in ((True,1),(False,3)):
            with patch.object(release,"slot_open",return_value=True), patch.object(
                    release,"already_published",return_value=other), patch.object(release.time,"sleep"), \
                    patch.object(release,"api",side_effect=release.ContainerRejected()) as call:
                with self.assertRaises(RuntimeError):
                    release.create_container("2030-01-03",{})
                self.assertEqual(call.call_count,count)

    def test_unknown_network_outcome_and_restart_cannot_double_post(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)
            day="2026-12-14"
            (out/"prepared.json").write_text(json.dumps({"date":day,"status":"prepared","container":"123"}))
            intent=out/"intent.json"
            with patch.object(release,"OUT",out), patch.object(release,"SLOT","09"), \
                    patch.object(release,"now_local",return_value=self.clock(day+"T09:10")), \
                    patch.object(release,"intent_path",return_value=intent), \
                    patch.object(release,"already_published",return_value=None), \
                    patch.object(release,"persist_intent",side_effect=lambda *a:intent.touch()), \
                    patch.object(release,"api",side_effect=TimeoutError()) as api:
                for _ in range(2):
                    with self.assertRaises(RuntimeError):
                        release.publish(day)
                api.assert_called_once_with("POST",release.ACCOUNT+"/media_publish",{"creation_id":"123"})

    def test_invalid_or_expiring_permissions_block_preparation(self):
        now=self.clock("2026-12-14T08:10")
        for missing in [True,False]:
            details={"is_valid":True,"expires_at":int(now.timestamp()+10),
                     "scopes":[] if missing else ["instagram_content_publish"]}
            with patch.dict(os.environ,IG_ACCESS_TOKEN="dummy"), patch.object(
                    release,"now_local",return_value=now), patch.object(release,"api",
                    side_effect=[{"username":"umbral.terror"},{"data":details}]) as call:
                with self.assertRaises(RuntimeError):
                    release.token_preflight()
                self.assertTrue(all(c.args[0]=="GET" for c in call.call_args_list))

    def test_split_panel_is_rejected_but_one_horizon_is_not(self):
        image=Image.new("RGB",(512,896),(35,40,47))
        draw=ImageDraw.Draw(image)
        draw.line((0,745,511,745),fill="white",width=4)
        self.assertNotIn("split_panel",assess_image(image)[1])
        draw.line((252,0,252,472),fill="white",width=4)
        self.assertIn("split_panel",assess_image(image)[1])
