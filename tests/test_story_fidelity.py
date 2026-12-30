"""Offline regression checks for the two cuts, the narrated reveal and ranking."""
import copy
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch, MagicMock

from PIL import Image

import render
from scripts import archive_art, editorial_fidelity as direction, scene_first, story_motion
from scripts.editorial_engine import compile_draft
from scripts.finished_reserve import visual_gate
from scripts.storyboard import image_boundaries, shot_boundaries, validate_storyboard
from scripts.umbral3_semantic import choose_candidate, separate_scores

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def scheduled_pairs():
    cuts = read("cinematic5/scheduled.json")
    for slot, path in (("09", "stories_morning.json"), ("21", "stories.json")):
        for story in read(path):
            if "2026-12-31" <= story.get("publish_date", "") <= "2027-01-04":
                yield story, cuts[story["publish_date"] + "_" + slot]


class SequenceTests(unittest.TestCase):
    def test_exact_images_for_full_and_abbreviated_shots(self):
        images, clips = set(), set()
        for story, cut in scheduled_pairs():
            with self.subTest(story=story["title"]):
                clip, = story_motion.identities(story)
                clips.add(clip["clip_sha256"])
                expected = {}
                self.assertEqual(story["visual_pack"], cut["visual_pack"])
                for version in (story, cut):
                    with tempfile.TemporaryDirectory() as tmp:
                        paths = render.generate_images(version, Path(tmp))
                        report = read(Path(tmp) / "image_quality_report.json")
                        visual_gate(report, len(version["scenes"]))
                        self.assertEqual(len(paths), len(report))
                        for shot, row in zip(version["storyboard"]["shots"], report):
                            if version is story:
                                expected[shot["action"]] = row["source_sha256"]
                                images.add(row["source_sha256"])
                            else:
                                self.assertEqual(expected[shot["action"]], row["source_sha256"])
        self.assertEqual((len(images), len(clips)), (60, 10))

    def test_wrong_text_order_or_image_rejected_before_render(self):
        original, _ = next(scheduled_pairs())
        story = copy.deepcopy(original)
        shots = story["storyboard"]["shots"]
        shots[-1]["narration"] += " Me desperté."
        story["narration"] += " Me desperté."
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            with self.assertRaisesRegex(ValueError, "another script"):
                render.generate_images(story, out)
            pack = Path("cinematic5/assets") / original["visual_pack"]
            shutil.copytree(ROOT / pack, out / pack)
            shutil.copyfile(out / pack / "02.jpg", out / pack / "01.jpg")
            with patch.object(archive_art, "ROOT", out), self.assertRaisesRegex(ValueError, "digest"):
                render.generate_images(original, out)
            self.assertFalse(list(out.glob("scene*.png")))

    def test_reveals_follow_real_subtitle_split_without_retiming_speech(self):
        delayed = 0
        for story, _ in scheduled_pairs():
            _, body, shots = scene_first.split(story)
            cues = [(i + 2, i + 2.8, part) for i, part in enumerate(render.phrases(body))]
            bounds = shot_boundaries(shots, cues, {"intro_end": 2, "outro_start": len(cues)+2})
            original = list(bounds)
            visual = image_boundaries(shots, cues, bounds)
            self.assertEqual(bounds, original)
            self.assertEqual(visual[-1], bounds[-1])
            for i, shot in enumerate(shots):
                self.assertLessEqual(bounds[i], visual[i])
                self.assertLess(visual[i], bounds[i+1])
                if "reveal_cue" in shot:
                    delayed += visual[i] > bounds[i]
                    self.assertEqual(visual[i], story_motion.cue_start(
                        shot["reveal_cue"], cues, bounds[i], bounds[i+1]))
                else:
                    self.assertEqual(visual[i], bounds[i])
        self.assertGreater(delayed, 10)

    def test_cross_shot_or_ambiguous_marker_rejected(self):
        story, _ = next(scheduled_pairs())
        for cue in ("palabras de otro guion", "una", "."):
            story["storyboard"]["shots"][1]["reveal_cue"] = cue
            with self.assertRaisesRegex(ValueError, "Reveal cue"):
                validate_storyboard(story)

    def test_draft_can_leave_prop_behind(self):
        key = "2027-01-02_09"
        draft = read("editorial/drafts/" + key + ".json")
        draft["beats"][-1]["show_object"] = False
        full, cut = compile_draft(draft, key, set())
        for version in (full, cut):
            shot = version["storyboard"]["shots"][-1]
            self.assertNotIn("object", shot["references"])
            self.assertIsNone(direction.appearance_key(version, shot))
            self.assertEqual("reveal_cue" in shot, version is full)


