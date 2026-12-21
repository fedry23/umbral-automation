"""Both invocation styles, without accessing an Actions account or Meta."""
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from scripts import stage_morning_reel, stage_daily_reel

ROOT = Path(__file__).resolve().parents[1]
STAGES = (stage_morning_reel, stage_daily_reel)


class StageMotionTests(unittest.TestCase):
    def test_isolated_scripts_directory(self):
        # The workflows invoke the file directly. Running from the repository
        # root as a package concealed a missing import in the first version.
        for stage in STAGES:
            code = ("import sys; sys.path.insert(0,sys.argv[1]); "
                    f"import {Path(stage.__file__).stem} as stage; "
                    "assert callable(stage.story_motion.verify)")
            with self.subTest(stage=stage.WORKFLOW):
                subprocess.run([sys.executable, "-I", "-c", code, str(ROOT/"scripts")],
                               check=True, cwd=ROOT)

    def test_local_recovery_only_packs_the_expected_motion_files(self):
        for stage in STAGES:
            with self.subTest(stage=stage.WORKFLOW), tempfile.TemporaryDirectory() as d:
                folder = Path(d)/"output"
                folder.mkdir()
                (folder/"story_used.json").write_text(json.dumps({"title":"test"}))
                for name in ("story_motion.json", "story-motion-02.gif",
                             "story-motion-03.gif", "story-motion-06.gif", "other.gif"):
                    (folder/name).write_bytes(b"fixture")
                expected = [{"gif":f"story-motion-{i:02}.gif"} for i in [2,3]]
                with (patch.dict(os.environ, {}, clear=True),
                      patch.object(stage, "local_day", return_value="2099-01-01"),
                      patch.object(stage.story_motion, "identities", return_value=expected),
                      patch.object(sys, "argv", [stage.__file__, "--local-render"]),
                      patch.object(stage.subprocess, "run"),
                      patch.object(stage, "extract_run_zip", return_value={}) as extract,
                      patch.object(stage, "Path", side_effect=lambda n: Path(d)/n)):
                    stage.main()
                with zipfile.ZipFile(io.BytesIO(extract.call_args.args[0])) as archive:
                    self.assertEqual(set(archive.namelist()), {
                        "story_used.json", "story_motion.json", "story-motion-02.gif",
                        "story-motion-03.gif"})
