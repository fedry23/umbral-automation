"""Private, slot-bound finished media. Never posts to Instagram or writes receipts."""
import argparse
from collections import Counter
import datetime as dt
import hashlib
import io
import math
import json
from pathlib import Path
import subprocess
import sys
import os
import zipfile

from scripts import editorial_preflight as editorial
from scripts import visual_holds
from scripts.cinematic5_policy import indexed_cut, selected
from scripts.episode_state import inventory, receipt_key
from scripts.series_identity import ARCHIVE, CATALOGS, STORY, series_of
from scripts.technical_learning import load_profile
from scripts.umbral3_reserve import _digest, slots
from scripts.umbral3_storage import LIMIT

VERSION = 1
FILES = ("cover.jpg", "subtitles.ass", "story_used.json", "caption.txt",
         "branding_timing.json", "music.wav", "intro_card.png", "outro_card.png",
         "image_quality_report.json", "scene_contact_sheet.jpg")

def read(path):
    return json.loads(path.read_text(encoding="utf-8"))

def dated_story(root, day, slot):
    matches = [s for s in read(root / CATALOGS[slot]) if s.get("publish_date") == day]
    if len(matches) != 1:
        raise ValueError(f"{day} {slot}: fecha sin un único guion oficial")
    return matches[0]

def forecast(root, now, days=7):
    """Project numbers only; the publisher still requires actual receipts."""
    last, receipts = inventory(root)
    numbers = Counter({STORY: last, ARCHIVE: max((r["episode_number"]
        for r in receipts.values() if series_of(r) == ARCHIVE), default=0)})
    future = slots(now, days)  # Reject a timezone-naive clock before projecting.
    local = now.astimezone(editorial.MADRID)
    local_day = local.date().isoformat()
    # Do not plan/render the overdue slot again, but an official recovery can
    # still consume a number. The live publisher always checks settled receipts.
    for slot, starts, ends in (("09", 9, 15), ("21", 21, 24)):
        if not starts <= local.hour < ends or receipt_key(local_day, slot) in receipts:
            continue
        if slot == "09" and receipt_key(local_day, "21") in receipts:
            continue
        try:
            numbers[series_of(dated_story(root, local_day, slot))] += 1
        except (ValueError, KeyError) as error:
            yield {"date": local_day, "slot": slot, "error": str(error)}
            return
    # Validate the catalogues once per projection rather than parsing the entire
    # week for each slot. This cache never survives a change of checkout.
    begin = dt.date.fromisoformat(future[0]["date"])
    length = (dt.date.fromisoformat(future[-1]["date"]) - begin).days + 1
    issues = {(d, s): reason for _, d, s, reason in editorial.inspect(begin, length, root=root)}
    for row in future:
        day, slot = row["date"], row["slot"]
        if receipt_key(day, slot) in receipts:
            continue
        if slot == "09" and receipt_key(day, "21") in receipts:
            continue
        try:
            story = dated_story(root, day, slot)
            series = series_of(story)
        except (ValueError, KeyError) as error:
            # Unknown series may change either later counter: do not guess.
            yield {**row, "error": str(error)}
            break
        numbers[series] += 1
        if (day, slot) in issues:
            yield {**row, "error": issues[day, slot]}
            continue
        yield spec(root, day, slot, numbers[series], story)

def spec(root, day, slot, number, story=None):
    if type(number) is not int or number < 1:
        raise ValueError("Invalid projected number")
    story = dated_story(root, day, slot) if story is None else story
    cut = (indexed_cut(day, slot, root) if series_of(story) == ARCHIVE
           and selected(day, slot, root) else None)
    if series_of(story) == ARCHIVE and cut is None:
        raise ValueError("Archivo sin corte oficial inequívoco")
    profile = load_profile(day, slot, root)
    from scripts import story_motion
    plan = dict(version=VERSION, date=day, slot=slot, number=number, story=story,
                profile=profile, cut=cut)
    motion = story_motion.identities(story, root)
    if motion:
        plan["motion_3d"] = motion
    return plan

def key(plan):
    return _digest(["finished-media", plan]) + ".zip"

