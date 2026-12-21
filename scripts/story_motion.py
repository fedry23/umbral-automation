"""Install reviewed, story-specific 3D inserts into an existing Reel timeline.

The scene sources are authored and rendered separately; no Blender, network,
Meta credentials or extra scheduler are needed on publishing runners.
"""
import hashlib
import json
from pathlib import Path
import math
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
ASSET_DIR = "story_motion"
MAX_BYTES = 5 * 1024 * 1024
CONTINUOUS_SET = frozenset({"baldosa-vestibulo.mp4", "pared-vestibulo.mp4"})
# These compositions use the lower third for the action or its final resting
# position. Move entire body shots, never individual subtitle fragments.
UPPER_CAPTIONS = frozenset({"boton-nacar.mp4", "goma-roja.mp4", "cortina-fotomaton.mp4",
                            "hilo-costura.mp4", "telefono-curva.mp4"})


def normalize(text):
    return " ".join(re.findall(r"[^\W_]+", text.casefold(), flags=re.UNICODE))


def find_plan(story, shots, root=ROOT):
    return tuple((i, phrase, path) for i, phrase, path, _ in _plan(story, shots, root))


def _plan(story, shots, root):
    if story.get("series") == "archive":
        return ()
    base = root / ASSET_DIR
    manifest = base / "index.json"
    if not manifest.exists():
        return ()
    entries = json.loads(manifest.read_text(encoding="utf-8"))
    row = entries.get(story.get("title"))
    if row is None:
        return ()
    if (row.get("version") != 1 or len(shots or ()) != 6
            or not 1 <= len(row["clips"]) <= 3):
        raise ValueError("Plan 3D incompleto")
    verified = []
    used = set()
    for entry in row["clips"]:
        i = entry["shot"] - 1
        if not 0 <= i < len(shots) or i in used or shots[i]["action"] != entry["action"]:
            raise ValueError("El plano 3D no corresponde al storyboard")
        needle = normalize(entry["cue"])
        if not needle or (" " + needle + " ") not in " " + normalize(shots[i]["narration"]) + " ":
            raise ValueError("La animación 3D no coincide con lo narrado")
        name, digest = entry["asset"], entry["sha256"]
        if not re.fullmatch(r"[a-z0-9-]+\.mp4", name) or not re.fullmatch(r"[a-f0-9]{64}", digest):
            raise ValueError("Identidad del clip 3D inválida")
        path = base / "assets" / name
        if not path.is_file() or path.is_symlink() or not 0 < path.stat().st_size <= MAX_BYTES:
            raise ValueError("Falta el clip 3D verificado")
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("El clip 3D cambió tras la revisión")
        used.add(i)
        anchor = entry.get("anchor", .22)
        if type(anchor) not in (int, float) or not 0 <= anchor <= .8:
            raise ValueError("Marca de acción inválida")
        verified.append((i, entry["cue"], path, anchor))
    return tuple(verified)


def _duration(path):
    probe = json.loads(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)]))
    streams = probe.get("streams", [])
    if len(streams) != 1:
        raise ValueError("Inserto 3D debe ser un clip silencioso de vídeo")
    v = streams[0]
    duration = float(v.get("duration", 0))
    if (v.get("codec_name") != "h264" or v.get("pix_fmt") != "yuv420p"
            or (v.get("width"), v.get("height")) != (720, 1280)
            or not math.isfinite(duration) or not 1.5 <= duration <= 4.0):
        raise ValueError("Formato del inserto 3D inválido")
    return duration


