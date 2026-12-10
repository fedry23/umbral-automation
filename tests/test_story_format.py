import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from scripts import cinematic5, stage_daily_reel, stage_morning_reel
from scripts.story_format import validate_full_story


class StoryFormatTests(unittest.TestCase):
    def setUp(self):
        self.story = {"narration": "palabra " * 150}
        self.marks = {"intro_end": 3, "outro_start": 55, "duration": 58, "sections": {
            "intro": {"start": 0, "voice_end": 2.5, "end": 3},
            "story": {"start": 3, "voice_end": 54.25, "end": 55},
            "outro": {"start": 55, "voice_end": 58, "end": 58},
        }}

    def test_published_history_requires_independent_voiced_intro_story_and_outro(self):
        validate_full_story(self.story, "2026-12-07", self.marks, 58.04)
        with self.assertRaisesRegex(ValueError, "cierre comprobables"):
            validate_full_story(self.story, "2026-12-07", self.marks, 56.0)
        with self.assertRaisesRegex(ValueError, "cierre comprobables"):
            validate_full_story(self.story, "2026-12-07",
                                {"intro_end": 0, "outro_start": 24, "duration": 25.5}, 25.5)
        self.marks["sections"]["story"]["voice_end"] = 37
        with self.assertRaisesRegex(ValueError, "relato completo"):
            validate_full_story(self.story, "2026-12-07", self.marks, 58.04)
        self.marks["sections"]["story"]["voice_end"] = 54.25
        self.marks["sections"]["outro"]["voice_end"] = 55.2
        with self.assertRaisesRegex(ValueError, "cierre comprobables"):
            validate_full_story(self.story, "2026-12-07", self.marks, 58.04)

    def test_expected_trial_opening_rejects_stale_cached_media(self):
        story = {**self.story, "title": "El pliegue de la postal",
                 "publish_date": "2026-12-11"}
        from scripts.opening_hook import hook_marker
        with self.assertRaisesRegex(ValueError, "Apertura obsoleta"):
            validate_full_story(story, "2026-12-11", self.marks, 58.04)
        self.marks["opening_hook"] = hook_marker(story)
        self.assertIsNotNone(self.marks["opening_hook"])
        validate_full_story(story, "2026-12-11", self.marks, 58.04)
        with self.assertRaisesRegex(ValueError, "Apertura obsoleta"):
            validate_full_story({**story, "title": "Otra Historia"},
                                "2026-12-11", self.marks, 58.04)

    def test_fiction_cannot_choose_short_variant_but_archive_keeps_it(self):
        self.assertIsNone(cinematic5.scheduled_variant(
            {"title": "La escalera del aljibe"}, "2026-12-07", "21"))
        with patch.object(cinematic5, "enabled", return_value=True):
            result = cinematic5.scheduled_variant(
                {"title": "Las piedras que dejan rastro", "series": "archive"}, "2026-12-08", "09")
        self.assertEqual(result["series"], "archive")
        validate_full_story(result, "2026-12-08", {}, 25.5)

    def test_both_publishers_reject_preexisting_short_history_artifact(self):
        day = "2026-12-07"
        raw_story = {**self.story, "cinematic_render": {"format": "cinematic-5"}}
        for stage, slot in ((stage_daily_reel, ""), (stage_morning_reel, "_09")):
            with self.subTest(slot=slot), tempfile.TemporaryDirectory() as work:
                video = f"umbral_20261207{slot}.mp4"
                bundle = io.BytesIO()
                with zipfile.ZipFile(bundle, "w") as archive:
                    for name in (video, "caption.txt", "music.wav", "cover.jpg",
                                 "intro_card.png", "outro_card.png", "branding_timing.json"):
                        archive.writestr(name, "placeholder")
                    archive.writestr("story_used.json", json.dumps(raw_story))
                with patch.object(stage, "OUT", Path(work)), patch.object(stage, "verify_story"), \
                     patch.dict("os.environ", {"UMBRAL_DYNAMIC_EPISODES": "0"}):
                    with self.assertRaisesRegex(ValueError, "abreviada obsoleta"):
                        stage.extract_run_zip(bundle.getvalue(), day)