def video_name(plan):
    tail = "_09" if plan["slot"] == "09" else ""
    return "umbral_" + plan["date"].replace("-", "") + tail + ".mp4"

def visual_gate(report, count):
    if (not isinstance(report, list) or len(report) != count
            or not all(isinstance(row, dict) for row in report)
            or [row.get("scene") for row in report] != list(range(1, count + 1))):
        raise ValueError("Informe visual incompleto")
    flags = [str(row["scene"]) for row in report
             if row.get("visual_review_required") or row.get("failure")
             or not (row.get("semantic_match") is True
                     or row.get("source") == "pinned_original_illustration")]
    if flags:
        raise ValueError("Planos sin coincidencia automática: " + ", ".join(flags))

def validate_media(folder, plan, *, decode=False):
    from scripts.stage_daily_reel import validate_cover, validate_mp4, verify_story
    from scripts.story_format import validate_full_story
    from scripts.opening_hook import hook_marker
    from scripts.series_identity import caption_heading
    got = read(folder / "story_used.json")
    caption = (folder / "caption.txt").read_text(encoding="utf-8")
    verify_story(got, caption, plan["date"])
    expected = {**plan["story"], "episode_number": plan["number"],
                "technical_profile": plan["profile"], "date": plan["date"]}
    if plan["cut"] is not None:
        expected["cinematic_render"] = plan["cut"]
        expected["caption"] = plan["cut"]["caption"]
    if got != expected or not caption.startswith(caption_heading(expected) + "\n"):
        raise ValueError("Número, guion o perfil distinto de la previsión")
    marks = read(folder / "branding_timing.json")
    verify_count = len((plan["cut"] or expected)["scenes"])
    visual_gate(read(folder / "image_quality_report.json"), verify_count)
    if not any(line.startswith("Dialogue:") and line.rsplit(",", 1)[-1].strip()
               for line in (folder / "subtitles.ass").read_text(encoding="utf-8").splitlines()):
        raise ValueError("Faltan subtítulos")
    if (folder / "music.wav").stat().st_size < 20000:
        raise ValueError("Falta música")
    video = folder / video_name(plan)
    from scripts import story_motion
    story_motion.verify(got, video.name, lambda name: (folder / name).read_bytes())
    visual_holds.require_file(plan["date"], plan["slot"], video)
    duration = validate_mp4(video, cinematic=plan["cut"] is not None)
    if plan["cut"] is not None:
        if not (marks.get("format") == "cinematic-5" and marks.get("intro_end") == 0
                and 25 <= marks.get("duration", 0) <= 35
                and abs(marks["duration"] - duration) <= .3
                and 0 < marks["duration"] - marks.get("outro_start", 0) <= 2):
            raise ValueError("Archivo fuera del corte oficial corto")
    else:
        validate_full_story(got, plan["date"], marks, duration)
        if marks.get("opening_hook") != hook_marker(expected):
            raise ValueError("Apertura no corresponde al experimento")
    validate_cover(folder / "cover.jpg")
    if decode:
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(video),
                        "-map", "0:v:0", "-map", "0:a:0", "-f", "null", "-"], check=True)
    return duration

def pack(folder, plan):
    duration = validate_media(folder, plan, decode=True)
    from scripts import story_motion
    names = (*FILES, video_name(plan), *story_motion.extra_names(plan.get("motion_3d")))
    paths = [folder / name for name in names]
    if (any(p.is_symlink() or not p.is_file() or p.stat().st_size == 0 for p in paths)
            or sum(p.stat().st_size for p in paths) > LIMIT - 100_000):
        raise ValueError("Tamaño o archivo de reserva no válido")
    data = {p.name: p.read_bytes() for p in paths}
    manifest = dict(version=VERSION, key=key(plan), duration=duration,
                    files={name: hashlib.sha256(blob).hexdigest() for name, blob in data.items()})
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_STORED) as archive:
        archive.writestr("manifest.json", json.dumps(manifest, sort_keys=True))
        for name, blob in data.items():
            archive.writestr(name, blob)
    raw = out.getvalue()
    if len(raw) > LIMIT:
        raise ValueError("Paquete audiovisual demasiado grande")
    return raw

