#!/usr/bin/env python3
"""UMBRAL Instagram official API: one daily Reel, at 21:00 Europe/Madrid.

Requires the owner's own Instagram content-publishing token in GitHub Secrets.
Never prints credentials and never retries an ambiguous publish operation.
"""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import time
import urllib.parse
import urllib.error
import urllib.request
from zoneinfo import ZoneInfo

try:
    from .series_identity import caption_heading, is_archive, receipt_marker_suffix, series_of
except ImportError:
    try:
        from scripts.series_identity import caption_heading, is_archive, receipt_marker_suffix, series_of
    except ModuleNotFoundError:
        from series_identity import caption_heading, is_archive, receipt_marker_suffix, series_of

try:
    from . import ig_poll, premiere, visual_holds
except ImportError:
    try:
        from scripts import ig_poll, premiere, visual_holds
    except ModuleNotFoundError:
        import ig_poll, premiere, visual_holds

GRAPH = "https://graph.facebook.com/" + os.getenv("GRAPH_API_VERSION", "v25.0")
TZ = ZoneInfo("Europe/Madrid")
ACCOUNT = "17841465578937909"
OUT = Path("staged")
SLOT = os.getenv("UMBRAL_SLOT", "21")
if SLOT not in ("09", "21"):
    raise ValueError("UMBRAL_SLOT debe ser 09 o 21")

def special():
    value = os.getenv("UMBRAL_PREMIERE")
    if not value:
        return False
    if (value != premiere.KEY or SLOT != "21" or os.getenv("UMBRAL_TEST_MODE")
            or os.getenv("UMBRAL_DYNAMIC_EPISODES") == "1"):
        raise RuntimeError("Modo especial no válido")
    return True


def receipt_key(day):
    if special():
        return premiere.KEY
    return day + ("_09" if SLOT == "09" else "")



def now_local():
    return dt.datetime.now(TZ)


def publication_date_allowed(day):
    """Only the owner-requested night recovery may cross midnight."""
    if special():
        return premiere.in_window(day, now_local())
    today = now_local().date().isoformat()
    return today == day or (
        SLOT == "21" and day == "2026-11-23" and today == "2026-11-24"
        and os.getenv("UMBRAL_RECOVERY_DATE") == day
    )


def target_time(day):
    return dt.datetime.combine(dt.date.fromisoformat(day), dt.time(9 if SLOT == "09" else 21, 0), tzinfo=TZ)


def test_release_allowed(day):
    """A distinct, owner-approved public test; not the regular daily Reel."""
    return (os.getenv("UMBRAL_TEST_MODE") in ("cinematic-episode-6", "cinematic-episode-7")
            and now_local().date().isoformat() == day)



def daily_marker(day):
    if special():
        return premiere.MARKER
    if test_release_allowed(day):
        episode = "7" if os.getenv("UMBRAL_TEST_MODE") == "cinematic-episode-7" else "6"
        return "🩸 UMBRAL · PRUEBA " + episode + " · " + day
    return "🩸 UMBRAL · OFICIAL · " + day + (" · MAÑANA" if SLOT == "09" else "")


def one_time_late_allowed(day):
    """Allow an explicitly configured, date-scoped recovery, never globally."""
    configured = os.getenv("UMBRAL_ONE_TIME_LATE_DATE", "")
    return (test_release_allowed(day)
            or (configured in ("2026-11-16", "2026-11-17")
                and configured == day
                and now_local().date().isoformat() == day))


def full_caption(text, day):
    text = text.strip()
    marker = daily_marker(day)
    if special():
        if text != premiere.script()["caption"].strip():
            raise ValueError("Descripción de estreno inesperada")
        return text + "\n\n" + marker
    if not test_release_allowed(day):
        story = json.loads((OUT / "story_used.json").read_text(encoding="utf-8"))
        marker += receipt_marker_suffix(story)
    if marker in text.splitlines():
        return text
    if (not test_release_allowed(day) and day >= "2026-12-21"
            and os.getenv("UMBRAL_DYNAMIC_EPISODES") == "1"):
        try:
            from .caption_copy import public_copy
        except ImportError:
            from caption_copy import public_copy
        text = public_copy(text, caption_heading(story), story["caption"])
        if len(text) + len(marker) + 2 > 2200:
            raise ValueError("La descripción excede el límite antes de añadir la marca")
    return text[:2200-len(marker)-2] + "\n\n" + marker


