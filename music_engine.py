"""Original low-key UMBRAL tension bed; all tones and texture are synthesized."""
import json
import math
from pathlib import Path
import numpy as np
import soundfile as sf

RATE = 24000
PROFILE = "umbral-dread-v1"


def _room_noise(rng, n, width):
    raw = rng.standard_normal(n + width)
    integral = np.cumsum(np.r_[0.0, raw])
    return (integral[width:width + n] - integral[:n]) / width


def speech_gain(n, cues):
    """Lower the bed before speech arrives and let it rise slowly in the gaps."""
    gain = np.ones(n, dtype=np.float64)
    attack, release = round(.18 * RATE), round(.42 * RATE)
    for start, end, _ in cues:
        a, b = max(0, round(start * RATE)), min(n, round(end * RATE))
        if a >= b:
            continue
        left, right = max(0, a-attack), min(n, b+release)
        gain[a:b] = np.minimum(gain[a:b], .48)
        lead = np.arange(left,a)
        tail = np.arange(b,right)
        gain[lead] = np.minimum(gain[lead], .48 + .52 * np.sin(.5*np.pi*(a-lead)/attack)**2)
        gain[tail] = np.minimum(gain[tail], .48 + .52 * np.sin(.5*np.pi*(tail-b)/release)**2)
    return gain


def generate_ambient_score(duration, cues, out, seed=7300, *, interactive=False):
    """Detuned drones and sparse metallic swells; no samples or jump scares."""
    if not math.isfinite(duration) or duration <= 0 or round(duration * RATE) < 2:
        raise ValueError('La música necesita una duración positiva')
    n = round(duration * RATE)
    t = np.arange(n, dtype=np.float64) / RATE
    rng = np.random.default_rng(seed)
    progress = t / duration
    breath = .52 + .46 * np.sin(2*np.pi*t/15.0 - 0.9)**2
    phase = 2*np.pi*51.5*t + .34*np.sin(2*np.pi*.11*t)
    score = breath * (.36*np.sin(phase) + .21*np.sin(2*np.pi*52.7*t)
                    + .18*np.sin(2*phase) + .09*np.sin(3*phase+.3))
    # A quiet, unresolved interval with harmonics audible on small speakers.
    dissonance = .35 + .65*np.sin(2*np.pi*t/18 - 0.35)**2
    score += dissonance * (.20*np.sin(2*np.pi*109.3*t) + .15*np.sin(2*np.pi*116.1*t)
                          + .11*np.sin(2*np.pi*162.9*t+.33*np.sin(.81*t)))
    coarse = _room_noise(rng,n,93)
    fine = _room_noise(rng,n,18)
    score += (.31*coarse+.11*fine) * (.2+.8*np.sin(2*np.pi*t/11.2)**4)

    # Reversed bow-like swells rather than a repeating tune, with soft edges.
    for when in np.arange(1.7, duration-.6, 6.7):
        a,b = int(when*RATE), min(n,int((when+2.6)*RATE))
        tau=np.arange(b-a)/RATE
        env=np.sin(np.pi*tau/2.6).clip(0,1)**4
        f=float(rng.choice([176.0,196.0,220.0,233.0]))
        warp=2*np.pi*(f*tau-7*tau*tau)
        score[a:b] += env*(.20*np.sin(warp)+.09*np.sin(1.49*warp)+.12*fine[a:b])

    arc = np.interp(progress, [0,.16,.50,.77,.94,1], [.54,.75,.68,1.0,1.1,.58])
    fade_in = np.minimum(1.0,t/min(1.2,.23*duration))
    fade_out = np.minimum(1.0,np.maximum(0,duration-t)/min(1.55,.25*duration))
    fade_out[-1] = 0
    score *= arc * fade_in * fade_out
    rms = float(np.sqrt(np.mean(score**2)))
    if rms < 1e-7:
        raise RuntimeError('La pista musical está en silencio')
    score *= 10**(-29.5/20) / rms
    score *= speech_gain(n,cues)
    peak = float(np.max(abs(score)))
    if peak > .20:
        score *= .20 / peak

    folder=Path(out)
    dest = folder / 'music.wav'
    profile = PROFILE
    if interactive:
        # Keep the original dark score, soften it and cap it against the
        # actual voice WAV rather than normalizing the final mix upward.
        voice, sample_rate = sf.read(folder / 'voice.wav', always_2d=True)
        if sample_rate != RATE or abs(len(voice)-n) > .3*RATE or not np.isfinite(voice).all():
            raise ValueError("No se puede medir la voz para la mezcla interactiva")
        gain = speech_gain(n, cues)
        # Add an unresolved midrange chord that small speakers can reproduce.
        # Let the viewer hear it at the start; fade away instead of jumping.
        mid = (.61*np.sin(2*np.pi*196*t + .16*np.sin(2*np.pi*.17*t))
               + .35*np.sin(2*np.pi*207.65*t + .45)
               + .20*np.sin(2*np.pi*293.66*t + .8)
               + .10*np.sin(2*np.pi*392*t))
        pulse = .68 + .32*np.sin(2*np.pi*t/5.6)**2
        fade = np.minimum(1, t/.13) * np.minimum(1, np.maximum(0,duration-t)/.62)
        score += .052 * mid * pulse * fade * gain
        score[-1] = 0
        speaking = gain <= .48001
        limit = min(len(voice), n)
        voice_active = voice[:limit][speaking[:limit]]
        bed_active = score[:limit][speaking[:limit]]
        if not len(voice_active):
            raise ValueError("Faltan marcas de voz para la mezcla interactiva")
        voice_rms = float(np.sqrt(np.mean(voice_active**2)))
        bed_rms = float(np.sqrt(np.mean(bed_active**2)))
        if min(voice_rms, bed_rms) < 1e-7:
            raise ValueError("Locución o ambiente sin señal medible")
        score *= min(2.2, voice_rms * 10**(-13.5/20) / bed_rms)
        peak = float(np.max(np.abs(score)))
        if peak > .20:
            score *= .20 / peak
        profile = "umbral-interactive-dread-v2"
    sf.write(dest, score.astype(np.float32), RATE)
    (folder/'music_profile.json').write_text(json.dumps({
        "score": profile, "ducking": True, "samples": n,
        "rms_dbfs": round(20*math.log10(max(1e-9,float(np.sqrt(np.mean(score**2))))),2)
    }),encoding="utf-8")
    return dest
