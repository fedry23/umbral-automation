"""Public series identity; legacy rows without a field remain Historias."""
import json
from pathlib import Path

STORY = "history"
ARCHIVE = "archive"
CATALOGS = {"09": "stories_morning.json", "21": "stories.json"}


def series_of(row):
    series = row.get("series", STORY)
    if series not in (STORY, ARCHIVE):
        raise ValueError("Unknown UMBRAL series")
    return series


def scheduled_series(day, slot, root=Path(".")):
    catalog = Path(root) / CATALOGS[slot]
    if not catalog.is_file():
        return STORY
    rows = [r for r in json.loads(catalog.read_text(encoding="utf-8"))
            if r.get("publish_date") == day]
    if len(rows) > 1:
        raise ValueError("Ambiguous series for the official slot")
    return series_of(rows[0]) if rows else STORY


def is_archive(row):
    return series_of(row) == ARCHIVE


def heading(row):
    return "Archivo UMBRAL" if is_archive(row) else "Historia"


def receipt_marker_suffix(row):
    return " · " + ("ARCHIVO " if is_archive(row) else "EPISODIO ") + str(row["episode_number"])


def caption_heading(row):
    if row.get("special_preview"):
        return f"Historia especial: {row['title']}"
    return f"{heading(row)} {row['episode_number']}: {row['title']}"


def badge(row):
    if row.get("special_preview"):
        return "HISTORIA ESPECIAL"
    if row.get("interactive", {}).get("premiere"):
        return "TÚ DECIDES   ·   1/3"
    label = "ARCHIVO" if is_archive(row) else "HISTORIA"
    return f"{label} N.º {row['episode_number']:02d}"
