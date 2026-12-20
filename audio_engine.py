"""UMBRAL: natural narration and original, copyright-safe dark-ambient scoring."""
import os
import re
import json
from pathlib import Path

import numpy as np
import soundfile as sf

RATE = 24000
LEGACY_FILTER = "asetrate=20000,aresample=24000,atempo=1.2"
PENINSULAR_FILTER = "asetrate=22900,aresample=24000,atempo=1.048034934,highpass=f=65"


def _kokoro_pipeline():
    import torch
    torch.set_num_threads(min(4, os.cpu_count() or 1))
    from kokoro import KPipeline
    return KPipeline(lang_code='e', repo_id='hexgrad/Kokoro-82M', device='cpu')


def _preferred_voice():
    if os.getenv("UMBRAL_VOICE_PROFILE") != "piper":
        return _kokoro_pipeline()
    from scripts.peninsular_voice import init_voice
    try:
        return init_voice()
    except Exception as exc:
        print(f"Voz peninsular no disponible; respaldo Kokoro ({type(exc).__name__})", flush=True)
        return _kokoro_pipeline()


def _is_peninsular(pipeline):
    from scripts.peninsular_voice import LocalVoice
    return isinstance(pipeline, LocalVoice)


def _voice_metadata(out, pipeline):
    from scripts.peninsular_voice import PROFILE
    (Path(out) / "voice_profile.json").write_text(json.dumps({
        "engine": PROFILE if _is_peninsular(pipeline) else "kokoro-em_alex",
        "sample_rate": RATE,
    }), encoding="utf-8")


def voice_filter(out):
    """Use only a slight tonal adjustment with the native Spain voice."""
    from scripts.peninsular_voice import PROFILE
    p = Path(out) / 'voice_profile.json'
    if p.is_file() and json.loads(p.read_text(encoding="utf-8")).get("engine") == PROFILE:
        return PENINSULAR_FILTER
    return LEGACY_FILTER


def speech_units(text):
    """Narrate whole sentences to preserve prosody; split only exceptionally long ones."""
    text = re.sub(r'([.!?…][»”"]?)\s+', r'\1\n', text.strip())
    result = []
    for sentence in (s.strip() for s in text.split('\n') if s.strip()):
        if len(sentence.split()) <= 32:
            result.append(sentence)
            continue
        chunks = re.split(r'(?<=[,;:])\s+', sentence)
        current = []
        for chunk in chunks:
            if current and len(' '.join(current + [chunk]).split()) > 25:
                result.append(' '.join(current))
                current = []
            current.append(chunk)
        if current:
            result.append(' '.join(current))
    return result


def text_cues(unit, audio, start_s, split_phrases):
    """Estimate subtitle positions within a fully narrated sentence.
    
    Kokoro has no word-level forced alignment: use syllable/length estimates
    and detect voiced start/end. The audio is never split for captions.
    """
    phrases = split_phrases(unit)
    if not phrases:
        return []
    n = len(audio)
    if not n:
        raise ValueError('Audio de voz vacío')
    voiced_start, voiced_end = 0, n
    hop = 240
    count = n // hop
    if count > 8:
        rms = np.sqrt(np.mean(audio[:count * hop].reshape(count, hop).astype(np.float64) ** 2, axis=1))
        threshold = max(0.003, float(rms.max()) * 0.075)
        active = np.flatnonzero(rms >= threshold)
        if active.size > 3:
            voiced_start = max(0, int(active[0]) * hop - 240)
            voiced_end = min(n, (int(active[-1]) + 1) * hop + 240)
    weights = np.array([sum(max(2, len(w.strip('.,;:!?¿¡«»"')) + 1)
                            for w in p.split()) for p in phrases], dtype=float)
    boundaries = np.r_[0.0, np.cumsum(weights / max(weights.sum(), 1.0))]
    return [(start_s + (voiced_start + (voiced_end - voiced_start) * boundaries[i]) / RATE,
             start_s + (voiced_start + (voiced_end - voiced_start) * boundaries[i + 1]) / RATE,
             phrase) for i, phrase in enumerate(phrases)]


