import datetime as dt
import json
from pathlib import Path
import tempfile
import unittest

from scripts.opening_hook import opening_hooks
from scripts.opening_trial import assignment, evaluate, fingerprint, visible
from scripts.technical_learning import frozen_mix


class OpeningTrial(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        (self.root / "learning").mkdir()
        self.policy = self.root / "learning/technical-policy.json"
        self.policy.write_text('{"schema":1,"experiment":"music-balance-v1","mode":"hold"}')
        self.day = "2030-01-02"
        self.story = {"publish_date": self.day, "title": "La luz", "editorial_protocol": "fixed-v1"}
        self.c = dict(date=self.day, slot="09", hook="Las sombras se encendieron.", index=0,
                      sha256=fingerprint(self.story), reviewed=True)
        self.safe = dict(now=dt.datetime(2030, 1, 1, tzinfo=dt.timezone.utc), idle=True,
                         approved=True, pilot_closed=True)
        self.catalog = self.root / "stories_morning.json"
        self.catalog.write_text(json.dumps([self.story]))

    def plan(self, **kw):
        return assignment(self.root, self.c, **{**self.safe, **kw})

    def test_fail_closed(self):
        self.assertTrue(self.plan()["hooks"])
        for flag in ("idle", "approved", "pilot_closed"):
            self.assertIsNone(self.plan(**{flag: False}))
        self.assertIsNone(self.plan(now=self.safe["now"].replace(hour=23)))
        for policy in ({}, {"schema": True, "mode":"hold", "experiment":"music-balance-v1"},
                       {"schema":1, "mode":"experiment","experiment":"music-balance-v1"}):
            self.assertFalse(frozen_mix(policy))
            self.policy.write_text(json.dumps(policy))
            self.assertIsNone(self.plan())

    def test_script_change_archive_or_materialized_slot(self):
        archive = dict(self.story, series="archive")
        self.catalog.write_text(json.dumps([archive]))
        self.c["sha256"] = fingerprint(archive)
        self.assertIsNone(self.plan())
        self.catalog.write_text(json.dumps([self.story]))
        self.assertIsNone(self.plan())
        self.c["sha256"] = fingerprint(self.story)
        for folder, ext in (("pending","json"), ("published","json"), ("reels","mp4")):
            path = self.root / "docs" / folder / ("2030-01-02_09." + ext)
            path.parent.mkdir(parents=True)
            path.touch()
            self.assertIsNone(self.plan())
            path.unlink()

    def test_rotation(self):
        (self.root / "stories.json").write_text(self.catalog.read_text())
        for slot in ("09","21"):
            self.c["slot"] = slot
            for block in range(5):
                arms = []
                for i in range(5):
                    self.c["index"] = block * 5 + i
                    arms.append(self.plan()["arm"])
                self.assertEqual(arms.count("anomaly"), 1)

    def test_insufficient_or_incompatible_data_never_wins(self):
        rows = [dict(media_id=str(i), source="Windsor.ai Instagram", series="history",
                     protocol="fixed-v1", verification="published_media_read_back", assigned=True,
                     cover_matched=True, frame_checked=True, quality_passed=True, window_verified=True,
                     age_hours=24, reach=50, duration_seconds=65, watch_seconds=10, skip=.5 if i%5==0 else .7,
                     slot="09" if i%2 else "21", arm="anomaly" if i%5==0 else "control",
                     technical_profile=dict(experiment="music-balance-v1",arm="control",music_gain=1.0))
                for i in range(50)]
        self.assertEqual(evaluate(rows)["decision"], "review")
        self.assertEqual(evaluate(rows[1:])["decision"], "hold")
        for change in (dict(reach=49),dict(media_id="1"),dict(skip=None),dict(age_hours=28),
                       dict(frame_checked=False),dict(window_verified=False),dict(series="archive"),
                       dict(technical_profile=dict(experiment="music-balance-v1",arm="music-minus-1.4db",music_gain=.85))):
            self.assertEqual(evaluate([{**rows[0], **change}, *rows[1:]])["decision"],"hold")
        harm = [dict(r, skip=.85) if r["arm"]=="anomaly" else r for r in rows]
        self.assertEqual(evaluate(harm)["decision"], "revert")

    def test_dated_exposures_in_available_official_mp4s(self):
        # A partial checkout may not include archived binaries. Check every present file.
        for key, text in opening_hooks().items():
            day, title = key.split("|", 1)
            for suffix in ("", "_09"):
                receipt = Path("docs/published") / (day + suffix + ".json")
                video = Path("docs/reels") / (day + suffix + ".mp4")
                if not receipt.exists() or not video.exists():
                    continue
                actual = json.loads(receipt.read_text())
                if actual["title"] != title:
                    continue
                self.assertTrue(visible(video, text), key)
                self.assertFalse(visible(video, "Texto ajeno al relato."), key)
                print("Verified opening pixels", video.name)
