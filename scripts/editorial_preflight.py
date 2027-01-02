"""Read-only checks for dated official and reserve stories. Never select a fallback date."""
import argparse
from collections import Counter
import datetime as dt
import json
from pathlib import Path
import sys
import unicodedata
from zoneinfo import ZoneInfo

from scripts.cinematic5 import validate as validate_cut
from scripts import scene_first, caption_copy, ig_poll, jose_profile
from scripts.archive_art import STORY_SEQUENCES, pinned_assets
from scripts.cinematic5_policy import enabled
from scripts.series_identity import series_of
from scripts.storyboard import cast_identity, validate_storyboard
from scripts.story_format import full_story_required, validate_story_length
from scripts.umbral3_reserve import story_key

ROOT = Path(__file__).resolve().parents[1]
SLOTS = {"09": "stories_morning.json", "21": "stories.json"}
MADRID = ZoneInfo("Europe/Madrid")


def _read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _identity(text):
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def inspect(start, days, slots=("09", "21"), root=ROOT, *,
            require_cinematic=True):
    """Report each bad civil date and slot, without copying private story content."""
    catalogs = {slot: _read(root / file) for slot, file in SLOTS.items()}
    for entries in catalogs.values():
        if not isinstance(entries, list) or not all(isinstance(s, dict) for s in entries):
            raise ValueError("Catálogo editorial inválido")
    check_cuts = require_cinematic and enabled(root)
    cuts = _read(root / "cinematic5/scheduled.json") if check_cuts else {}
    if not isinstance(cuts, dict):
        raise ValueError("Índice Cinematic inválido")
    frequencies = {
        field: Counter(_identity(s[field]) for entries in catalogs.values() for s in entries
                       if isinstance(s.get(field), str))
        for field in ("title", "narration")
    }
    problems = []
    for offset in range(days):
        day = (start + dt.timedelta(days=offset)).isoformat()
        for slot in slots:
            try:
                matches = [s for s in catalogs[slot] if s.get("publish_date") == day]
                if len(matches) != 1:
                    raise ValueError(f"{len(matches)} relatos fechados; se necesita exactamente uno")
                story = matches[0]
                if "protagonist" in story:
                    jose_profile.validate(story)
                story_key(story)
                series_of(story)
                if story.get("visual_pack") in STORY_SEQUENCES:
                    pinned_assets(story, root)
                if "interactive" in story:
                    if slot != "21":
                        raise ValueError("La serie se emite por la noche")
                    ig_poll.attachment(story)
                if full_story_required(story, day):
                    validate_story_length(story)
                    shots = validate_storyboard(story)
                    if scene_first.enabled(story):
                        scene_first.split(story)
                        caption_copy.validate_copy(story)
                        if story["scenes"] != [shot["prompt"] for shot in shots]:
                            raise ValueError("Las imágenes no corresponden a los planos")
                        if type(story.get("cover_scene_index")) is not int or not 0 <= story["cover_scene_index"] < len(shots):
                            raise ValueError("Falta el plano para la portada y la apertura")
                if len(story["scenes"]) != 6 or "episode_number" in story:
                    raise ValueError("El respaldo necesita seis escenas y numeración dinámica")
                if any(frequencies[field][_identity(story[field])] != 1 for field in frequencies):
                    raise ValueError("Título o narración repetidos en los catálogos")
                if check_cuts:
                    key = f"{day}_{slot}"
                    cut = cuts.get(key)
                    if not isinstance(cut, dict):
                        raise ValueError("Falta el corte Cinematic")
                    validate_cut(cut)
                    jose_profile.validate_pair(story,cut)
                    if series_of(cut) != series_of(story):
                        raise ValueError("Serie distinta entre corte y respaldo")
                    if cast_identity(cut) != cast_identity(story):
                        raise ValueError("Personajes distintos entre corte y respaldo")
                    if any(cut.get(field) != story.get(field) for field in ("title", "caption", "visual_pack", "recreated_sounds", "interactive")):
                        raise ValueError("El corte y el respaldo no tienen los mismos metadatos editoriales")
                    if cut.get("visual_pack") in STORY_SEQUENCES:
                        pinned_assets(cut, root)
            except (ValueError, KeyError, TypeError, AttributeError, OSError) as error:
                problems.append((offset, day, slot, str(error)))
    return problems


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", type=dt.date.fromisoformat)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--slot", choices=SLOTS)
    mode.add_argument("--reserve", action="store_true")
    parser.add_argument("--strict", action="store_true",
                        help="With --reserve, require every editorial slot through day seven")
    args = parser.parse_args()
    if args.strict and not args.reserve:
        parser.error("--strict requires --reserve")
    today = args.date or dt.datetime.now(MADRID).date()
    # Do not suppress a valid long fallback if the short cut is missing/invalid.
    if args.slot:
        issues = inspect(today, 1, (args.slot,), require_cinematic=False)
        urgent_days = 1
    else:
        issues = inspect(today + dt.timedelta(days=1), 7)
        # Keep the existing near-term alert policy independent of batch readiness.
        urgent_days = 7 if args.strict else 3
        total = 7 * len(SLOTS)
        print(f"Guiones validados: {total - len(issues)}/{total}. "
              "La comprobación editorial no valida los MP4.")
    for offset, day, slot, issue in issues:
        level = "error" if offset < urgent_days else "warning"
        print(f"::{level}::Cola UMBRAL {day} {slot}:00: {issue}", file=sys.stderr)
    print(f"Cola UMBRAL: {len(issues)} franja(s) con aviso")
    return int(any(offset < urgent_days for offset, *_ in issues))


if __name__ == "__main__":
    raise SystemExit(main())
