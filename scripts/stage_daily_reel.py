#!/usr/bin/env python3
"""Recover and validate today's generated Reel from an authenticated GitHub Action."""
import datetime as dt
import io
import json
import os
from pathlib import Path
import subprocess
import urllib.request
import urllib.parse
import zipfile
from zoneinfo import ZoneInfo

try:
    from . import story_motion, visual_holds
    from .series_identity import caption_heading, series_of
except ImportError:
    try:
        from scripts import story_motion, visual_holds
        from scripts.series_identity import caption_heading, series_of
    except ModuleNotFoundError:
        import story_motion, visual_holds
        from series_identity import caption_heading, series_of

try:
    from .story_format import full_story_required, validate_full_story
except ImportError:
    try:
        from scripts.story_format import full_story_required, validate_full_story
    except ModuleNotFoundError:
        from story_format import full_story_required, validate_full_story

REPO = "fedry23/umbral-automation"
WORKFLOW = "UMBRAL - Generación para revisión"
OUT = Path("staged")


def local_day(now=None):
    return (now or dt.datetime.now(ZoneInfo("Europe/Madrid"))).date().isoformat()


class SafeRedirect(urllib.request.HTTPRedirectHandler):
    """Never forward our GitHub Actions token to artifact CDN redirects."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new_req = super().redirect_request(req, fp, code, msg, headers, newurl)
        if (new_req is not None
                and urllib.parse.urlsplit(req.full_url).netloc
                != urllib.parse.urlsplit(newurl).netloc):
            new_req.remove_header("Authorization")
        return new_req


def github_get(path, binary=False):
    token = os.getenv("GITHUB_TOKEN")
    if not token:
        raise RuntimeError("Falta GITHUB_TOKEN con permiso actions:read")
    req = urllib.request.Request(
        "https://api.github.com/" + path.lstrip("/"),
        headers={"Authorization": "Bearer " + token,
                 "Accept": "application/vnd.github+json",
                 "X-GitHub-Api-Version": "2022-11-28",
                 "User-Agent": "UMBRAL-daily-publisher"})
    with urllib.request.build_opener(SafeRedirect()).open(req, timeout=65) as res:
        data = res.read()
    return data if binary else json.loads(data)


def select_runs(runs, date):
    candidates = []
    for run in runs:
        if (run.get("name") == WORKFLOW
                and run.get("event") in ("schedule", "push")
                and run.get("head_branch") == "main"
                and run.get("status") == "completed"
                and run.get("conclusion") == "success"):
            started = dt.datetime.fromisoformat(run["created_at"].replace("Z", "+00:00"))
            if started.astimezone(ZoneInfo("Europe/Madrid")).date().isoformat() == date:
                candidates.append(run)
    return sorted(candidates, key=lambda r: r["created_at"], reverse=True)


def select_run(runs, date):
    candidates = select_runs(runs, date)
    return candidates[0] if candidates else None


def verify_story(story, caption, date):
    if story.get("date") != date or story.get("publish_date") != date:
        raise ValueError("El Reel generado NO pertenece al día de hoy")
    if not (140 <= len(story.get("narration", "").split()) <= 170):
        raise ValueError("Relato fuera de la longitud esperada")
    if not story.get("title") or len(story.get("scenes", [])) != 6:
        raise ValueError("Relato o escenas incompletas")
    episode = story.get("episode_number")
    if type(episode) is not int or episode < 1:
        raise ValueError("Número de episodio ausente o inválido")
    if not all(isinstance(scene, str) and scene.strip() for scene in story["scenes"]):
        raise ValueError("Hay escenas vacías o inválidas")
    if not caption.strip() or story.get("caption", "").strip() not in caption:
        raise ValueError("Descripción no coincide con el relato")
    return True


def validate_mp4(path, cinematic=False):
    info = json.loads(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format",
         "-of", "json", str(path)], text=True))
    video = next(x for x in info["streams"] if x["codec_type"] == "video")
    audio = next(x for x in info["streams"] if x["codec_type"] == "audio")
    duration = float(info["format"]["duration"])
    try:
        from .track_length import require_tracks
    except ImportError:
        try:
            from scripts.track_length import require_tracks
        except ModuleNotFoundError:
            from track_length import require_tracks
    require_tracks(video, audio, duration)
    if (video.get("codec_name") != "h264" or audio.get("codec_name") != "aac"
            or (video.get("width"), video.get("height")) != ((1080, 1920) if cinematic else (720, 1280))
            or not (24.7 <= duration <= 35.3 if cinematic else 15 <= duration <= 180)):
        raise ValueError("Formato audiovisual no válido para UMBRAL")
    if path.stat().st_size < 100000:
        raise ValueError("Vídeo sospechosamente pequeño")
    return duration


def validate_cover(path):
    if not (10_000 <= path.stat().st_size <= 8_000_000):
        raise ValueError('La portada JPEG no cumple el tamaño requerido')
    data = path.read_bytes()
    if not (data.startswith(b'\xff\xd8') and data.endswith(b'\xff\xd9')):
        raise ValueError('Portada no es un JPEG válido')
    info = json.loads(subprocess.check_output(
        ['ffprobe', '-v', 'error', '-show_streams', '-of', 'json', str(path)],
        text=True))
    pic = next((v for v in info['streams'] if v.get('codec_type') == 'video'), None)
    if pic is None or pic.get('codec_name') != 'mjpeg' or (
            pic.get('width'), pic.get('height')) != (1080, 1920):
        raise ValueError('Portada debe ser JPEG 1080x1920')
    return True


def extract_run_zip(raw, date):
    OUT.mkdir(exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = z.namelist()
        # Reject ambiguous or oversized artifacts before decompressing anything.
        if len(names) != len(set(names)) or len(names) > 100:
            raise ValueError("Artefacto ZIP con entradas duplicadas o excesivas")
        if any(info.file_size > 250_000_000 for info in z.infolist()):
            raise ValueError("Archivo del artefacto demasiado grande")
        if sum(info.file_size for info in z.infolist()) > 350_000_000:
            raise ValueError("Artefacto descomprimido supera el límite")
        mp4s = [n for n in names if n.endswith(".mp4") and "/" not in n]
        if len(mp4s) != 1:
            raise ValueError("Se esperaba exactamente un MP4 en el artefacto")
        expected = "umbral_" + date.replace("-", "") + ".mp4"
        if mp4s[0] != expected:
            raise ValueError("Nombre de MP4 diferente a la fecha de hoy")
        for key in [expected, "story_used.json", "caption.txt", "music.wav",
                    "cover.jpg", "intro_card.png", "outro_card.png",
                    "branding_timing.json"]:
            if key not in names:
                raise ValueError("Archivo ausente del artefacto: " + key)
        story = json.loads(z.read("story_used.json"))
        caption = z.read("caption.txt").decode("utf-8")
        verify_story(story, caption, date)
        # Reject stale renders from earlier runs on the same date.
        scheduled = json.loads(Path("stories.json").read_text(encoding="utf-8"))
        scheduled_stories = [s for s in scheduled if s.get("publish_date") == date]
        if os.getenv("UMBRAL_DYNAMIC_EPISODES") == "1":
            try:
                from .episode_state import validate_episode
            except ImportError:
                from episode_state import validate_episode
            validate_episode(date, "21", story.get("episode_number"), series=series_of(story))
            try:
                from .technical_learning import load_profile
            except ImportError:
                from technical_learning import load_profile
            if story.get("technical_profile") != load_profile(date, "21"):
                raise ValueError("Artefacto obsoleto: perfil audiovisual distinto al vigente")
            if not caption.startswith(caption_heading(story) + "\n"):
                raise ValueError("Descripción y número de episodio no coinciden")
            comparison_keys = ("title", "narration", "caption", "scenes", "editorial_protocol", "series", "visual_pack", "recreated_sounds", "storyboard", "image_seed_base", "cover_scene_index", "interactive")
        else:
            comparison_keys = ("title", "episode_number", "narration")
        variant = story.get("cinematic_render")
        if full_story_required(story, date):
            if variant is not None:
                raise ValueError("Historia abreviada obsoleta; regenerar el relato completo")
            if "storyboard" not in comparison_keys:
                comparison_keys += ("storyboard",)
        if variant is not None:
            try:
                from .cinematic5_policy import enabled, indexed_cut
            except ImportError:
                from cinematic5_policy import enabled, indexed_cut
            if not enabled():
                raise ValueError("Cinematic rollout disabled; recover original format")
            indexed = indexed_cut(date,"21")
            if (not isinstance(variant, dict) or variant != indexed
                    or variant.get("title") != story.get("title")
                    or variant.get("caption") != story.get("caption")
                    or not 55 <= len(variant.get("narration", "").split()) <= 85):
                raise ValueError("Invalid dated cinematic cut")
            comparison_keys = tuple(key for key in comparison_keys if key != "caption")
        if len(scheduled_stories) != 1 or any(
            story.get(key) != scheduled_stories[0].get(key)
            for key in comparison_keys
        ):
            raise ValueError("Artefacto obsoleto: no coincide con episodio oficial vigente")
        if z.getinfo("music.wav").file_size < 20000:
            raise ValueError("La música original está vacía")
        visual_holds.require_bytes(date, "21", z.read(expected))
        motion_files = story_motion.verify(story, expected, z.read)
        for filename in [expected, "story_used.json", "caption.txt",
                         "cover.jpg", "branding_timing.json", *motion_files]:
            (OUT / filename).write_bytes(z.read(filename))
    validate_cover(OUT / "cover.jpg")
    marks = json.loads((OUT / "branding_timing.json").read_text(encoding="utf-8"))
    cinematic = story.get("cinematic_render") is not None
    if cinematic:
        if not (marks.get("format") == "cinematic-5" and marks.get("intro_end") == 0
                and 25 <= marks.get("duration", 0) <= 35
                and 0 < marks["duration"] - marks.get("outro_start", 0) <= 2):
            raise ValueError("Invalid cinematic timing")
    elif not (0 < marks.get("intro_end", 0) < marks.get("outro_start", 0)
            < marks.get("duration", 0)):
        raise ValueError('Marcas temporales intro/outro incompatibles')
    duration = validate_mp4(OUT / expected, cinematic=cinematic) if cinematic else validate_mp4(OUT / expected)
    validate_full_story(story, date, marks, duration)
    if cinematic and abs(duration-marks["duration"]) > .3:
        raise ValueError("Cinematic timing mismatch")
    return {"title": story["title"], "duration": round(duration, 2),
            "file": str(OUT / expected), "date": date}


def main():
    date = local_day()
    recovery = os.getenv("UMBRAL_RECOVERY_DATE")
    if recovery:
        if recovery != "2026-11-23" or date != "2026-11-24":
            raise RuntimeError("Recovery authorization expired")
        date = recovery
    if (Path("docs/published") / (date + ".json")).exists():
        print("UMBRAL: ya hay un recibo para esta fecha, no se publica dos veces")
        (OUT / "already_published").parent.mkdir(exist_ok=True)
        (OUT / "already_published").write_text(date)
        return
    if "--local-render" in __import__("sys").argv:
        # The fallback is generated locally after the publisher refreshes main.
        # It passes exactly the same checks as a downloaded artifact.
        import sys
        os.environ["UMBRAL_DATE"] = date
        os.environ["UMBRAL_SLOT"] = "21"
        os.environ["UMBRAL_REQUIRE_DATED_STORY"] = "1"
        os.environ["UMBRAL_DYNAMIC_EPISODES"] = "1"
        os.environ.pop("UMBRAL_ANTICIPATE_MORNING", None)
        for name in ("UMBRAL_TEST_MODE", "UMBRAL_STORY_TITLE", "UMBRAL_REPLACEMENT_STORY_FILE"):
            os.environ.pop(name, None)
        subprocess.run([sys.executable, "render.py"], check=True)
        source = Path("output")
        story = json.loads((source / "story_used.json").read_text(encoding="utf-8"))
        extras = story_motion.extra_names(story_motion.identities(story))
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            for file in source.iterdir():
                if file.is_file() and (file.suffix == ".mp4" or file.name in (
                    "story_used.json", "caption.txt", "music.wav", "cover.jpg",
                    "intro_card.png", "outro_card.png", "branding_timing.json", *extras)):
                    archive.write(file, file.name)
        result = extract_run_zip(buffer.getvalue(), date)
        print("Local recovery validated:", result)
        return
    data = github_get(f"repos/{REPO}/actions/workflows/reel.yml/runs?per_page=30")
    candidates = select_runs(data.get("workflow_runs", []), date)
    if not candidates:
        raise RuntimeError("No hay una generación programada correcta para hoy; no se reutilizan vídeos")
    # A newer run can have an expired or stale artifact. Try older same-day
    # runs, but apply every existing editorial, numbering and media check.
    for run in candidates[:5]:
        try:
            art = github_get(f"repos/{REPO}/actions/runs/{run['id']}/artifacts")
            matches = [a for a in art.get("artifacts", [])
                       if a.get("name") == "umbral-reel" and not a.get("expired")]
            if len(matches) != 1:
                raise ValueError("No existe el artefacto único esperado")
            blob = github_get(f"repos/{REPO}/actions/artifacts/{matches[0]['id']}/zip", binary=True)
            result = extract_run_zip(blob, date)
        except (ValueError, RuntimeError, OSError, KeyError, StopIteration,
                zipfile.BadZipFile, subprocess.CalledProcessError) as exc:
            # Do not echo URLs, tokens or untrusted artifact text.
            print(f"Artefacto rechazado: run {run['id']} ({type(exc).__name__})")
            continue
        print("Reel verificado:", result["title"], result["duration"], "s; run", run["id"])
        return
    raise RuntimeError("Ningún artefacto reciente del día supera las validaciones")


if __name__ == "__main__":
    main()