class ContainerRejected(RuntimeError):
    """Explicit, transient rejection of an unpublished container only."""


def slot_open(day, *, release=False):
    clock = now_local()
    if special():
        return premiere.in_window(day, clock)
    # Do not let a long wait or an API call leak past the civil window.
    if test_release_allowed(day) or one_time_late_allowed(day):
        return publication_date_allowed(day)
    if clock.date().isoformat() != day:
        return False
    start, stop = (5, 15) if SLOT == "09" else (17, 24)
    return (int(SLOT) if release else start) <= clock.hour < stop


def api(method, path, params=None):
    token = os.environ.get("IG_ACCESS_TOKEN")
    if not token:
        raise RuntimeError("Falta el secreto IG_ACCESS_TOKEN para publicar")
    body = dict(params or {})
    endpoint = GRAPH.rstrip("/") + "/" + path.lstrip("/")
    if method == "GET":
        endpoint += "?" + urllib.parse.urlencode(body)
        req = urllib.request.Request(endpoint, method="GET", headers={"Authorization": "Bearer " + token})
    else:
        req = urllib.request.Request(
            endpoint, data=urllib.parse.urlencode(body).encode("utf-8"),
            method=method, headers={"Authorization": "Bearer " + token})
    attempts = 3 if method == "GET" else 1
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(req, timeout=65) as response:
                return json.load(response)
        except urllib.error.HTTPError as exc:
            if method == "GET" and exc.code in (429, 500, 502, 503, 504) and attempt + 1 < attempts:
                exc.close()
                time.sleep(2 ** attempt)
                continue
            try:
                err = json.loads(exc.read()).get("error", {})
                code = err.get("code", exc.code)
                msg = str(err.get("message", "No details")).replace(token, "[REDACTED]")
            except Exception:
                code, msg = exc.code, "HTTP error"
            finally:
                exc.close()
            if (method == "POST" and path == f"{ACCOUNT}/media"
                    and code in (1, 2) and exc.code not in (401, 403, 429)):
                raise ContainerRejected(f"Meta rechazó la preparación, código {code}") from None
            raise RuntimeError(f"Instagram Graph API {method} error {code}: {msg}") from None
        except (urllib.error.URLError, TimeoutError):
            if method == "GET" and attempt + 1 < attempts:
                time.sleep(2 ** attempt)
                continue
            raise RuntimeError(f"Instagram Graph API {method}: fallo de red; no se repite la escritura") from None


def owned_media(max_pages=20):
    """Read-only paginated account inventory. Fail closed if incomplete."""
    from urllib.parse import urlsplit, parse_qs
    cursor = None
    seen_cursors = set()
    for _ in range(max_pages):
        params = {"fields": "id,caption,permalink,timestamp,media_type,media_product_type",
                  "limit": 100}
        if cursor:
            params["after"] = cursor
        data = api("GET", f"{ACCOUNT}/media", params)
        if not isinstance(data.get("data"), list):
            raise RuntimeError("Meta devolvió un listado incompleto; no se permite publicar")
        yield from data["data"]
        next_url = data.get("paging", {}).get("next")
        if not next_url:
            return
        parts = urlsplit(next_url)
        if parts.scheme != "https" or parts.hostname != "graph.facebook.com":
            raise RuntimeError("Paginación Meta inesperada")
        values = parse_qs(parts.query).get("after", [])
        if len(values) != 1 or not values[0] or values[0] in seen_cursors:
            raise RuntimeError("Paginación Meta repetida o inválida")
        cursor = values[0]
        seen_cursors.add(cursor)
    raise RuntimeError("Inventario Meta supera límite de páginas; detener por seguridad")


def already_published(day):
    """Only the matching official episode blocks a scheduled publication.

    Tests and legacy day-only markers do not identify the official episode.
    Durable publish intent and receipt remain enforced separately.
    """
    story, _ = read_story(day)
    marker = daily_marker(day)
    if special() or test_release_allowed(day):
        expected = marker
    else:
        expected = marker + receipt_marker_suffix(story)
    prefixes = (marker + " · EPISODIO ", marker + " · ARCHIVO ")
    for item in owned_media():
        if item.get("media_product_type") != "REELS":
            continue
        lines = (item.get("caption") or "").splitlines()
        if expected in lines:
            return item
        if special() and "EL SACO DE DORMIR · 1/3" in lines:
            raise RuntimeError("Posible estreno anterior. Conciliar antes de publicar")
        if not test_release_allowed(day) and any(line.startswith(prefixes) for line in lines):
            raise RuntimeError("Official slot already published with a different number; reconcile, do not POST")
    return None


