"""Opening experiment: output pixels change only on the assigned intros."""
import json
from pathlib import Path
from unittest.mock import patch
import unittest

from PIL import Image, ImageChops
from scripts.brand_animation import frame
from scripts.brand_cards import draw_opening_hook, opening_hooks

ROOT = Path(__file__).resolve().parents[1]


class OpeningHooksTests(unittest.TestCase):
    def test_trial_is_dated_and_matches_exactly_four_scheduled_stories(self):
        hooks = opening_hooks()
        self.assertEqual(len(hooks), 4)
        counts = {}
        for file in ("stories.json", "stories_morning.json"):
            stories = json.loads((ROOT / file).read_text(encoding="utf-8"))
            selected = [s for s in stories if f'{s.get("publish_date")}|{s["title"]}' in hooks]
            counts[file] = len(selected)
            for story in selected:
                self.assertNotEqual(story.get("series"), "archive")
                for size, y in (((512, 896), 255), ((720, 1280), 448)):
                    before = Image.new("RGB", size)
                    after = before.copy()
                    draw_opening_hook(after, story, y)
                    box = ImageChops.difference(before, after).getbbox()
                    self.assertIsNotNone(box)
                    self.assertLess(box[3], 430 if size[0] == 512 else 690)
        self.assertEqual(set(counts.values()), {2})

    def test_exact_date_title_archive_and_outro_are_isolated(self):
        story = {"title": "El pliegue de la postal", "publish_date": "2026-12-11",
                 "episode_number": 52}
        first = frame(story, "intro", 0, 4)
        with patch("scripts.brand_cards.opening_hooks", return_value={}):
            normal_first = frame(story, "intro", 0, 4)
            normal_later = frame(story, "intro", 1.5, 4)
            normal_outro = frame(story, "outro", 1.5, 4)
        self.assertIsNotNone(ImageChops.difference(first, normal_first).getbbox())
        box = ImageChops.difference(frame(story, "intro", 1.5, 4), normal_later).getbbox()
        self.assertGreaterEqual(box[1], 430)
        self.assertLess(box[3], 690)
        self.assertIsNone(ImageChops.difference(frame(story, "outro", 1.5, 4), normal_outro).getbbox())
        for change in ({"publish_date": "2026-12-12"}, {"title": "Otro relato"}, {"series": "archive"}):
            canvas = Image.new("RGB", (720, 1280))
            draw_opening_hook(canvas, {**story, **change}, 448)
            self.assertIsNone(canvas.getbbox())
