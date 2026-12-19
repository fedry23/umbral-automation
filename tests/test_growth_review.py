import unittest
from scripts.growth_review import ACCOUNT, summarize


class PrivateReviewTests(unittest.TestCase):
    def setUp(self):
        self.r = dict(instagram_media_id="123", published_at="2026-12-20T20:00:00Z",
                      verification="published_media_read_back", slot="21", duration_seconds=65,
                      permalink="one", opening_hook_version="scene-first-v1")
        self.row = dict(media_id="123", media_permalink="one", media_reach=12,
                        media_reel_avg_watch_time=6500, media_reel_skip_rate=.6, media_saved=0)
        self.sample = dict(account=ACCOUNT, source="Windsor.ai Instagram",
                           retrieved_at="2026-12-21T20:15:00Z", rows=[self.row],
                           profile=dict(username="umbral.terror", followers_count=12))

    def test_selects_nearest_age_once_and_keeps_real_zero(self):
        later = {**self.sample, "retrieved_at":"2026-12-21T22:00:00Z",
                 "profile":dict(username="umbral.terror", followers_count=11),
                 "rows":[dict(self.row,media_reach=19)]}
        a = summarize([self.r], [later, self.sample, self.sample])
        self.assertEqual(a["matched_posts"], 1)
        self.assertEqual(a["net_followers"], -1)
        self.assertIsNone(a["followers_attributed_to_reels"])
        group = a["groups"][0]
        self.assertEqual(group["median_reach"], 12)
        self.assertEqual(group["median_watch_fraction"], .1)
        self.assertIsNone(group["shares"])
        self.assertEqual(group["saves"], 0)
        self.assertFalse(a["automatic_changes"])

    def test_unmatched_and_unverified_stay_out(self):
        for rec in (dict(self.r, verification="pending"), dict(self.r, permalink="two"),
                    dict(self.r, slot="invalid"), dict(self.r, published_at="2026-12-20")):
            self.assertEqual(summarize([rec],[self.sample])["matched_posts"], 0)
        self.assertEqual(summarize([self.r,self.r],[self.sample])["matched_posts"], 0)
        for sample in (dict(self.sample, source="other"),dict(self.sample,account="other"),
                       dict(self.sample,rows=[dict(self.row,media_reel_skip_rate=None)])):
            self.assertEqual(summarize([self.r],[sample])["matched_posts"], 0)
        self.assertEqual(summarize([self.r],[self.sample],hours=72)["matched_posts"], 0)
        self.assertIsNone(summarize([self.r],[self.sample])["net_followers"])

    def test_never_pools_series_slot_format_or_duration(self):
        for change in (dict(series="archive"),dict(slot="09"),dict(render_format="cinematic-5"),
                       dict(duration_seconds=76),dict(opening_hook_version="opening-hook-v1")):
            other = dict(self.r, instagram_media_id="456", **change)
            data = dict(self.sample,rows=[self.row,dict(self.row,media_id="456")])
            self.assertEqual(len(summarize([self.r,other],[data])["groups"]),2)