def read_story(day):
    story = json.loads((OUT / "story_used.json").read_text(encoding="utf-8"))
    caption = (OUT / "caption.txt").read_text(encoding="utf-8")
    if story.get("date") != day or story.get("publish_date") != day:
        raise ValueError("No se puede publicar: no coincide la fecha del relato")
    if not story.get("caption", "").strip() or story["caption"].strip() not in caption:
        raise ValueError("La descripción no corresponde al relato verificado")
    return story, caption


def token_preflight():
    who=api("GET",ACCOUNT,{"fields":"id,username"})
    if who.get("username") != "umbral.terror":
        raise RuntimeError("Cuenta Meta incorrecta")
    details=api("GET","debug_token",{"input_token":os.environ["IG_ACCESS_TOKEN"]}).get("data",{})
    if not details.get("is_valid") or "instagram_content_publish" not in details.get("scopes",[]):
        raise RuntimeError("Token invalido o sin permiso de publicacion")
    expiry=details.get("expires_at",0)
    if expiry:
        days=(expiry-now_local().timestamp())/86400
        if days < 1:
            raise RuntimeError("Token caducado o caduca en menos de 24 horas")
        if days < 10:
            print("::warning::Token Meta caduca en menos de diez dias; renovar")
        print("Token validado; caduca UTC",dt.datetime.fromtimestamp(expiry,dt.timezone.utc).isoformat())


def create_container(day, payload):
    """Retry only a known, rejected /media request, never /media_publish."""
    for pause in (0, 30, 120):
        if pause:
            time.sleep(pause)
            if not slot_open(day) or already_published(day):
                raise RuntimeError("Preparación cancelada al volver a conciliar")
        if (not slot_open(day) or intent_path(day).exists()
                or (Path("docs/published") / (receipt_key(day) + ".json")).exists()):
            raise RuntimeError("Turno cerrado o con registro previo")
        try:
            return api("POST", f"{ACCOUNT}/media", payload)
        except ContainerRejected:
            if pause == 120:
                raise
            print("::warning::Rechazo transitorio al crear contenedor. Se comprobará el turno de nuevo.")


def prepare(day, video_url, cover_url=None):
    if not publication_date_allowed(day):
        raise ValueError("La fecha programada no es la fecha local de hoy")
    if not slot_open(day):
        raise RuntimeError("Fuera de la ventana local de preparación")
    if not video_url.startswith("https://"):
        raise ValueError("Instagram requiere una URL HTTPS pública")
    if cover_url:
        from urllib.parse import urlsplit
        parsed = urlsplit(cover_url)
        if (parsed.scheme != "https" or parsed.netloc != "fedry23.github.io"
                or not parsed.path.startswith("/umbral-automation/reels/")
                or not parsed.path.endswith(".jpg")):
            raise ValueError("La portada debe ser un JPEG público de GitHub Pages")
    token_preflight()
    story, caption = read_story(day)
    metadata = render_metadata(day, story)
    if special():
        prefix = "https://fedry23.github.io/umbral-automation/reels/" + premiere.KEY
        if (video_url.split("?")[0] != prefix+".mp4" or not cover_url
                or cover_url.split("?")[0] != prefix+".jpg"):
            raise ValueError("Dirección del estreno incorrecta")
    previous = already_published(day)
    if previous:
        status = {"status": "already_published", "media_id": previous["id"], "date": day,
                  "title": story["title"], "episode_number": story.get("episode_number"),
                  "cover_url": cover_url, **metadata}
        (OUT / "prepared.json").write_text(json.dumps(status))
        print("Un Reel del mismo día ya existe; omitiendo preparación")
        return
    if intent_path(day).exists():
        raise RuntimeError("Hay un intento persistente sin resolver; verificar Instagram, NO publicar de nuevo")
    check_episode(day, story.get("episode_number"), series=series_of(story))
    payload = {"media_type": "REELS", "video_url": video_url,
               "caption": full_caption(caption, day), "share_to_feed": "true"}
    if cover_url:
        payload["cover_url"] = cover_url
    if "interactive" in story:
        if test_release_allowed(day) or SLOT != "21":
            raise ValueError("La serie interactiva está reservada al turno nocturno")
        payload.update(ig_poll.attachment(story))
        if "poll_attachment" in payload:
            metadata["poll_requested"] = True
    res = create_container(day, payload)
    container = res["id"]
    print("Contenedor creado, esperando procesado")
    # Meta can need several minutes; never publish unfinished media.
    deadline = now_local() + dt.timedelta(minutes=35)
    while now_local() < deadline:
        status = api("GET", container, {"fields": "status_code,status"})
        code = status.get("status_code")
        if code == "FINISHED":
            result = {"status": "prepared", "container": container,
                      "date": day, "title": story["title"], "cover_url": cover_url,
                      "episode_number": story.get("episode_number"), **metadata}
            (OUT / "prepared.json").write_text(json.dumps(result))
            print(f"Contenedor terminado para el turno de las {SLOT}:00")
            return
        if code in ("ERROR", "EXPIRED"):
            raise RuntimeError("Instagram rechazó el contenedor: " + str(code) + "; detalle=" + str(status.get("status", "sin detalle"))[:400])
        time.sleep(15)
    raise RuntimeError("Meta no terminó de procesar el Reel en 35 minutos")