def generate_narration(text, out, split_phrases, pipeline=None, speed_override=None):
    """Synthesise one whole sentence per TTS request and retain short natural pauses."""
    from scripts.peninsular_voice import VoiceUnavailable
    owns_voice = pipeline is None
    if owns_voice:
        pipeline = _preferred_voice()
    try:
        return _generate_narration(text, out, split_phrases, pipeline, speed_override)
    except VoiceUnavailable:
        if not owns_voice:
            raise
        print("Voz peninsular incompleta; se repite el relato entero con Kokoro", flush=True)
        return _generate_narration(text, out, split_phrases, _kokoro_pipeline(), speed_override)


def _cinematic_kokoro(text, out, split_phrases, pipeline):
    """Retry an out-of-range short cut natively, keeping the approved voice."""
    speed = float(os.getenv("UMBRAL_SPEED", "1.08"))
    cues, duration = _generate_narration(text, out, split_phrases, pipeline, speed)
    # The following FFmpeg pass already allows a bounded correction. Do not
    # regenerate cuts that fit it; correct only foreseeable tempo rejection.
    if .85 * 25.5 <= duration <= 1.18 * 34.5:
        return cues, duration
    if not np.isfinite(duration) or duration <= 0:
        return cues, duration
    target = 25.0 if duration < .85 * 25.5 else 34.5
    pauses = .25 * max(0, len(speech_units(text)) - 1) + .35
    adjusted = max(.80, min(1.20, speed * max(.1, duration - pauses)
                            / max(.1, target - pauses)))
    if abs(adjusted - speed) < .02:
        return cues, duration
    print(f"CINEMATIC_KOKORO_NATIVE_RETRY={adjusted:.3f}", flush=True)
    return _generate_narration(text, out, split_phrases, pipeline, adjusted)


def generate_cinematic_narration(text, out, split_phrases):
    """Give the shorter edits breathing room using native, not stretched, speech."""
    from scripts.peninsular_voice import VoiceUnavailable
    pipeline = _preferred_voice()
    if not _is_peninsular(pipeline):
        return _cinematic_kokoro(text, out, split_phrases, pipeline)
    try:
        cues, duration = _generate_narration(text, out, split_phrases, pipeline, .96)
        if duration < 24.7:
            # Remove estimated silence from the ratio. Leave any final small
            # adjustment to the existing, bounded FFmpeg tempo guard.
            pauses = .25 * max(0, len(speech_units(text)) - 1) + .35
            speed = max(.78, .96 * max(.1, duration-pauses) / max(.1,24.7-pauses))
            cues, duration = _generate_narration(text, out, split_phrases, pipeline, speed)
            if duration < 22.3:
                gaps = max(1,len(speech_units(text))-1)
                pause_add = min(.40, max(0.,(22.6-duration)/gaps))
                cues, duration = _generate_narration(text, out, split_phrases, pipeline, speed, pause_add)
        if duration < 21.75 or duration > 40.2:
            raise VoiceUnavailable("Voice duration outside short-cut bounds")
        return cues, duration
    except VoiceUnavailable:
        print("Voz peninsular del corte corto no válida; se repite entera con Kokoro", flush=True)
        return _cinematic_kokoro(text, out, split_phrases, _kokoro_pipeline())


