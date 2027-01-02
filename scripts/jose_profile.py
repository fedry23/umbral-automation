"""Versioned recurring character contract for UMBRAL fiction; no network or publication."""
import re
from scripts.storyboard import validate_storyboard

START = "2027-01-03"
IDENTITY = "jose-v1"
ANCHOR = "dark-haired stubbled man, charcoal jacket with rust-orange left shoulder patch"
FRAMINGS = ("full", "medium", "occluded", "detail")

def required(day, story):
    return str(day) >= START and story.get("series", "history") == "history"

def validate(story):
    """Check declared identity and visual continuity; never certify a generated face."""
    if story.get("protagonist") != IDENTITY or story.get("series", "history") != "history":
        raise ValueError("José must be the recurring protagonist of fiction")
    if not re.search(r"\bJosé\b", story.get("narration", ""), re.I):
        raise ValueError("Narration must identify José naturally")
    board = story.get("storyboard", {})
    if board.get("cast") != ["jose"] or board.get("continuity", {}).get("jose") != ANCHOR:
        raise ValueError("Missing canonical José visual identity")
    shots = validate_storyboard(story)
    if not any(s.get("visible_cast") == ["jose"] for s in shots):
        raise ValueError("At least one narrated action must show José")
    return shots

def validate_pair(full, short):
    if full.get("protagonist") is None and short.get("protagonist") is None:
        return # existing protected footage remains a valid legacy fallback
    validate(full)
    validate(short)
