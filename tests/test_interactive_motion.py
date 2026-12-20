import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
from PIL import Image, ImageChops, ImageDraw
import soundfile as sf

from music_engine import RATE, generate_ambient_score, speech_gain
from scripts.interactive_motion import Shot, plan


class InteractiveMotionTests(unittest.TestCase):
    def test_six_approved_effects_per_branch(self):
        arc = json.loads(Path("interactive/el-saco.json").read_text())
        self.assertEqual(set(arc["branches"]), {"A","B","AA","AB","BA","BB"})
        for story, _ in arc["branches"].values():
            shots = story["storyboard"]["shots"]
            self.assertEqual(len(plan(story, shots)), 6)
            with self.assertRaises(ValueError):
                plan(story, [dict(shots[0], action="unapproved"), *shots[1:]])
        self.assertEqual(plan({}, []), ())
        self.assertEqual(plan({"interactive":{"id":"el-saco","path":""}}, []), ())

    def test_action_changes_pixels_without_moving_camera(self):
        image = Image.new("RGB", (720,1280), (25,34,26))
        brush = ImageDraw.Draw(image)
        brush.rectangle((325,602,392,681), fill=(195,146,67))
        brush.rectangle((283,490,336,584), fill=(61,122,60))
        brush.rectangle((400,650,500,700), fill=(183,59,43))
        for kind in ("fabric","rope","wool","fiber","lantern","glint","snow","rising_snow","steam"):
            with self.subTest(kind=kind):
                shot=Shot(image, kind, 2)
                a, b = shot.frame(.08), shot.frame(.71)
                self.assertIsNotNone(ImageChops.difference(a,b).getbbox())
                if kind not in ("snow", "rising_snow", "steam"):
                    self.assertIsNone(ImageChops.difference(a,b).crop((0,0,50,1280)).getbbox())

    def test_interactive_bed_is_audible_but_below_the_actual_voice(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            cues = [(1., 4., "La cuerda se tensó.")]
            time = np.arange(6*RATE)/RATE
            original_voice = .11*np.sin(2*np.pi*200*time)
            sf.write(out/"voice.wav", original_voice, RATE)
            score, rate = sf.read(generate_ambient_score(6., cues, out, interactive=True))
            self.assertEqual(rate, RATE)
            mask = speech_gain(len(score), cues) <= .48001
            rms = lambda y: np.sqrt(np.mean(y*y))
            self.assertGreater(rms(score[mask]), .0003)
            self.assertGreater(rms(score[mask])/rms(original_voice[mask]), .16)
            self.assertLessEqual(rms(score[mask])/rms(original_voice[mask]), .213)
            profile = json.loads((out/"music_profile.json").read_text())
            self.assertEqual(profile["score"], "umbral-interactive-dread-v2")
            self.assertLess(abs(score[-1]), .0001)
