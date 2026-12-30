import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts import publish_daily
from scripts.episode_state import inventory, planned_episode, validate_episode
from scripts.reconcile_publications import reconcile_one
from scripts.series_identity import badge, caption_heading


class IndependentSeries(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "docs/published").mkdir(parents=True)
        for file in ("stories.json", "stories_morning.json"):
            (self.root / file).write_text("[]")

    def schedules(self, morning_series, evening_series):
        for file, series in zip(("stories_morning.json","stories.json"),(morning_series,evening_series)):
            (self.root / file).write_text(json.dumps([{"publish_date":"2026-12-03","series": series}]))

    def receipt(self, key, number, item_id, series=None):
        data={"date":key[:10],"episode_number":number,"instagram_media_id":str(item_id),
              "permalink":"https://www.instagram.com/reel/demo/","verification":"published_media_read_back"}
        if series is not None:
            data["series"]=series
        (self.root / f"docs/published/{key}.json").write_text(json.dumps(data))

    def test_story_archive_story(self):
        self.receipt("2026-12-02",37,500)
        self.schedules("history","archive")
        self.assertEqual(planned_episode("2026-12-03","09",self.root),38)
        self.assertEqual(planned_episode("2026-12-03","21",self.root,anticipate_morning=True),1)
        self.receipt("2026-12-03_09",38,501)
        self.receipt("2026-12-03",1,502,"archive")
        self.assertEqual(planned_episode("2026-12-04","09",self.root),39)
        self.assertEqual(planned_episode("2026-12-03","21",self.root,series="archive"),1)

    def test_reject_stale_series_and_allow_same_number_in_each(self):
        self.schedules("archive","history")
        with self.assertRaisesRegex(ValueError,"Stale episode series"):
            validate_episode("2026-12-03","09",1,self.root,series="history")
        self.receipt("2026-12-01",11,1)
        self.receipt("2026-12-02",11,2,"archive")
        self.assertEqual(inventory(self.root)[0],11)
        self.receipt("2026-12-03_09",11,3,"archive")
        with self.assertRaisesRegex(ValueError,"duplicate"):
            inventory(self.root)

    def test_archive_caption_cover_and_same_slot_duplication_guard(self):
        story={"title":"Tres sonidos","episode_number":1,"series":"archive"}
        self.assertEqual(caption_heading(story),"Archivo UMBRAL 1: Tres sonidos")
        self.assertEqual(badge(story),"ARCHIVO N.º 01")
        day="2026-12-03"
        media={"id":"8","media_product_type":"REELS","caption":publish_daily.daily_marker(day)+" · EPISODIO 1"}
        with patch.object(publish_daily,"read_story",return_value=(story,"")), patch.object(publish_daily,"owned_media",return_value=[media]):
            with self.assertRaisesRegex(RuntimeError,"Official slot already published"):
                publish_daily.already_published(day)
            media["caption"]=publish_daily.daily_marker(day)+" · ARCHIVO 1"
            self.assertEqual(publish_daily.already_published(day)["id"],"8")

    def test_reconciliation_preserves_archive_identity(self):
        key="2026-12-03"
        intent={"date":key,"slot":"21","episode_number":1,"series":"archive","title":"Prueba sintética"}
        media={"id":"8","media_product_type":"REELS","caption":"🩸 UMBRAL · OFICIAL · 2026-12-03 · ARCHIVO 1",
               "timestamp":"2026-12-03T20:01:00Z","permalink":"https://www.instagram.com/reel/sample/"}
        row=reconcile_one(key,intent,{},[media],lambda _: media)
        self.assertEqual(row["series"],"archive")
        self.assertEqual(row["verification"],"published_media_read_back")

    def test_foley_only_changes_the_three_intended_shots(self):
        import numpy as np
        import soundfile as sf
        from scripts.archive_sound import add_archive_foley
        path = self.root / "music.wav"
        sf.write(path,np.zeros((24_000*12,2)),24_000)
        add_archive_foley({"series":"archive","recreated_sounds":["fox","sand","ice"]},[0,2,4,6,8,10,12],self.root)
        track, rate = sf.read(path)
        for n in range(6):
            peak=np.max(np.abs(track[n*rate*2:(n+1)*rate*2]))
            if n%2==0:
                self.assertGreater(peak,.04)
            else:
                self.assertEqual(peak,0)

    def test_pinned_illustrations_cover_both_cut_variants(self):
        from scripts.archive_art import ROOT, load_pinned_images
        cut_index = json.loads((ROOT / "cinematic5/scheduled.json").read_text())
        for key in ("2026-12-03_21", "2026-12-06_09", "2026-12-27_21"):
            cut = cut_index[key]
            self.assertEqual(len(load_pinned_images(cut, self.root)),6)
            reversed_scenes = {**cut, "scenes":list(reversed(cut["scenes"]))}
            with self.assertRaisesRegex(ValueError,"exact title and shot list"):
                load_pinned_images(reversed_scenes, self.root)

    def test_silbido_exact_long_and_short_match_same_original_assets(self):
        from scripts.archive_art import ROOT, load_pinned_images
        long = next(s for s in json.loads((ROOT / "stories.json").read_text())
                    if s.get("publish_date") == "2026-12-27")
        short = json.loads((ROOT / "cinematic5/scheduled.json").read_text())["2026-12-27_21"]
        self.assertEqual(long["scenes"], short["scenes"])
        self.assertEqual(long["visual_pack"], short["visual_pack"])
        self.assertEqual(len(load_pinned_images(long, self.root)), 6)
        self.assertEqual(len(load_pinned_images(short, self.root)), 6)