def wait_until_target(day):
    target = target_time(day)
    if now_local() > target + dt.timedelta(seconds=20):
        raise RuntimeError("La hora objetivo ya pasó; publicación tardía gestionada por el llamador")
    while True:
        remaining = (target - now_local()).total_seconds()
        if remaining <= 0:
            break
        time.sleep(min(remaining, 30.0))
    if now_local() > target + dt.timedelta(seconds=20):
        raise RuntimeError("La hora objetivo ya pasó durante la espera; revisar la ejecución")


def publish(day):
    data = json.loads((OUT / "prepared.json").read_text())
    if data["date"] != day:
        raise ValueError("La fecha del contenedor no coincide")
    if data["status"] == "already_published":
        record_verified(day, data["media_id"], data)
        return
    if data["status"] != "prepared":
        raise ValueError("No existe contenedor terminado")
    previous = already_published(day)
    if previous:
        print("Encontrado Reel del día en Instagram; no se duplica")
        media_id = previous["id"]
    else:
        if intent_path(day).exists():
            raise RuntimeError("Publicación previa incierta: bloqueo persistente, NO reintentar")
        # Never leave a persistent publish intent while merely waiting for the
        # release hour. A delayed/cancelled scheduler must be harmless.
        # The shared publisher lock protects the wait; the durable intent is
        # committed immediately before the irreversible Meta publication call.
        if now_local() < target_time(day):
            wait_until_target(day)
        if not slot_open(day, release=True):
            raise RuntimeError("Expired date before POST; do not publish")
        persist_intent(day, data)
        # The initial Meta read happened before the persistent intent. Reconcile
        # once again immediately before the irreversible Meta write, while the
        # shared workflow lock and durable intent are still held.
        # Incomplete/ambiguous Meta reads must fail closed, never cause a POST.
        published_at_release = already_published(day)
        if not slot_open(day, release=True):
            raise RuntimeError("Expired date during final Meta reconciliation; do not publish")
        if published_at_release:
            print("Reel detectado en la comprobación final; no se publica otra vez")
            media_id = published_at_release["id"]
        else:
            # Perform ONE publish request. If the network drops, inspect media
            # before retrying; never automatically repeat an uncertain POST.
            try:
                result = api("POST", f"{ACCOUNT}/media_publish",
                             {"creation_id": data["container"]})
                media_id = result["id"]
                if data.get("poll_requested") and (
                        result.get("caption_add_on_attachment_status") == "POLL_CREATION_FAILURE"
                        or result.get("config_issue") == "CAPTION_NOT_ATTACHED"):
                    data["poll_failure"] = True
                    print("::warning::Reel publicado sin encuesta. No se repite el envío.")
            except Exception:
                found = already_published(day)
                if not found:
                    raise RuntimeError("Publicación ambigua: revisar Instagram; NO reintentar automáticamente") from None
                media_id = found["id"]
    record_verified(day, media_id, data)


def intent_path(day):
    if special():
        return Path("docs/pending") / (premiere.KEY + ".json")
    key = ("test-cinematic-episode-7" if os.getenv("UMBRAL_TEST_MODE") == "cinematic-episode-7"
           else "test-cinematic-episode-6") if test_release_allowed(day) else day
    return Path("docs/pending") / (key + ("_09" if SLOT == "09" else "") + ".json")


