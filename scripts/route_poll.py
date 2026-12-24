"""Resolve a closed native poll, never publish or keep raw voter data."""
import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path
import re
from zoneinfo import ZoneInfo
from . import ig_poll, publish_daily, editorial_preflight, premiere

MADRID = ZoneInfo("Europe/Madrid")
UTC = dt.timezone.utc


def load(file):
    return json.loads(file.read_text(encoding="utf-8"))


def dump(file, value):
    file.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def fingerprint(story, cut):
    pair = json.dumps([story, cut], ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(pair.encode()).hexdigest()


def authorize(api):
    me = api("GET", publish_daily.ACCOUNT, {"fields": "id,username"})
    if str(me.get("id")) != publish_daily.ACCOUNT or me.get("username") != "umbral.terror":
        raise ValueError("Cuenta distinta")


def probe(root, api):
    """Read an existing non-interactive Reel. No container, posts or secrets in logs."""
    authorize(api)
    sample = load(root / "docs/published/2026-12-20.json")
    media = sample["instagram_media_id"]
    if sample["verification"] != "published_media_read_back" or not re.fullmatch("[0-9]+", media):
        raise ValueError("Muestra no confirmada")
    response = api("GET", media + "/poll_attachment")
    if not isinstance(response, dict) or "error" in response:
        raise ValueError("Respuesta no reconocida")
    print("POLL_READ_OK • cuenta y ruta de lectura accesibles. Creación aún sin comprobar.")


def scheduled(entries, date):
    found = [s for s in entries if s.get("publish_date") == date]
    if len(found) != 1:
        raise ValueError("Programación ambigua")
    return found[0]


def count_window(plan, day, target):
    """Bound the chapter gap and require a declared count before overnight prep."""
    start, end = map(dt.date.fromisoformat, (day, target))
    gap = (end - start).days
    # The first premiere was published under an older, already-announced window.
    legacy = day == premiere.DAY and target == "2026-12-25" and plan.get("premiere") == premiere.KEY
    if not legacy and not 1 <= gap <= 3:
        raise ValueError("La continuación debe programarse en un máximo de tres días")
    raw = plan.get("count_after", {}).get(day)
    if raw is None:
        if legacy:
            return None
        raise ValueError("Falta ventana de recuento anunciada")
    count_from = ig_poll.expiration(raw)
    deadline = dt.datetime.combine(end, dt.time(1, 55), UTC)
    source_slot = dt.datetime.combine(start, dt.time(21), MADRID)
    if not source_slot < count_from < deadline:
        raise ValueError("Recuento fuera de la ventana de preparación")
    return count_from


def check_target(root, target, now, current, cut, plan):
    # Stop before the regular 02:17 UTC generation, even on a delayed runner.
    deadline = dt.datetime.combine(dt.date.fromisoformat(target), dt.time(1, 55), UTC)
    if now >= deadline or any((root / "docs" / folder / (target+".json")).exists()
                              for folder in ("pending", "published")):
        raise ValueError("Turno ya bloqueado. Conservar la reserva y revisar la serie")
    if fingerprint(current, cut) != plan["reserve"][target]:
        raise ValueError("Reserva editada por otra tarea")


def resolve(root, now, api, choose=None):
    if not now.tzinfo:
        raise ValueError("Se necesita hora absoluta")
    plan = load(root / "interactive/el-saco.json")
    days = plan["days"]
    if (len(days) not in (3, 4) or days != sorted(set(days))
            or any(dt.date.fromisoformat(d).isoformat() != d for d in days)):
        raise ValueError("Calendario de encuesta inválido")
    stories = load(root / "stories.json")
    cuts = load(root / "cinematic5/scheduled.json")
    path = ""
    for i, (day, target) in enumerate(zip(days, days[1:])):
        count_from = count_window(plan, day, target)
        record = root / "interactive/decisions" / (day + ".json")
        if record.exists():
            locked = load(record)
            if (locked.get("source") != day or locked.get("target") != target
                    or locked.get("path") not in (path + "A", path + "B")):
                raise ValueError("Decisión incoherente")
            path = locked["path"]
            if scheduled(stories, target).get("interactive", {}).get("path") != path:
                raise ValueError("Se ha alterado el camino ya elegido")
            continue
        special = i == 0 and plan.get("premiere") == premiere.KEY
        if special and day != premiere.DAY:
            raise ValueError("Fecha de estreno incorrecta")
        receipt = root / "docs/published" / ((premiere.KEY if special else day) + ".json")
        if not receipt.is_file():
            if now.astimezone(MADRID).date().isoformat() > day:
                raise ValueError("Falta el recibo del capítulo")
            return False
        row = premiere.script(root) if special else scheduled(stories, day)
        live = load(receipt)
        episode = row["interactive"]
        media = live["instagram_media_id"]
        if (episode["path"] != path or episode["id"] != plan["id"] or episode["parts"] != len(days)
                or live.get("verification") != "published_media_read_back"
                or live["title"] != row["title"] or live.get("slot") != ("especial" if special else "21")
                or live["date"] != day or not re.fullmatch(r"[0-9]+", media)
                or not live.get("permalink", "").startswith("https://www.instagram.com/reel/")):
            raise ValueError("No corresponde al Reel confirmado")
        published = ig_poll.expiration(live["published_at"])
        date_ok = (premiere.in_window(day,published) if special else
                   published.astimezone(MADRID).date().isoformat() == day)
        if not date_ok or published > now:
            raise ValueError("Fecha de publicación incoherente")
        key = target + "_21"
        old = scheduled(stories, target)
        check_target(root, target, now, old, cuts[key], plan)
        authorize(api)
        poll = api("GET", media + "/poll_attachment")
        args = {} if choose is None else {"choose": choose}
        result = ig_poll.verdict(poll, ig_poll.options(row), published, now, count_from=count_from, **args)
        if result is None:
            print("POLL_OPEN • Encuesta abierta. Se conserva la reserva.")
            return False
        winner, reason = result
        branch = path + winner
        new, short = plan["branches"][branch]
        expected = new["interactive"]
        if (new.get("publish_date") != target or expected["path"] != branch
                or expected["id"] != plan["id"] or expected["parts"] != len(days)
                or new["title"] == row["title"]):
            raise ValueError("Capítulo equivocado")
        # No claims of a majority on a draw. Keep the two catalogues identical.
        note = ("Desempate por sorteo" if reason == "draw" else "Ganó la votación")
        label = episode["options"]["AB".index(winner)]
        for piece in (new, short):
            piece["caption"] = piece["caption"].replace("\n\n", f"\n\n{note} · {label}.\n\n", 1)
        stories[stories.index(old)] = new
        cuts[key] = short
        dump(root / "stories.json", stories)
        dump(root / "cinematic5/scheduled.json", cuts)
        issues = editorial_preflight.inspect(dt.date.fromisoformat(target), 1, ("21",), root=root)
        if issues:
            raise ValueError("No se puede preparar el capítulo")
        record.parent.mkdir(exist_ok=True)
        with record.open("x", encoding="utf-8") as file:
            decision = dict(source=day, target=target, path=branch, method=reason)
            if count_from is not None:
                decision.update(count_policy="announced_snapshot", counted_at=now.isoformat())
            json.dump(decision, file, indent=2)
            file.write("\n")
        print("POLL_RESOLVED • Guion verificado. Pendiente de guardar en main.")
        return True
    return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--probe", action="store_true")
    args = parser.parse_args()
    try:
        if args.probe:
            probe(Path("."), publish_daily.api)
        else:
            resolve(Path("."), dt.datetime.now(UTC), publish_daily.api)
    except (ValueError, KeyError, TypeError, IndexError, OSError, RuntimeError, OverflowError) as error:
        # Keep the error class only, since remote exception text can contain IDs.
        print("::warning::POLL_PENDING • Revisar lectura, plazos y reserva. Sin decisión ni reenvío.",
              type(error).__name__)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
