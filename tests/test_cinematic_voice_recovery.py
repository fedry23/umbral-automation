"""Protect short Archives without altering the voice of official Historias."""
import os
import unittest
from unittest.mock import patch

from audio_engine import generate_cinematic_narration


class CinematicVoiceRecoveryTests(unittest.TestCase):
    def test_short_cut_retries_once_natively_with_same_pipeline(self):
        words = "Oí un ruido en el pasillo. El reloj dejó de sonar."
        voice = object()
        for duration,expected_speed,result in ((19.1, "slower", 24.9), (43, "faster", 35.2),
                                              (25.5, None, 25.5)):
            with self.subTest(duration=duration), patch.dict(os.environ, {"UMBRAL_SPEED":"1.08"}), \
                 patch("audio_engine._preferred_voice",return_value=voice), \
                 patch("audio_engine._is_peninsular",return_value=False), \
                 patch("audio_engine._generate_narration",side_effect=[([],duration), ([],result)]) as synth:
                self.assertEqual(generate_cinematic_narration(words, "tmp", max)[1], result)
                self.assertEqual(synth.call_count, 2 if expected_speed else 1)
                if expected_speed:
                    args = synth.call_args.args
                    self.assertEqual(args[:4], (words,"tmp",max,voice))
                    speed = args[4]
                    self.assertTrue(.80 <= speed <= 1.20)
                    self.assertEqual(speed < 1.08, expected_speed=="slower")