class FidelityTests(unittest.TestCase):
    def test_hourglass_does_not_refill_when_photograph_changes(self):
        story = next(s for s in read("stories.json") if s["title"] == "El reloj de arena vacío")
        board = story["storyboard"]
        shots, canon = board["shots"], board["continuity"]
        self.assertTrue(direction.enabled(story))
        targets = direction.target_prompts(shots, canon)
        self.assertIn("sand", targets[0])
        self.assertIn("empty hourglass", targets[-1])
        self.assertNotIn("sand", targets[-1])
        variants = direction.shot_prompts(shots[-1], canon, 5, {}, lambda _: True)
        self.assertGreaterEqual(len(variants), 3)
        for text in variants:
            self.assertIn(shots[-1]["action"], text)
            self.assertIn(canon["place"], text)
            self.assertIn("horror film", text)
            self.assertNotIn("sand", text)
        self.assertIn("sand", canon["object"])

    def test_action_and_style_are_independent(self):
        self.assertEqual(separate_scores([23, 26, 40, 4, 10], 2, 0), (23, -3, 30))
        with self.assertRaises(ValueError):
            separate_scores([3, 2, 1, 0, float("nan")], 2, 0)

        def item(margin, look):
            return dict(reasons=[], score=70, semantic_score=25,
                        semantic_margin=margin, horror_margin=look)

        with self.assertRaises(RuntimeError):
            choose_candidate([item(-2, 40), item(0, 100)])
        self.assertEqual(choose_candidate([item(-1, 70), item(3, -1), item(2.8, 1)]), 2)
        self.assertEqual(choose_candidate([item(5, -1), item(1, 10)]), 0)

    def test_private_generator_also_rejects_a_single_wrong_shot(self):
        from scripts.umbral3_machine_qa import assess_logits, _prompts
        story, _ = next(scheduled_pairs())
        prompts = _prompts(story)
        self.assertEqual(prompts[-3:], list(direction.LOOK))
        self.assertIn(story["storyboard"]["shots"][-1]["action"], prompts[5])
        rows = [[float(i == j) for j in range(6)] + [10., 2., 3.] for i in range(6)]
        self.assertTrue(assess_logits(rows, exact_shots=True)["passed"])
        rows[5][4] = 1.
        self.assertFalse(assess_logits(rows, exact_shots=True)["passed"])
        rows[5][4] = 2.
        self.assertFalse(assess_logits(rows, exact_shots=True)["passed"])

    def test_retries_keep_reviewed_detail_within_token_budget(self):
        story, _ = next(scheduled_pairs())
        board = story["storyboard"]
        shot = board["shots"][1]
        with patch("scripts.visual_feedback.focus_cues", return_value=["thin fissure", "cracked glaze"]):
            prompts = direction.shot_prompts(shot, board["continuity"], 1, {}, lambda p: len(p) <= 300)
        self.assertIn("thin fissure", prompts[0])
        self.assertIn("cracked glaze", prompts[1])
        self.assertTrue(all(shot["action"] in p and "horror" in p and len(p) <= 300 for p in prompts))
        with self.assertRaisesRegex(ValueError, "tokenizer"):
            direction.shot_prompts(shot, board["continuity"], 1, {}, lambda p: False)

    def test_regular_generation_does_not_admit_best_of_three_wrong_images(self):
        story = next(s for s in read("stories.json") if s["title"] == "El reloj de arena vacío")
        pipe = MagicMock()
        pipe.tokenizer.return_value = SimpleNamespace(input_ids=[0, 1])
        pipe.tokenizer.model_max_length = 77
        pipe.return_value = SimpleNamespace(images=[Image.new("RGB", (16, 16))])
        diffusers = MagicMock()
        diffusers.AutoPipelineForText2Image.from_pretrained.return_value = pipe
        fake = dict(torch=MagicMock(), diffusers=diffusers, huggingface_hub=MagicMock())
        env = dict(UMBRAL_SEMANTIC_RANKING="0", UMBRAL_IMAGE_ATTEMPTS="3",
                   UMBRAL_FINISHED_RESERVE_QA="0", UMBRAL_CLIP_REVISION="e"*40)
        with tempfile.TemporaryDirectory() as tmp, patch.dict(sys.modules, fake), patch.dict(
                os.environ, env), patch("image_quality.assess_image", return_value=(55, [])), patch(
                "scripts.umbral3_semantic.SceneRanker") as ranker:
            ranker.return_value.measure_scene.return_value = (24, -1, 50, [1, 0])
            with self.assertRaisesRegex(RuntimeError, "positive"):
                render.generate_images(story, Path(tmp))
            row, = read(Path(tmp) / "image_quality_report.json")
            self.assertIsNone(row["selected_candidate"])
            self.assertEqual(len(row["attempts"]), 3)
            self.assertFalse(list(Path(tmp).glob("scene*.png")))
            self.assertTrue(all("horror" in call.kwargs["prompt"] for call in pipe.call_args_list))