def _generate_narration(text, out, split_phrases, pipeline, speed_override, pause_add=0.0):
    speed = float(os.getenv('UMBRAL_SPEED', '1.08')) if speed_override is None else speed_override
    if not 0.75 <= speed <= 1.25:
        raise ValueError('Velocidad de voz fuera del rango permitido')
    parts, cues, cursor = [], [], 0
    units = speech_units(text)
    for i, unit in enumerate(units):
        if _is_peninsular(pipeline):
            audio = pipeline.sentence(unit, speed, RATE)
        else:
            generated = [sample.cpu().numpy() for _, _, sample in pipeline(
                unit, voice='em_alex', speed=speed) if sample is not None]
            if not generated:
                raise RuntimeError('Kokoro no ha generado audio para una frase')
            audio = np.concatenate(generated).astype(np.float32)
        cues.extend(text_cues(unit, audio, cursor / RATE, split_phrases))
        parts.append(audio)
        cursor += audio.size
        # Speech carries its own punctuation; never pause at caption boundaries.
        pause_s = 0.25 if unit.rstrip('»”"').endswith(('.', '!', '?', '…')) else 0.09
        if i == len(units) - 1:
            pause_s = 0.35
        else:
            pause_s += pause_add
        silence = np.zeros(round(RATE * pause_s), dtype=np.float32)
        parts.append(silence)
        cursor += silence.size
        print(f'Voz natural: {i + 1}/{len(units)} frases', flush=True)
    if not parts:
        raise ValueError('Texto narrado vacío')
    sf.write(Path(out) / 'voice.wav', np.concatenate(parts), RATE)
    _voice_metadata(out, pipeline)
    return cues, cursor / RATE


def generate_ambient_score(duration, cues, out, seed=7300):
    """Original evolving ominous score; automatically ducks during narration."""
    if duration <= 0:
        raise ValueError('La música necesita una duración positiva')
    n = int(round(RATE * duration))
    t = np.arange(n, dtype=np.float32) / RATE
    rng = np.random.default_rng(seed)
    slow = 0.6 + 0.4 * np.sin(2 * np.pi * t / 31.0 - 1.3) ** 2
    bass = (0.045 * np.sin(2 * np.pi * 55.0 * t + 0.23 * np.sin(2 * np.pi * 0.11 * t))
            + 0.020 * np.sin(2 * np.pi * 58.27 * t + 0.14 * np.sin(2 * np.pi * 0.065 * t)))
    harmony = np.zeros(n, dtype=np.float32)
    for i, note in enumerate([110.0, 130.81, 164.81, 146.83, 130.81, 98.0]):
        envelope = np.maximum(0, np.sin(np.pi * (t / 20.0 - i / 2.7))) ** 4
        harmony += (0.018 * envelope * np.sin(2 * np.pi * note * t + i * 1.2)).astype(np.float32)
    raw = rng.standard_normal(n).astype(np.float32)
    width = 401
    integral = np.cumsum(np.pad(raw, (width, 0)), dtype=np.float64)
    noise = ((integral[width:] - integral[:-width]) / width).astype(np.float32)
    phase = np.mod(t, 6.5)
    pulse = (0.017 * np.exp(-phase * 4.0) * np.sin(2 * np.pi * 47.0 * t)).astype(np.float32)
    music = (bass * slow + harmony + noise * 0.032 + pulse).astype(np.float32)
    gain = np.full(n, 0.62, dtype=np.float32)
    for start, end, _ in cues:
        gain[max(0, int((start - .16) * RATE)):min(n, int((end + .22) * RATE))] = 0.37
    small_gain = np.convolve(gain[::120], np.ones(19, dtype=np.float32) / 19, 'same')
    gain = np.interp(np.arange(n, dtype=np.float32),
                     np.arange(small_gain.size) * 120, small_gain).astype(np.float32)
    fade = np.minimum(1.0, t / 2.2) * np.minimum(1.0, np.maximum(0.0, duration - t) / 2.2)
    music *= gain * fade.astype(np.float32)
    dest = Path(out) / 'music.wav'
    sf.write(dest, music, RATE)
    return dest


def generate_branded_narration(intro, story, outro, out, split_phrases, pipeline=None, story_speed=None, cold_open=None, interactive=False):
    """The interactive series swaps the intro and narrator. The outro stays natural.

    A single voice pipeline is reused across all sections.
    The lead sentence and the story use the same voice filter.
    Each section keeps correctly scaled cue offsets and audio boundaries.
    """
    from scripts.peninsular_voice import VoiceUnavailable
    owns_voice = pipeline is None
    if owns_voice:
        pipeline = _preferred_voice()
    lead = {"cold_open": cold_open} if cold_open else {}
    if interactive:
        lead["interactive"] = True
    try:
        return _generate_branded_narration(intro, story, outro, out, split_phrases, pipeline, story_speed, **lead)
    except VoiceUnavailable:
        if not owns_voice:
            raise
        print("Voz peninsular incompleta; se repiten las tres secciones con Kokoro", flush=True)
        return _generate_branded_narration(intro, story, outro, out, split_phrases,
                                           _kokoro_pipeline(), story_speed, **lead)


