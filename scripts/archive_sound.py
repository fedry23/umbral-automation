"""Original illustrative foley for the first Archivo, not wildlife recordings."""
from pathlib import Path


def add_archive_foley(story, bounds, out):
    kinds = story.get("recreated_sounds")
    if kinds is None:
        return
    from scripts.series_identity import is_archive
    if not is_archive(story) or kinds != ["fox", "sand", "ice"] or len(bounds) != 7:
        raise ValueError("Invalid archive sound cues")
    import numpy as np
    import soundfile as sf
    path = Path(out) / "music.wav"
    score, rate = sf.read(path, dtype="float32", always_2d=True)
    for index, kind in enumerate(kinds):
        shot = 2 * index
        start = bounds[shot] + min(.18, (bounds[shot + 1] - bounds[shot]) / 4)
        seconds = min(.86, bounds[shot + 1] - start)
        if seconds < .2:
            raise ValueError("Audio cue cannot fit its own visual shot")
        a = round(start * rate)
        b = min(len(score), a + round(seconds * rate))
        t = np.arange(b-a, dtype=np.float64) / rate
        if not len(t):
            raise ValueError("Archive sound cue is outside score")
        window = np.sin(np.pi * np.arange(len(t)) / max(1, len(t)-1)) ** 2
        if kind == "fox":
            phase = 2*np.pi*(1050*t-415*t*t+60*np.sin(38*t)/38)
            cue = (np.sin(phase)+.30*np.sin(phase*1.98))*window
        elif kind == "sand":
            cue = (np.sin(2*np.pi*87*t)+.34*np.sin(2*np.pi*116*t))*window
        else:
            rng = np.random.default_rng(815)
            noise = np.convolve(rng.uniform(-1,1,len(t)),np.ones(9)/9,mode="same")
            cue = (noise*.5+np.sin(2*np.pi*(162*t-70*t*t)))*window
        # The narrating voice remains on the original separate track.
        score[a:b] = np.clip(score[a:b] + cue[:, None] * .105, -.92, .92)
    sf.write(path, score, rate)
