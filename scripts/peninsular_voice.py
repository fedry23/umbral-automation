"""Optional local Spanish (Spain) narration for UMBRAL, with a pinned model."""
import hashlib
import json
import os
from pathlib import Path

REPO = "rhasspy/piper-voices"
REV = "375a0fe641dea077c2a47b4e9a056d6da521eed3"
SUBDIR = "es/es_ES/davefx/medium"
MODEL = "es_ES-davefx-medium.onnx"
FILES = {
    MODEL: "6658b03b1a6c316ee4c265a9896abc1393353c2d9e1bca7d66c2c442e222a917",
    MODEL + ".json": "0e0dda87c732f6f38771ff274a6380d9252f327dca77aa2963d5fbdf9ec54842",
}
PROFILE = "piper-es-ES-davefx"


class VoiceUnavailable(RuntimeError):
    """The complete narration must be retried on the established voice."""


def model_paths(*, fetch=False):
    override = os.getenv("UMBRAL_PIPER_DIR")
    if override:
        paths = [Path(override) / x for x in FILES]
    else:
        from huggingface_hub import hf_hub_download
        paths = [Path(hf_hub_download(REPO, filename, subfolder=SUBDIR, revision=REV,
                                     local_files_only=not fetch, etag_timeout=10))
                 for filename in FILES]
    for path, digest in zip(paths, FILES.values()):
        with path.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != digest:
                raise VoiceUnavailable("Voice model digest mismatch")
    return paths


def init_voice():
    import onnxruntime as ort
    from piper import PiperVoice
    from piper.config import PiperConfig
    model, config = model_paths()
    options = ort.SessionOptions()
    options.intra_op_num_threads = min(3, os.cpu_count() or 1)
    options.inter_op_num_threads = 1
    engine = PiperVoice(
        session=ort.InferenceSession(str(model), sess_options=options,
                                     providers=["CPUExecutionProvider"]),
        config=PiperConfig.from_dict(json.loads(config.read_text(encoding="utf-8"))),
    )
    return LocalVoice(engine)


class LocalVoice:
    def __init__(self, engine):
        self.engine = engine

    def sentence(self, text, speed, rate):
        import numpy as np
        from piper.config import SynthesisConfig
        try:
            options = SynthesisConfig(length_scale=1.09 / speed, noise_scale=.54, noise_w_scale=.65)
            chunks = list(self.engine.synthesize(text, syn_config=options))
            if not chunks or any(c.sample_rate != 22050 or c.sample_channels != 1 for c in chunks):
                raise ValueError("Invalid voice chunks")
            audio = np.concatenate([c.audio_float_array for c in chunks]).astype(np.float32)
            if not len(audio) or not np.isfinite(audio).all():
                raise ValueError("Invalid voice waveform")
            active = np.flatnonzero(abs(audio) > .009)
            if not len(active):
                raise ValueError("Silent voice waveform")
            audio = audio[max(0, active[0]-400):min(len(audio), active[-1]+1200)]
            xp = np.arange(round(len(audio) * rate / 22050)) * (22050 / rate)
            audio = np.interp(xp, np.arange(len(audio)), audio).astype(np.float32)
            return audio * min(1.0, .74 / max(.001, float(np.max(np.abs(audio)))))
        except Exception as exc:
            raise VoiceUnavailable("Peninsular synthesis failed") from exc


if __name__ == "__main__":
    model_paths(fetch=True)
    print(f"UMBRAL: voz local {PROFILE} verificada")