def unpack(raw, plan, destination=None):
    from scripts import story_motion
    names = (*FILES, video_name(plan), *story_motion.extra_names(plan.get("motion_3d")))
    if not 0 < len(raw) <= LIMIT:
        raise ValueError("Paquete audiovisual demasiado grande o vacío")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        if (sorted(x.filename for x in entries) != sorted(("manifest.json", *names))
                or sum(x.file_size for x in entries) > LIMIT
                or any(x.file_size <= 0 for x in entries)
                or archive.getinfo("manifest.json").file_size > 8192):
            raise ValueError("Contenido audiovisual inesperado")
        manifest = json.loads(archive.read("manifest.json"))
        if (manifest.get("version") != VERSION or manifest.get("key") != key(plan)
                or not isinstance(manifest.get("files"), dict)
                or set(manifest["files"]) != set(names)
                or type(manifest.get("duration")) not in (int, float)
                or not math.isfinite(manifest["duration"]) or not 15 <= manifest["duration"] <= 180):
            raise ValueError("Paquete de otra fecha, episodio o versión editorial")
        data = {}
        for name in names:
            blob = archive.read(name)
            if hashlib.sha256(blob).hexdigest() != manifest["files"][name]:
                raise ValueError("Hash audiovisual incorrecto")
            if destination is not None:
                data[name] = blob
    visual_holds.require_sha(plan["date"], plan["slot"], manifest["files"][video_name(plan)])
    if destination is not None:
        destination.mkdir(parents=True, exist_ok=False)
        for name, blob in data.items():
            (destination / name).write_bytes(blob)
        if abs(validate_media(destination, plan) - manifest["duration"]) > .01:
            raise ValueError("Duración distinta al manifiesto audiovisual")
    return manifest

def label(plan):
    return f"{plan['date']} {plan['slot']}:00"