def render_metadata(day, story):
    if special():
        return premiere.metadata(story, OUT)
    if story.get("interactive", {}).get("premiere"):
        raise ValueError("El estreno no puede ocupar una franja regular")
    if os.getenv("UMBRAL_DYNAMIC_EPISODES") != "1" or test_release_allowed(day):
        return {}
    try:
        from .technical_learning import load_profile
    except ImportError:
        from technical_learning import load_profile
    profile = load_profile(day, SLOT)
    if story.get("technical_profile") != profile:
        raise ValueError("Stale render profile")
    _, caption = read_story(day)
    if not caption.startswith(caption_heading(story) + "\n"):
        raise ValueError("Stale caption number")
    marks = json.loads((OUT / "branding_timing.json").read_text())
    duration = marks["duration"]
    try:
        from .opening_hook import validate_opening_hook
    except ImportError:
        from opening_hook import validate_opening_hook
    marker = validate_opening_hook(story, marks)
    import math
    if type(duration) not in (int, float) or not math.isfinite(duration) or duration <= 0:
        raise ValueError("Invalid render duration")
    editorial = story.get("editorial_protocol")
    if editorial is not None and editorial not in ("fixed-v1", "scene-first-v1"):
        raise ValueError("Unknown editorial protocol")
    metadata = {"slot": SLOT, "technical_profile": profile, "duration_seconds": duration,
                "editorial_protocol": editorial}
    if marker:
        metadata["opening_hook_version"] = marker["version"]
    if is_archive(story):
        metadata["series"] = series_of(story)
    if story.get("cinematic_render") is not None:
        try:
            from .cinematic5_policy import indexed_cut
        except ImportError:
            from cinematic5_policy import indexed_cut
        if story["cinematic_render"] != indexed_cut(day,SLOT) or not 25 <= duration <= 35:
            raise ValueError("Stale cinematic render metadata")
        metadata["render_format"] = "cinematic-5"
    return metadata


def check_episode(day, number, *, series=None):
    if os.getenv("UMBRAL_DYNAMIC_EPISODES") == "1" and not test_release_allowed(day):
        try:
            from .episode_state import validate_episode
        except ImportError:
            from episode_state import validate_episode
        validate_episode(day, SLOT, number, series=series)


def persist_intent(day, data):
    """Durable before POST: a crashed run cannot silently publish twice."""
    import subprocess
    if os.getenv("UMBRAL_DURABLE_GUARD") != "1":
        raise RuntimeError("Publicación bloqueada: falta activar registro persistente")
    subprocess.run(["git","pull","--rebase","origin","main"], check=True)
    path = intent_path(day)
    if path.exists() or (Path("docs/published") / path.name).exists():
        raise RuntimeError("Existing intent or receipt after refresh; do not POST")
    check_episode(day, data.get("episode_number"), series=series_of(data))
    story, _ = read_story(day)
    if os.getenv("UMBRAL_DYNAMIC_EPISODES") == "1" and not test_release_allowed(day):
        try:
            from .series_identity import CATALOGS
        except ImportError:
            from series_identity import CATALOGS
        rows = [s for s in json.loads(Path(CATALOGS[SLOT]).read_text(encoding="utf-8"))
                if s.get("publish_date") == day]
        if len(rows) != 1 or any(story.get(k) != rows[0].get(k) for k in (
                "title", "series", "narration", "caption", "scenes", "storyboard",
                "visual_pack", "recreated_sounds", "editorial_protocol", "image_seed_base",
                "cover_scene_index", "interactive", "hook")):
            raise ValueError("Stale storyboard or editorial version after refresh")
        # A reviewed rejection can arrive during the wait for 09:00 or 21:00.
        # Read the refreshed registry before writing an intent or sending anything.
        video = OUT / ("umbral_" + receipt_key(day).replace("-", "") + ".mp4")
        visual_holds.require_file(day, SLOT, video)
        motion = OUT / "story_motion.json"
        if motion.is_file():
            # The audio compatibility pass can have remuxed the original MP4.
            visual_holds.require_sha(day, SLOT, json.loads(motion.read_text())["video_sha256"])
    if story.get("episode_number") != data.get("episode_number"):
        raise ValueError("Prepared container episode mismatch")
    for key, value in render_metadata(day, story).items():
        if data.get(key) != value:
            raise ValueError("Prepared container metadata mismatch")
    if not slot_open(day, release=True):
        raise RuntimeError("Expired publication date")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"date": day, "container": data["container"],
                               "status": "publish_intent", "episode_number": data.get("episode_number"), "slot": data.get("slot", SLOT),
                               "title": data.get("title"), "technical_profile": data.get("technical_profile"),
                               "duration_seconds": data.get("duration_seconds"), "editorial_protocol": data.get("editorial_protocol"),
                               "cover_url": data.get("cover_url")}, indent=2))
    record = json.loads(path.read_text())
    record.update({key:data[key] for key in ("series","render_format","opening_hook_version") if key in data})
    path.write_text(json.dumps(record,indent=2))
    for args in (["git","add",str(path)],
                 ["git","commit","-m","UMBRAL: registrar intento antes de publicar " + day],
                 ["git","push","origin","HEAD:main"]):
        subprocess.run(args,check=True)


