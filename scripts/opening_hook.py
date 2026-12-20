"""Dated rollout rules for the on-screen hook. No rendering dependencies."""
from functools import lru_cache
import json
from pathlib import Path

try:
    from .series_identity import is_archive
    from . import scene_first
except ImportError:
    from series_identity import is_archive
    import scene_first

HOOK_VERSION = "opening-hook-v1"


@lru_cache(maxsize=1)
def opening_hooks():
    try:
        table = json.loads((Path(__file__).resolve().parents[1]
                            / "learning/opening-hooks.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return table if isinstance(table, dict) else {}


def select_opening_hook(story, hooks=None):
    if is_archive(story):
        return None
    if hooks is None:
        hooks = opening_hooks()
    hook = hooks.get(f'{story.get("publish_date")}|{story.get("title")}')
    return hook if isinstance(hook, str) and hook.strip() and len(hook) <= 85 else None


def hook_marker(story):
    if scene_first.enabled(story):
        return {"version": scene_first.VERSION, "text": scene_first.split(story)[0]}
    text = select_opening_hook(story)
    return {"version": HOOK_VERSION, "text": text} if text else None


def validate_opening_hook(story, marks):
    scene_first.validate(story, marks)
    marker = hook_marker(story)
    if marks.get("opening_hook") != marker:
        raise ValueError("Apertura obsoleta: el gancho no coincide con la prueba vigente")
    return marker