def require_batch(root, stamp, date, offset):
    """Validate the exact seven days selected by the push, even across midnight."""
    pushed = dt.datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    if pushed.utcoffset() is None or offset not in range(7):
        raise ValueError("Invalid batch anchor")
    local = pushed.astimezone(editorial.MADRID)
    first = local.date() + dt.timedelta(days=int(local.hour >= 21))
    if date != (first + dt.timedelta(days=offset)).isoformat():
        raise ValueError("Batch date mismatch")
    issues = editorial.inspect(first, 7, root=root)
    if issues:
        for _, day, slot, error in issues:
            print(f"::error::Guion {day} {slot}: {error}")
        raise ValueError(f"Tanda incompleta: {14 - len(issues)}/14 guiones")
    print(f"UMBRAL_BATCH_SCRIPTS=14/14 start={first}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["plan", "render", "store", "restore", "eligible"], required=True)
    parser.add_argument("--date")
    parser.add_argument("--slot", choices=CATALOGS)
    parser.add_argument("--plan-file", type=Path)
    parser.add_argument("--directory", type=Path)
    args = parser.parse_args()
    root = editorial.ROOT
    if args.mode == "plan":
        from scripts.umbral3_hf_storage import HfBucketStore
        now = dt.datetime.now(editorial.MADRID)
        if os.environ.get("BOOTSTRAP") == "true":
            require_batch(root, os.environ["PUSHED_AT"], args.date, int(os.environ["OFFSET"]))
            # A daytime batch also includes this morning's already served slot.
            # Only a verified receipt can close it without checking a private ZIP.
            if args.slot and dt.date.fromisoformat(args.date) <= now.date():
                _, receipts = inventory(root)
                receipt = receipts.get(receipt_key(args.date, args.slot), {})
                if receipt.get("verification") == "published_media_read_back":
                    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as file:
                        print("render=false", file=file)
                    print(f"UMBRAL_RESERVE_ALREADY_PUBLISHED={args.date} {args.slot}:00")
                    return
        store = HfBucketStore.from_oidc()
        ready = checked = 0
        missing = []
        for plan in forecast(root, now):
            if ((args.slot and plan["slot"] != args.slot)
                    or (args.date and plan["date"] != args.date)):
                continue
            checked += 1
            if "error" in plan and args.date:
                raise ValueError(f"{label(plan)} no disponible: {plan['error']}")
            if "error" in plan:
                print(f"{label(plan)} no disponible: {plan['error']}")
                continue
            raw = store.get(key(plan))
            if raw is not None:
                try:
                    unpack(raw, plan)
                except visual_holds.VisualHoldError:
                    # Immutable private key cannot be overwritten. Do not count
                    # this package or repeatedly try to overwrite it. A corrected
                    # editorial plan has a new key; the regular publisher can
                    # independently select/render a distinct candidate.
                    print(f"::warning::{label(plan)} paquete privado rechazado visualmente; corregir plan")
                    continue
                ready += 1
                print(f"{label(plan)} paquete privado verificado")
            else:
                missing.append(plan)
        if args.date and not checked:
            raise ValueError("Franja de la tanda vencida, ya cerrada o fuera de previsión")
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as file:
            print(f"render={'true' if missing else 'false'}", file=file)
        print(f"UMBRAL_RESERVE_READY={ready}/{checked}; techo de la reserva 14")
        if missing:
            args.plan_file.write_text(json.dumps(missing[0], ensure_ascii=False))
    elif args.mode == "render":
        from render import render_story_media
        plan = read(args.plan_file)
        date = dt.date.fromisoformat(plan["date"])
        if plan["slot"] not in CATALOGS:
            raise ValueError("Franja de reserva inválida")
        # A failed render used to identify only a scene, not its selected date.
        print(f"UMBRAL_FINISHED_RENDERING={label(plan)}", flush=True)
        story = {**plan["story"], "episode_number": plan["number"], "technical_profile": plan["profile"]}
        render_story_media(story, args.directory, date, video_name(plan), active_profile=plan["profile"])
        validate_media(args.directory, plan)
    elif args.mode == "store":
        from scripts.umbral3_hf_storage import HfBucketStore
        plan = read(args.plan_file)
        if spec(root, plan["date"], plan["slot"], plan["number"]) != plan:
            raise ValueError("La reserva cambió antes de conservar el paquete")
        store = HfBucketStore.from_oidc()
        raw = pack(args.directory, plan)
        try:
            fresh = store.put_new(key(plan), raw)
        except RuntimeError as error:
            if "upload uncertain" not in str(error):
                raise
            fresh = True
        verified = store.get(key(plan))
        if verified is None or (fresh and hashlib.sha256(raw).digest() != hashlib.sha256(verified).digest()):
            raise RuntimeError("Lectura privada de verificación distinta o ausente")
        result = unpack(verified, plan)
        print(f"UMBRAL_FINISHED_VERIFIED={label(plan)}; {result['duration']:.2f}s")
    else:
        from scripts.episode_state import planned_episode
        from scripts.umbral3_hf_storage import HfBucketStore
        day, slot = args.date, args.slot
        if day != dt.datetime.now(editorial.MADRID).date().isoformat():
            raise ValueError("Solo se restaura la franja civil actual")
        number = planned_episode(day, slot, root)
        plan = spec(root, day, slot, number)
        store = HfBucketStore.from_oidc()
        if args.mode == "eligible":
            if visual_holds.held_hashes(day, slot):
                raw = store.get(key(plan))
                if raw is None:
                    raise SystemExit(2)
                try:
                    unpack(raw, plan)
                except visual_holds.VisualHoldError:
                    raise SystemExit(2) from None
            elif not store.exists(key(plan)):
                raise SystemExit(2)
            return
        raw = store.get(key(plan))
        if raw is None:
            raise SystemExit(2)
        unpack(raw, plan, args.directory)
        print(f"UMBRAL_FINISHED_RESTORED={label(plan)}")

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        # Remote SDK errors can include internal URLs; print only safe local validation.
        detail = f": {exc}" if type(exc) is ValueError else ""
        print(f"Reserva completa rechazada ({type(exc).__name__}){detail}", file=sys.stderr)
        raise SystemExit(1) from None