def record_verified(day, media_id, data):
    # Save the returned ID immediately, even if subsequent reads fail.
    output = {"date":day,"title":data.get("title",""),
              "episode_number":data.get("episode_number"),
              "instagram_media_id":media_id,"published_at":now_local().isoformat(),
              "verification":"pending","cover_url_sent":data.get("cover_url")}
    for key in ("slot", "technical_profile", "duration_seconds", "editorial_protocol", "render_format", "series", "opening_hook_version"):
        if key in data:
            output[key] = data[key]
    path = OUT / "published.json"
    path.write_text(json.dumps(output,indent=2,ensure_ascii=False))
    for attempt in range(12):
        media = api("GET",media_id,{"fields":"id,permalink,media_type,media_product_type,thumbnail_url,timestamp"})
        if (media.get("id") == media_id and media.get("media_product_type") == "REELS"
                and isinstance(media.get("permalink"), str)
                and media["permalink"].startswith("https://www.instagram.com/reel/")
                and media.get("timestamp")):
            output.update(permalink=media["permalink"],verification="published_media_read_back")
            if data.get("poll_requested"):
                output["poll_status"] = "failed" if data.get("poll_failure") else "pending"
                # Save the receipt independently of poll visibility or propagation.
                path.write_text(json.dumps(output,indent=2,ensure_ascii=False))
                try:
                    row, _ = read_story(day)
                    ig_poll.unpack(api("GET", media_id + "/poll_attachment"), ig_poll.options(row))
                except (ValueError, RuntimeError, TypeError, OSError, KeyError):
                    print("::warning::Encuesta sin confirmar. Revisar lectura, nunca reenviar.")
                else:
                    output["poll_status"] = "verified"
                    print("Encuesta nativa de dos opciones verificada")
            if media.get("timestamp"):
                output["published_at"] = media["timestamp"]
            if media.get("thumbnail_url") and (OUT/"cover.jpg").exists():
                output["cover_verification"] = compare_cover(media["thumbnail_url"],OUT/"cover.jpg")
            path.write_text(json.dumps(output,indent=2,ensure_ascii=False))
            print("Publicación verificada:",media_id,media["permalink"])
            if data.get("cover_url") and not output.get("cover_verification",{}).get("matched"):
                raise RuntimeError("Reel publicado; portada NO confirmada. No volver a publicar")
            return
        time.sleep(10)
    raise RuntimeError("ID guardado pero lectura de publicación pendiente; NO repetir POST")


def compare_cover(url, local):
    """Compare normalized pixels; Meta recompresses JPEG, so hashes differ."""
    import io
    import numpy as np
    from PIL import Image, ImageOps
    with urllib.request.urlopen(url,timeout=45) as response:
        raw=response.read(8_000_001)
    (OUT/"instagram_cover.jpg").write_bytes(raw)
    with Image.open(io.BytesIO(raw)) as actual, Image.open(local) as expected:
        actual=actual.convert("RGB")
        expected=ImageOps.fit(expected.convert("RGB"),actual.size)
        a=np.asarray(actual.resize((90,160)),dtype=float)
        b=np.asarray(expected.resize((90,160)),dtype=float)
        error=float(np.mean(np.abs(a-b)))
    return {"matched":error < 18,"mean_pixel_error":round(error,3),
            "method":"center-crop resize mean absolute RGB error <18/255"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["prepare", "publish"])
    parser.add_argument("--date", required=True)
    parser.add_argument("--video-url")
    parser.add_argument("--cover-url", help="JPEG 9:16 público de portada, si existe")
    args = parser.parse_args()
    if args.command == "prepare":
        if not args.video_url:
            parser.error("--video-url es obligatorio")
        prepare(args.date, args.video_url, cover_url=args.cover_url)
    else:
        publish(args.date)


if __name__ == "__main__":
    main()
