import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import soundfile as sf

from audio_engine import generate_narration, generate_branded_narration, PENINSULAR_FILTER, voice_filter
from music_engine import generate_ambient_score, speech_gain
from scripts.peninsular_voice import LocalVoice, PROFILE, VoiceUnavailable


class AudioV3Tests(unittest.TestCase):
    def test_scheduled_render_defaults_to_original_voice_without_preparing_piper(self):
        from audio_engine import _preferred_voice
        original = object()
        with patch.dict('os.environ', {}, clear=True), \
             patch('audio_engine._kokoro_pipeline', return_value=original) as kokoro, \
             patch('scripts.peninsular_voice.init_voice') as piper:
            self.assertIs(_preferred_voice(), original)
            kokoro.assert_called_once_with()
            piper.assert_not_called()

    def test_peninsular_voice_requires_explicit_opt_in(self):
        from audio_engine import _preferred_voice
        local = LocalVoice(object())
        with patch.dict('os.environ', {'UMBRAL_VOICE_PROFILE': 'piper'}), \
             patch('scripts.peninsular_voice.init_voice', return_value=local) as piper:
            self.assertIs(_preferred_voice(), local)
            piper.assert_called_once_with()

    def test_native_voice_preserves_original_subtitle_text_and_finite_samples(self):
        voice=LocalVoice(object())
        src='Llegué temprano. La cerradura estaba helada.'
        with tempfile.TemporaryDirectory() as d,patch.object(voice,'sentence',return_value=np.ones(24000,dtype=np.float32)*.08) as sent:
            cues,duration=generate_narration(src,Path(d),lambda t:[t],pipeline=voice)
            self.assertEqual(' '.join(t for _,_,t in cues),src)
            self.assertEqual(sent.call_count,2)
            self.assertEqual(voice_filter(d),PENINSULAR_FILTER)
            self.assertEqual(json.loads((Path(d)/'voice_profile.json').read_text())['engine'],PROFILE)
            self.assertAlmostEqual(duration,sf.info(Path(d)/'voice.wav').duration)

    def test_retries_whole_branded_story_on_one_tts_failure(self):
        local=LocalVoice(object())
        legacy=object()
        calls=[]
        def action(intro,story,outro,out,subs,pipeline,speed):
            calls.append((intro,story,outro,pipeline))
            if pipeline is local:
                raise VoiceUnavailable("failed after first segment")
            return ['legacy'],1.0
        with tempfile.TemporaryDirectory() as d,patch('audio_engine._preferred_voice',return_value=local),patch('audio_engine._kokoro_pipeline',return_value=legacy),patch('audio_engine._generate_branded_narration',side_effect=action):
            self.assertEqual(generate_branded_narration('a','b','c',d,lambda s:[s]),(['legacy'],1.0))
        self.assertEqual(calls,[('a','b','c',local),('a','b','c',legacy)])

    def test_darker_bed_is_original_deterministic_and_dips_under_voice(self):
        cues=[(2.0,5.0,'palabras')]
        with tempfile.TemporaryDirectory() as a,tempfile.TemporaryDirectory() as b:
            x,sr=sf.read(generate_ambient_score(8,cues,a,seed=8))
            y,sr2=sf.read(generate_ambient_score(8,[],b,seed=8))
            self.assertEqual(sr,sr2)
            self.assertEqual(len(x),8*sr)
            self.assertLess(float(np.max(abs(x))),.20)
            self.assertAlmostEqual(float(np.sqrt(np.mean(x[3*sr:4*sr]**2))/
                                         np.sqrt(np.mean(y[3*sr:4*sr]**2))),.48,places=2)
            self.assertEqual(x[-1],0)
            gain=speech_gain(8*sr,cues)
            self.assertAlmostEqual(gain[4*sr],.48)
            self.assertGreater(gain[int(5.2*sr)],.48)
            self.assertAlmostEqual(gain[6*sr],1.0)
            self.assertEqual(json.loads((Path(a)/'music_profile.json').read_text())['score'],'umbral-dread-v1')