def cue_start(cue, cues, lo, hi):
    """Estimate the word onset inside an actual subtitle, not its first word.

    Use the same length weighting as audio_engine.text_cues. Re-anchor at
    every subtitle, preserving real pauses, including phrases split in two.
    """
    words, times = [], []
    for a, b, text in cues:
        if a < lo-.02 or b > hi+.02:
            continue
        chunk = normalize(text).split()
        if not chunk:
            continue
        if not (math.isfinite(a) and math.isfinite(b) and a < b):
            raise ValueError("Tiempo de voz inválido")
        total = sum(len(word)+1 for word in chunk)
        offset = 0
        for word in chunk:
            words.append(word)
            times.append(a + (b-a)*offset/total)
            offset += len(word)+1
    phrase = normalize(cue).split()
    matches = [i for i in range(len(words)) if words[i:i+len(phrase)] == phrase]
    if not phrase or len(matches) != 1:
        raise ValueError("La acción 3D necesita una única frase en los subtítulos del plano")
    return times[matches[0]]


def window(first, last, voice, duration, anchor):
    """Quantise on the Reel clock. Never let a movement run into a title card."""
    lo, hi = math.ceil(first*24-1e-6), math.floor(last*24+1e-6)
    if not lo < hi or not first-.02 <= voice <= last+.02:
        raise ValueError("Tiempo 3D fuera del plano")
    # At the end of a shot, shorten the whole clip proportionately. Merely
    # pushing the start backwards makes e.g. the knife cut before the verb.
    frames = round(duration*24)
    available = round((hi-voice*24) / (1-anchor))
    count = min(frames, hi-lo, max(math.ceil(frames*.6), available))
    if count < 17:
        raise ValueError("El plano narrado es demasiado corto para la animación 3D")
    start = min(hi-count, max(lo, round(voice*24-anchor*count)))
    return start/24, (start+count)/24, count


def _loop(source, gif):
    # Use the *conformed* shot. The contact frames and playback speed must
    # match the Reel even for a short opening before the title.
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-threads", "1",
                    "-filter_threads", "2", "-i", str(source),
                    "-vf", "fps=12,scale=288:512:flags=lanczos,split[a][b];"
                    "[a]palettegen=max_colors=160[p];[b][p]paletteuse=dither=bayer:bayer_scale=3",
                    "-loop", "0", str(gif)], check=True)
    if not gif.is_file() or not 0 < gif.stat().st_size <= 2_500_000:
        raise RuntimeError("GIF de la acción 3D ausente o demasiado grande")


def prepare(story, shots, cues, bounds, out, *, lead=0, root=ROOT):
    result, report = [], []
    original = story.get("storyboard", {}).get("shots", shots)
    for i, phrase, source, anchor in _plan(story, original, root):
        duration = _duration(source)
        first, last = bounds[i:i+2]
        hook = " " + normalize(story.get("hook", "")) + " "
        if i == 0 and lead and (" " + normalize(phrase) + " ") in hook:
            first, last = 0., float(lead)
        voice = cue_start(phrase, cues, first, last)
        start, end, count = window(first, last, voice, duration, anchor)
        clip = source
        if count != round(24*duration):
            clip = out / "branding" / f"retimed-3d-{i+1:02}.mp4"
            clip.parent.mkdir(exist_ok=True)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-threads", "1", "-i", str(source),
                            "-an", "-vf", f"settb=AVTB,setpts=(PTS-STARTPTS)*{count/(24*duration):.9f},"
                            "fps=24,tpad=stop_mode=clone:stop=1", "-frames:v", str(count),
                            "-threads", "2", "-c:v", "libx264", "-crf", "16",
                            "-pix_fmt", "yuv420p", str(clip)], check=True)
        gif = out / f"story-motion-{i+1:02}.gif"
        _loop(clip, gif)
        result.append((i, clip, start, end, gif))
        report.append({"shot":i+1, "clip":source.name, "start":start, "end":end,
                       "gif":gif.name, "cue":phrase, "cue_estimate":voice,
                       "animation_anchor":start+anchor*(end-start)})
    if result:
        (out/"story_motion.json").write_text(json.dumps({
            "version":"in-frame-3d-v1", "title":story["title"], "clips":report
        }, ensure_ascii=False), encoding="utf-8")
    return result


