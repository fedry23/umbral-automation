"""Regression cases for production narration, delivery, the audit and both catalogues."""
import copy
import datetime as dt
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import soundfile as sf

import audio_engine
import render
from scripts import caption_copy, publish_daily, scene_first
from scripts.audit_reel_quality import audit
from scripts.editorial_preflight import inspect
from scripts.opening_hook import hook_marker
from scripts.series_identity import caption_heading
from scripts.story_format import validate_full_story
from scripts.storyboard import shot_boundaries
from scripts.technical_learning import load_profile


def entries():
    for path in ("stories_morning.json", "stories.json"):
        for s in json.loads(Path(path).read_text()):
            if scene_first.enabled(s):
                yield s


class SceneFirstTests(unittest.TestCase):
    def test_release_catalogs_and_scene_contract(self):
        self.assertFalse(inspect(dt.date(2026, 12, 20), 7))
        self.assertTrue(list(entries()))
        for s in entries():
            with self.subTest(s["title"]):
                hook, rest, shots = scene_first.split(s)
                self.assertEqual(hook + " " + rest, s["narration"])
                self.assertEqual(" ".join(t["narration"] for t in shots), rest)
                self.assertTrue(s["storyboard"]["shots"][0]["narration"].startswith(hook))
                caption_copy.validate_copy(s)
                self.assertIn(s["cover_scene_index"], range(len(s["scenes"])))
                self.assertNotEqual(s.get("series"), "archive")
                self.assertEqual(hook_marker(s)["version"], scene_first.VERSION)

    def test_does_not_change_prepared_audio(self):
        self.assertEqual(load_profile("2026-12-20", "09")["music_gain"], .85)
        self.assertEqual(load_profile("2026-12-20", "21")["music_gain"], 1.)
        self.assertEqual(load_profile("2026-12-22", "21")["music_gain"], 1.)
        self.assertEqual(load_profile("2026-12-23", "21")["music_gain"], 1.)

    def test_invalid_lead_or_punctuation(self):
        s = next(entries())
        for change in (dict(hook="Otra frase distinta."), dict(series="archive"), dict(hook="")):
            with self.assertRaises(ValueError):
                scene_first.split({**s, **change})
        for change in (dict(caption=s["caption"] + " #UmbralTerror"),
                       dict(narration="Una frase. otra frase.")):
            with self.assertRaises(ValueError):
                caption_copy.validate_copy({**s, **change})

    def test_real_audio_join_and_storyboard_without_inference(self):
        s = dict(next(entries()), episode_number=77)
        original = copy.deepcopy(s)
        calls = []
        def synthesize(text, dest, split, **kw):
            calls.append(text)
            chunks = split(text)
            step = 1.6 if text == s["narration"][len(s["hook"])+1:] else 1.0
            length = round(step * len(chunks)) + 1
            samples = .1 * np.sin(2 * np.pi * 180 * np.arange(length*24000) / 24000)
            sf.write(dest / "voice.wav", samples, 24000)
            return [(.42+i*step, 1.28+i*step, part) for i, part in enumerate(chunks)], length

        with tempfile.TemporaryDirectory() as tmp, patch.object(
                audio_engine, "generate_narration", synthesize), patch.object(
                audio_engine, "_preferred_voice", return_value=object()):
            cues, duration = render.generate_branded_voice(s, Path(tmp))
            marks = json.loads((Path(tmp) / "branding_timing.json").read_text())
            marks["opening_hook"] = hook_marker(s)
            self.assertEqual(calls[0] + " " + calls[2], s["narration"])
            self.assertEqual(calls[1], render.episode_intro(s))
            self.assertEqual(calls[3], render.OUTRO_PHRASE)
            self.assertLess(cues[0][0], .1)
            self.assertEqual(s, original)
            self.assertEqual(len(shot_boundaries(scene_first.split(s)[2], cues, marks)), 7)
            validate_full_story(s, s["publish_date"], marks, duration)
            for key, bad in (("text", "No corresponde."), ("speech_start", .75),
                             ("voice_end", float("nan")), ("end", 12)):
                broken = copy.deepcopy(marks)
                broken["sections"]["cold_open"][key] = bad
                with self.assertRaises(ValueError):
                    validate_full_story(s, s["publish_date"], broken, duration)
            del marks["sections"]["cold_open"]
            with self.assertRaises(ValueError):
                validate_full_story(s, s["publish_date"], marks, duration)

    def test_published_text_and_idempotency_both_slots(self):
        for slot, series in (("09", "archive"), ("21", "history")):
            row = dict(next(entries()), episode_number=8, series=series)
            day = "2026-12-20"
            heading = caption_heading(row)
            body = row["caption"]
            with patch.object(publish_daily, "SLOT", slot), patch.dict(
                    os.environ, UMBRAL_DYNAMIC_EPISODES="1"), patch.object(
                    Path, "read_text", return_value=json.dumps(row)):
                staged = heading + "\n" + body
                public = publish_daily.full_caption(staged, day)
                self.assertEqual(public, publish_daily.full_caption(staged + "\n" + caption_copy.LEGACY_TAGS, day))
                self.assertEqual(public, publish_daily.full_caption(public, day))
                self.assertTrue(public.startswith(body.splitlines()[0]))
                self.assertEqual(public.count(heading), 1)
                self.assertEqual(public.count("#UmbralTerror"), 1)
                self.assertTrue(public.endswith(publish_daily.daily_marker(day)
                                + (" · ARCHIVO 8" if slot == "09" else " · EPISODIO 8")))
                with self.assertRaises(ValueError):
                    publish_daily.full_caption(staged + "\ntexto ajeno", day)

    def test_audit_distinguishes_series_slots_and_real_duplicates(self):
        def media(id, am, archive):
            prefix, suffix = ("Archivo UMBRAL", "ARCHIVO") if archive else ("Historia", "EPISODIO")
            marker = "🩸 UMBRAL · OFICIAL · 2026-12-21" + (" · MAÑANA" if am else "")
            return dict(id=id, media_product_type="REELS",
                        caption=f"Gancho.\n\n{prefix} 8: Título\n\n{marker} · {suffix} 8")
        pair = [media("1", True, True), media("2", False, False)]
        self.assertEqual(audit(pair), [])
        self.assertEqual({e["issue"] for e in audit(pair+[media("3", False, False)])},
                         {"duplicate_daily_marker", "duplicate_episode_number"})
