"""Simulated delayed and incomplete schedules. Never dispatch a real run."""
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts import publication_reliability as guard, publish_daily as release, visual_holds


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.day = "2026-12-27"
        self.tree = {"truncated": False, "tree": [{"path": "docs/published"}, {"path": "docs/pending"}]}

    def clock(self, hm, day=None):
        return dt.datetime.fromisoformat((day or self.day) + "T" + hm).replace(tzinfo=guard.MADRID)

    def test_madrid_preparation_and_release_gap_including_dst(self):
        for day in (self.day, "2027-03-28", "2027-10-31"):
            for hm, slot in (("05:29", None), ("05:30", "09"), ("06:18", "09"),
                             ("09:00", "09"), ("09:08", "09"), ("14:59", "09"),
                             ("15:00", None), ("17:29", None), ("17:30", "21"),
                             ("18:23", "21"), ("20:19", "21"), ("21:07", "21"),
                             ("23:59", "21"), ("00:00", None)):
                with self.subTest(day=day, hm=hm):
                    utc = self.clock(hm, day).astimezone(dt.timezone.utc)
                    self.assertEqual(guard.watchdog_slot(utc)[0], slot)

    @patch.dict(os.environ, GITHUB_REPOSITORY="o/r")
    @patch("scripts.editorial_preflight.inspect", return_value=[])
    def test_delayed_alarm_rechecks_main_before_one_dated_request(self, inspect):
        for state in ("idle", "intent", "receipt", "truncated", "missing"):
            tree = dict(self.tree, tree=list(self.tree["tree"]))
            if state == "truncated":
                tree["truncated"] = True
            if state == "missing":
                tree["tree"].pop()
            if state in ("intent", "receipt"):
                folder = "pending" if state == "intent" else "published"
                tree["tree"].append({"path": f"docs/{folder}/{self.day}.json"})
            with (self.subTest(state=state), patch.object(guard.subprocess, "run") as run,
                  patch.object(guard, "gh_json", side_effect=[{"workflow_runs": []}, tree])):
                if state == "idle":
                    guard.watchdog(self.clock("18:23"), self.root)
                    run.assert_called_once_with(["gh", "workflow", "run", "publish_daily.yml",
                        "--repo", "o/r", "--ref", "main", "-f", "recovery_day=" + self.day], check=True)
                else:
                    with self.assertRaises(RuntimeError):
                        guard.watchdog(self.clock("18:23"), self.root)
                    run.assert_not_called()

    def test_delayed_rescue_also_requires_a_dated_story(self):
        with patch("scripts.editorial_preflight.inspect", return_value=[("missing",)]), \
                patch.object(guard.subprocess, "run") as run:
            with self.assertRaisesRegex(RuntimeError, "No valid dated story"):
                guard.watchdog(self.clock("21:17"), self.root)
            run.assert_not_called()

    def test_transport_retries_reads_only(self):
        error = subprocess.CalledProcessError(1, ["gh"], stderr="gh: unavailable (HTTP 503)")
        with patch.object(guard.time, "sleep"), patch.object(guard.subprocess, "check_output",
                side_effect=[error, subprocess.TimeoutExpired(["gh"], 20), '{"jobs":[]}']) as call:
            self.assertEqual(guard.gh_json("repos/o/r/actions/runs/99/jobs"), {"jobs": []})
            self.assertEqual(call.call_count, 3)
            self.assertTrue(all(c.args[0][:2] == ["gh", "api"] for c in call.call_args_list))
        with patch.object(guard.subprocess, "check_output", side_effect=subprocess.CalledProcessError(
                1, ["gh"], stderr="gh: (HTTP 403)")) as call:
            with self.assertRaises(subprocess.CalledProcessError):
                guard.gh_json("repos/o/r/actions/runs")
            call.assert_called_once()

    def test_second_page_publisher_blocks_duplicate_wrapper(self):
        row = dict(id=202, created_at=self.day+"T17:15:00Z", status="in_progress",
                   path=".github/workflows/publish_backup.yml")
        pages = [{"workflow_runs": [dict(row, status="completed")]*100},
                 {"workflow_runs": [row]}, {"jobs": [{"name": "respaldo / publicar", "status": "queued"}]}]
        with patch.object(guard, "gh_json", side_effect=pages) as get:
            self.assertTrue(guard.active_publisher("o/r", "21", self.day, self.clock("20:18")))
            self.assertIn("page=2", get.call_args_list[1].args[0])

    def test_shared_router_grace_expires_and_morning_event_cannot_mask_evening(self):
        row = dict(id=42, created_at=self.day+"T17:10:00Z", status="in_progress",
                   path=".github/workflows/umbral3_hf_storage.yml")
        for event, hm, expected in (("push", "18:17", True), ("push", "18:18", False),
                                    ("workflow_run", "18:15", False)):
            with patch.object(guard, "gh_json", side_effect=[
                    {"workflow_runs": [dict(row, event=event)]},
                    {"jobs": [{"name": "live-routing", "status": "in_progress"}]}]):
                self.assertEqual(guard.active_publisher("o/r", "21", self.day, self.clock(hm)), expected)

    def test_pending_skips_morning_regeneration(self):
        folder = self.root / "docs/pending"
        folder.mkdir(parents=True)
        (folder / (self.day+"_09.json")).write_text("{}")
        self.assertEqual(guard.morning_generation(self.clock("09:01"), self.root), (self.day, False))

    def test_new_rejection_while_waiting_stops_before_durable_intent(self):
        ledger = self.root / "holds.json"
        receipt = self.root / "intent.json"
        day = "2099-12-27"
        (self.root / "stories.json").write_text(json.dumps([{"publish_date": day}]))
        video = self.root / "umbral_20991227.mp4"
        held = hashlib.sha256(b"held").hexdigest()
        def refresh(*args, **kwargs):
            ledger.write_text(json.dumps({"version": 1, "holds": [
                {"date": day, "slot": "21", "sha256": held, "reason": "incorrect shot"}]}))
        for remux in (False, True):
            video.write_bytes(b"remux" if remux else b"held")
            if remux:
                (self.root / "story_motion.json").write_text(json.dumps({"video_sha256": held}))
            with (patch.dict(os.environ, {"UMBRAL_DURABLE_GUARD": "1", "UMBRAL_DYNAMIC_EPISODES": "1"}),
                  patch.object(release, "OUT", self.root), patch.object(release, "SLOT", "21"),
                  patch.object(visual_holds, "REGISTRY", ledger), patch.object(release, "check_episode"),
                  patch.object(release, "intent_path", return_value=receipt),
                  patch.object(release, "read_story", return_value=({}, "")),
                  patch("scripts.series_identity.CATALOGS", {"21": self.root/"stories.json"}),
                  patch.object(subprocess, "run", side_effect=refresh) as command,
                  patch.object(release, "api") as api):
                with self.assertRaises(visual_holds.VisualHoldError):
                    release.persist_intent(day, {})
                command.assert_called_once_with(["git","pull","--rebase","origin","main"], check=True)
                api.assert_not_called()
                self.assertFalse(receipt.exists())
