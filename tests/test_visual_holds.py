"""Known-rejected bytes may never win artifact selection."""
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from scripts import finished_reserve as reserve, stage_daily_reel, stage_morning_reel
from scripts import visual_holds

DAY = "2026-11-17"
HELD = b"technically valid but visually rejected MP4"
GOOD = b"distinct technically valid replacement MP4"
SHA = hashlib.sha256(HELD).hexdigest()


class HoldsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        old = os.getcwd()
        os.chdir(tmp.name)
        self.addCleanup(os.chdir, old)
        self.ledger = Path(tmp.name) / "holds.json"
        self.addCleanup(patch.stopall)
        patch.object(visual_holds, "REGISTRY", self.ledger).start()

    def hold(self, slot):
        self.ledger.write_text(json.dumps({"version": 1, "holds": [
            {"date": DAY, "slot": slot, "sha256": SHA, "reason": "visual defect"}]}))

    def test_exact_hash_is_slot_bound_and_not_a_blanket_gate(self):
        self.hold("21")
        with self.assertRaises(visual_holds.VisualHoldError):
            visual_holds.require_bytes(DAY, "21", HELD)
        visual_holds.require_bytes(DAY, "21", GOOD)
        visual_holds.require_bytes(DAY, "09", HELD)
        visual_holds.require_bytes("2026-11-18", "21", HELD)
        Path("candidate.mp4").write_bytes(HELD)
        with self.assertRaises(visual_holds.VisualHoldError):
            visual_holds.require_file(DAY, "21", Path("candidate.mp4"))

    def test_checked_main_ledger_is_valid(self):
        ledger = Path(visual_holds.__file__).resolve().parents[1] / "ops" / "visual-holds.json"
        with patch.object(visual_holds, "REGISTRY", ledger):
            self.assertIn("91a0974abd26aa7acce09e83fe795ff987c2de38dea18664e4e0c3fff1af2c4b",
                          visual_holds.held_hashes("2026-12-26", "21"))
            self.assertEqual(visual_holds.held_hashes("2026-12-26", "09"), set())
            self.assertIn("a43a70f137cb6a3c26c63360e0326a3da98d3a8c238ab36261ef3695af405efb",
                          visual_holds.held_hashes("2026-12-27", "21"))

    def test_both_publishers_skip_held_artifact_and_select_distinct_one(self):
        for stage, slot, suffix, name, catalog in (
                (stage_daily_reel, "21", "", "umbral-reel", "stories.json"),
                (stage_morning_reel, "09", "_09", "umbral-reel-09", "stories_morning.json")):
            with self.subTest(slot=slot):
                self.hold(slot)
                video_name = "umbral_20261117" + suffix + ".mp4"
                story = {"date": DAY, "publish_date": DAY, "title": "Test",
                         "episode_number": 1, "narration": "palabra " * 150,
                         "scenes": ["scene"] * 6, "caption": "Texto"}
                Path(catalog).write_text(json.dumps([story]))
                def bundle(video):
                    files = {video_name: video, "story_used.json": json.dumps(story),
                             "caption.txt": "Texto", "music.wav": b"0" * 20001,
                             "cover.jpg": b"jpeg", "intro_card.png": b"png", "outro_card.png": b"png",
                             "branding_timing.json": json.dumps({"intro_end": 1, "outro_start": 20, "duration": 30})}
                    output = io.BytesIO()
                    with zipfile.ZipFile(output, "w") as archive:
                        for file, data in files.items():
                            archive.writestr(file, data)
                    return output.getvalue()
                rows = [dict(id=i, name=stage.WORKFLOW, event="schedule", head_branch="main",
                             status="completed", conclusion="success",
                             created_at=DAY + f"T0{i}:00:00Z") for i in [1, 2]]
                def get(path, binary=False):
                    if "/workflows/" in path:
                        return {"workflow_runs": rows}
                    if "/runs/2/" in path:
                        return {"artifacts": [{"id": 22, "name": name}]}
                    if "/runs/1/" in path:
                        return {"artifacts": [{"id": 11, "name": name}]}
                    if "/artifacts/22/" in path:
                        return bundle(HELD)
                    if "/artifacts/11/" in path:
                        return bundle(GOOD)
                    self.fail("Unexpected API call: " + path)
                target = Path("staged" + slot)
                with (patch.dict(os.environ, {"UMBRAL_DYNAMIC_EPISODES": "0", "UMBRAL_RECOVERY_DATE": ""}),
                      patch.object(stage, "OUT", target),
                      patch.object(stage, "local_day", return_value=DAY),
                      patch.object(stage, "github_get", side_effect=get),
                      patch.object(stage, "validate_cover", return_value=True),
                      patch.object(stage, "validate_mp4", return_value=30)):
                    with self.assertRaises(visual_holds.VisualHoldError):
                        stage.extract_run_zip(bundle(HELD), DAY)
                    self.assertFalse((target / video_name).exists())
                    stage.main()
                    self.assertEqual((target / video_name).read_bytes(), GOOD)

    def test_private_bundle_rejection_is_checked_without_restoring(self):
        self.hold("09")
        plan = {"version": 1, "date": DAY, "slot": "09", "number": 1,
                "story": {"title": "original"}, "profile": {}, "cut": None}
        folder = Path("media")
        folder.mkdir()
        for name in reserve.FILES:
            (folder / name).write_bytes(name.encode())
        video = folder / reserve.video_name(plan)
        with patch.object(reserve, "validate_media", return_value=66.3):
            video.write_bytes(HELD)
            raw = reserve.pack(folder, plan)
            with self.assertRaises(visual_holds.VisualHoldError):
                reserve.unpack(raw, plan)
            dest = Path("rejected")
            with self.assertRaises(visual_holds.VisualHoldError):
                reserve.unpack(raw, plan, dest)
            self.assertFalse(dest.exists())
            video.write_bytes(GOOD)
            replacement = reserve.pack(folder, plan)
            self.assertEqual(reserve.unpack(replacement, plan)["duration"], 66.3)


if __name__ == "__main__":
    unittest.main()
