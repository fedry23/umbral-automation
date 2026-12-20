"""A long AAC stream used to conceal a truncated picture track."""
from pathlib import Path
import tempfile
import subprocess
import unittest

from scripts import ensure_meta_compatible
from scripts.track_length import require_tracks


class LengthTests(unittest.TestCase):
    def test_require_both_tracks(self):
        require_tracks({"duration":74.25},{"duration":"74.252"},74.253)
        for field in ({"duration":19.75},{},{"duration":"N/A"},{"duration":"nan"},
                      {"duration":74.25, "start_time":1}):
            with self.assertRaises(ValueError):
                require_tracks(field,{"duration":74.25},74.25)
            with self.assertRaises(ValueError):
                require_tracks({"duration":74.25},field,74.25)

    def test_reject_short_picture_even_when_container_looks_right(self):
        with tempfile.TemporaryDirectory() as d:
            clip=Path(d)/"partial.mp4"
            subprocess.run(["ffmpeg","-v","error","-y","-f","lavfi","-i",
                            "color=c=black:s=720x1280:r=24:d=1","-f","lavfi","-i",
                            "sine=frequency=210:sample_rate=48000:duration=4",
                            "-c:v","libx264","-preset","ultrafast","-pix_fmt","yuv420p",
                            "-c:a","aac",str(clip)],check=True)
            with self.assertRaisesRegex(ValueError,"Pista incompleta"):
                ensure_meta_compatible.verify(clip)