def identities(story, root=ROOT):
    shots = story.get("storyboard", {}).get("shots")
    # prepare uses the post-cold-open shots; identity checks are also safe on the
    # original full narration, which contains that same selected cue.
    return [{"shot":i+1, "clip":path.name, "cue":cue, "anchor":anchor,
             "clip_sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
             "gif":f"story-motion-{i+1:02}.gif"}
            for i,cue,path,anchor in _plan(story, shots, root)]


def seal(story, out, video):
    wanted = identities(story)
    if not wanted:
        return
    report_path = out/"story_motion.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    report["identity"] = wanted
    report["video_sha256"] = hashlib.sha256(video.read_bytes()).hexdigest()
    report["gifs"] = {x["gif"]:hashlib.sha256((out/x["gif"]).read_bytes()).hexdigest() for x in wanted}
    report_path.write_text(json.dumps(report,ensure_ascii=False),encoding="utf-8")


def extra_names(wanted):
    return ("story_motion.json", *(x["gif"] for x in wanted)) if wanted else ()


def verify(story, movie, read, root=ROOT):
    wanted = identities(story,root)
    if not wanted:
        return ()
    try:
        meta = json.loads(read("story_motion.json"))
        if (meta["version"] != "in-frame-3d-v1" or meta["title"] != story["title"]
                or meta["identity"] != wanted or meta["video_sha256"] != hashlib.sha256(read(movie)).hexdigest()
                or len(meta["clips"]) != len(wanted)):
            raise ValueError("El MP4 no corresponde al montaje 3D vigente")
        last = 0.
        for spec, event in zip(wanted, meta["clips"]):
            if (any(event[key] != spec[key] for key in ("shot", "clip", "gif", "cue"))
                    or not last <= event["start"] <= event["animation_anchor"] < event["end"]
                    or not .69 <= event["end"] - event["start"] <= 4.01
                    or not math.isfinite(event["cue_estimate"])):
                raise ValueError("Registro de animación incompatible con el guion")
            last = event["end"]
            raw = read(spec["gif"])
            if (not raw.startswith(b"GIF89a") or not raw.endswith(b";")
                    or b"NETSCAPE2.0\x03\x01\0\0\0" not in raw[:1024]
                    or len(raw) > 2_500_000):
                raise ValueError("GIF de animación vacío o inválido")
            if hashlib.sha256(raw).hexdigest() != meta["gifs"][spec["gif"]]:
                raise ValueError("GIF incompatible con el montaje 3D")
    except (OSError, KeyError, TypeError) as error:
        raise ValueError("Falta la evidencia del montaje o del GIF 3D") from error
    return extra_names(wanted)


def audit(start, end, root=ROOT):
    from scripts.series_identity import CATALOGS
    result = []
    for slot, path in CATALOGS.items():
        stories = json.loads((root/path).read_text(encoding="utf-8"))
        for story in stories:
            day = story.get("publish_date", "")
            if start <= day <= end and story.get("series") != "archive":
                ready = bool(identities(story, root))
                result.append((day,slot,story["title"],ready))
    return sorted(result)


if __name__ == "__main__":
    import argparse
    import datetime as dt
    p = argparse.ArgumentParser(description="Review 3D coverage without generating or publishing.")
    p.add_argument("--from", dest="start", required=True, type=dt.date.fromisoformat)
    p.add_argument("--to", dest="end", required=True, type=dt.date.fromisoformat)
    args = p.parse_args()
    if args.end < args.start:
        p.error("Intervalo invertido")
    rows = audit(str(args.start), str(args.end))
    for day, slot, title, ready in rows:
        print(day, slot, "3D" if ready else "FALTA 3D", title)
    print(f"UMBRAL_3D={sum(ok for *_,ok in rows)}/{len(rows)}")
    raise SystemExit(0 if rows and all(ok for *_,ok in rows) else 1)
