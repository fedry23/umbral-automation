"""One-off premiere safeguards and actual signal test. Never contacts Instagram."""
import datetime as dt
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import soundfile as sf
import yaml

import audio_engine
import render
from scripts import premiere, publish_daily as pub
from scripts.ig_poll import attachment


class PremiereTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {"UMBRAL_PREMIERE":premiere.KEY, "UMBRAL_DYNAMIC_EPISODES":"",
                                      "UMBRAL_TEST_MODE":""})
        env.start()
        self.addCleanup(env.stop)
        slot = patch.object(pub,"SLOT","21")
        slot.start()
        self.addCleanup(slot.stop)

    def test_isolated_slot_and_retries(self):
        day=premiere.DAY
        self.assertEqual(pub.receipt_key(day),premiere.KEY)
        self.assertEqual(pub.intent_path(day),Path("docs/pending/estreno-el-saco-1.json"))
        for instant, valid in (("2026-12-20T22:59",False),("2026-12-20T23:12",True),
                               ("2026-12-21T00:02",True),("2026-12-21T05:00",False)):
            with patch.object(pub,"now_local",return_value=dt.datetime.fromisoformat(instant).replace(tzinfo=pub.TZ)):
                self.assertEqual(pub.slot_open(day,release=True),valid)
                self.assertEqual(pub.publication_date_allowed(day),valid)
                self.assertFalse(pub.slot_open("2026-12-21"))
        with patch.dict(os.environ, {"UMBRAL_PREMIERE":""}):
            self.assertEqual(pub.receipt_key(day),day)
            self.assertNotEqual(pub.daily_marker(day),premiere.MARKER)
            self.assertEqual(pub.intent_path(day), Path("docs/pending/2026-12-20.json"))

    def test_caption_and_reel_identity(self):
        story=premiere.script()
        text=pub.full_caption(story["caption"],premiere.DAY)
        self.assertIn("historias interactivas",text)
        self.assertEqual(text.count(premiere.MARKER),1)
        self.assertEqual(json.loads(attachment(story)["poll_attachment"])["option_b"],"B · Cortar el saco")
        reel=dict(media_product_type="REELS",id="1",caption=text)
        with patch.object(pub,"read_story",return_value=(story,text)),patch.object(pub,"owned_media",return_value=[
                dict(media_product_type="REELS",id="2",caption="🩸 UMBRAL · OFICIAL · 2026-12-20 · EPISODIO 66"),reel]):
            self.assertEqual(pub.already_published(premiere.DAY),reel)

    def test_replacement_is_distinct(self):
        entries=json.loads(Path("stories.json").read_text())
        self.assertFalse(any(s["title"]=="El saco de dormir" for s in entries if s.get("publish_date")=="2026-12-21"))
        self.assertEqual(sum(s.get("publish_date")=="2026-12-21" for s in entries),1)

    def test_official_account_lock_and_pinned_run(self):
        cfg=yaml.load(Path(".github/workflows/cinematic_7_publish.yml").read_text(),Loader=yaml.BaseLoader)
        self.assertEqual(cfg["concurrency"]["group"],"umbral-instagram-official")
        steps=cfg["jobs"]["estreno"]["steps"]
        self.assertEqual(sum("scripts.publish_daily publish" in s.get("run","") for s in steps),1)
        self.assertTrue(any("scripts.premiere" in s.get("run","") for s in steps))
        self.assertEqual(cfg["jobs"]["estreno"]["env"]["UMBRAL_DURABLE_GUARD"],"1")

    def test_voice_swap_with_measured_audio(self):
        def synth(text, dest, split, **kw):
            parts=split(text)
            n=(len(parts)+1)*24000
            sf.write(dest/"voice.wav",.12*np.sin(2*np.pi*240*np.arange(n)/24000),24000)
            return [(.35+i,1.21+i,c) for i,c in enumerate(parts)], n/24000
        story=premiere.script()
        with tempfile.TemporaryDirectory() as tmp, patch.object(audio_engine,"generate_narration",synth), patch.object(
                audio_engine,"_preferred_voice",return_value=object()):
            out=Path(tmp)
            render.generate_branded_voice(story,out)
            marks=json.loads((out/"branding_timing.json").read_text())["sections"]
            wave,rate=sf.read(out/"voice.wav")
            self.assertEqual({k:t["voice_role"] for k,t in marks.items()},premiere.ROLES)
            for key,section in marks.items():
                sample=wave[int(rate*(section["start"]+.1)):int(rate*(section["voice_end"]-.1))]
                hz=np.argmax(abs(np.fft.rfft(sample)))*rate/len(sample)
                self.assertAlmostEqual(hz,200 if key=="intro" else 240,delta=3)