def _generate_branded_narration(intro, story, outro, out, split_phrases, pipeline, story_speed, cold_open=None, interactive=False):
    import subprocess
    import tempfile
    deep_filter = PENINSULAR_FILTER if _is_peninsular(pipeline) else LEGACY_FILTER
    blocks, cues, cursor = [], [], 0
    timing = {}
    with tempfile.TemporaryDirectory(prefix="umbral-voice-") as tmp:
        sections = [("intro", intro), ("story", story), ("outro", outro)]
        if cold_open:
            sections.insert(0, ("cold_open", cold_open))
        for key, text in sections:
            segment_start = cursor / RATE
            segment = Path(tmp) / key
            segment.mkdir()
            options = {"pipeline": pipeline}
            if key in ("cold_open", "story") and story_speed is not None:
                options["speed_override"] = story_speed
            part_cues, original_duration = generate_narration(
                text, segment, split_phrases, **options)
            src = segment / 'voice.wav'
            final_path = src
            lower = key == "intro" if interactive else key in ("cold_open", "story")
            if lower:
                final_path = segment / 'lowered.wav'
                subprocess.run([
                    'ffmpeg', '-hide_banner', '-loglevel', 'error', '-y',
                    '-i', str(src), '-af', deep_filter,
                    '-ar', str(RATE), '-ac', '1', str(final_path)
                ], check=True)
            audio, sample_rate = sf.read(final_path, dtype='float32')
            if sample_rate != RATE or audio.ndim != 1 or audio.size == 0:
                raise ValueError('Audio de marca incompatible')
            ratio = (audio.size / RATE) / original_duration
            if key == "cold_open":
                # Keep the first consonant. Cut only measured leading/trailing silence.
                trim = max(0, int((part_cues[0][0] * ratio - .075) * RATE))
                stop = round((part_cues[-1][1] * ratio + .18) * RATE)
                audio = audio[trim:stop]
                part_cues = [(a - trim / RATE / ratio, b - trim / RATE / ratio, t)
                             for a, b, t in part_cues]
            cues.extend((cursor / RATE + a * ratio,
                         cursor / RATE + b * ratio, phrase)
                        for a, b, phrase in part_cues)
            blocks.append(audio)
            cursor += audio.size
            voice_end = cursor / RATE
            if key not in ("outro", "cold_open"):
                pause = np.zeros(round(RATE * (0.50 if key == "intro" else 0.75)),
                                 dtype=np.float32)
                blocks.append(pause)
                cursor += pause.size
            timing[key] = {'start': segment_start,
                           'voice_end': voice_end,
                           'end': cursor / RATE}
            if interactive:
                timing[key]["voice_role"] = "grave" if lower else "natural"
            if key == "cold_open":
                timing[key].update(text=text, speech_start=cues[0][0], voice_end=cues[-1][1])
    Path(out).mkdir(parents=True, exist_ok=True)
    sf.write(Path(out) / 'voice.wav', np.concatenate(blocks), RATE)
    _voice_metadata(out, pipeline)
    boundaries = {'intro_end': timing['intro']['end'],
                  'outro_start': timing['outro']['start'],
                  'duration': cursor / RATE,
                  'sections': timing}
    if not (0 < boundaries['intro_end'] < boundaries['outro_start']
            < boundaries['duration']):
        raise ValueError('Marcadores intro, relato y outro incompatibles')
    (Path(out) / 'branding_timing.json').write_text(
        json.dumps(boundaries, indent=2), encoding='utf-8')
    return cues, cursor / RATE
