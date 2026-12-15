"""Private, read-only planning and scoring for the next opening experiment.

Use a separate, untracked roster. It never writes to the renderer or policies.
"""
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import statistics
import subprocess
from zoneinfo import ZoneInfo

from .episode_state import receipt_key
from .opening_hook import select_opening_hook
from .series_identity import CATALOGS, STORY, is_archive
from .technical_learning import frozen_mix, parameters_for

MADRID = ZoneInfo("Europe/Madrid")
ARMS = ("control", "anomaly")
SLOTS = ("09", "21")


def fingerprint(story):
    return hashlib.sha256(json.dumps(story, sort_keys=True, allow_nan=False).encode()).hexdigest()


def assignment(root, candidate, *, now, pilot_closed=False, idle=False, approved=False):
    """Call only with a private roster frozen in chronological groups of five per slot."""
    if not all(v is True for v in (approved, idle, pilot_closed)):
        return None
    root = Path(root)
    try:
        if now.utcoffset() is None:
            return None
        policy = json.loads((root / "learning/technical-policy.json").read_text())
        if not frozen_mix(policy):
            return None
        slot, day = candidate["slot"], candidate["date"]
        key = receipt_key(day, slot)
        if day <= now.astimezone(MADRID).date().isoformat():
            return None
        if any((root / "docs" / folder / (key + suffix)).exists()
               for folder, suffix in (("pending", ".json"), ("published", ".json"), ("reels", ".mp4"))):
            return None
        stories = json.loads((root / CATALOGS[slot]).read_text())
        story, = [s for s in stories if s.get("publish_date") == day]
        name = f'{day}|{story["title"]}'
        if (is_archive(story) or story.get("editorial_protocol") != "fixed-v1"
                or select_opening_hook(story) or fingerprint(story) != candidate["sha256"]
                or candidate.get("reviewed") is not True):
            return None
        text = select_opening_hook(story, {name: candidate["hook"]})
        index = candidate["index"]
        if not text or type(index) is not int or index < 0:
            return None
        # Rotate position in each block. Freeze the slot index before observing outcomes.
        variant = index % 5 == (index // 5 + (2 if slot == "21" else 0)) % 5
        return {"arm": ARMS[int(variant)], "hooks": {name: text} if variant else {}}
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return None


def visible(video, text):
    """Check actual letter coverage in a decoded first frame, not just metadata."""
    from PIL import Image, ImageChops
    from .brand_cards import _hook_tile
    tile = _hook_tile(720, text)
    if not tile:
        return False
    layer, mask, left = tile
    expected = Image.new("RGB", (720, 1280))
    expected.paste(layer, (left, 438), mask)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", str(video), "-frames:v", "1",
                          "-vf", "scale=720:1280", "-pix_fmt", "gray", "-f", "rawvideo", "-"],
                         check=True, stdout=subprocess.PIPE, timeout=20).stdout
    actual = Image.frombytes("L", (720, 1280), raw)
    area = (0, 438, 720, 690)
    letters = expected.convert("L").crop(area).point(lambda p: 255 if p > 210 else 0)
    bright = actual.crop(area).point(lambda p: 255 if p > 170 else 0)
    count = letters.histogram()[255]
    overlap = ImageChops.multiply(letters, bright).histogram()[255]
    return count > 200 and overlap >= .85 * max(count, bright.histogram()[255])


def evaluate(rows):
    """Private, one-source, preassigned exposure records joined against official receipts."""
    hold = {"decision": "hold"}
    groups = {(s, a): [] for s in SLOTS for a in ARMS}
    seen, mixes = set(), set()
    for r in rows:
        try:
            k = r["slot"], r["arm"]
            media = r["media_id"]
            if (not isinstance(media, str) or not media.isascii() or not media.isdecimal()
                    or media in seen or k not in groups):
                return hold
            if (r["source"] != "Windsor.ai Instagram" or r["series"] != STORY
                    or r["protocol"] != "fixed-v1" or r["verification"] != "published_media_read_back"
                    or any(r.get(f) is not True for f in ("assigned", "cover_matched", "frame_checked",
                               "quality_passed", "window_verified"))):
                return hold
            profile = r["technical_profile"]
            parameters_for(profile)
            mixes.add((profile["experiment"], profile["arm"]))
            age, reach, skip, watch, duration = (r[f] for f in (
                "age_hours", "reach", "skip", "watch_seconds", "duration_seconds"))
            if not all(type(v) in (int, float) and math.isfinite(v)
                       for v in (age, reach, skip, watch, duration)):
                return hold
            if not (21 <= age <= 27 and reach > 0 and 0 <= skip <= 1 and watch >= 0
                    and 35 <= duration <= 120):
                return hold
            seen.add(media)
            groups[k].append((reach, skip, watch / duration, duration, age))
        except (KeyError, ValueError, TypeError, AttributeError):
            return hold
    if len(mixes) != 1 or any(len(g) < 3 for g in groups.values()):
        return hold
    for a in ARMS:
        arm = groups["09", a] + groups["21", a]
        if len(arm) < 10 or sum(v[0] for v in arm) < 500:
            return hold
    effects = []
    for slot in SLOTS:
        x, y = [list(zip(*groups[slot, a])) for a in ARMS]
        delta = [statistics.median(v) - statistics.median(u) for u, v in zip(x, y)]
        if abs(delta[3]) > 5 or abs(delta[4]) > 1:
            return hold
        margin = 2.5 * math.sqrt(sum(statistics.variance(z[1]) / len(z[1]) for z in (x, y)))
        effects.append((delta[1], delta[2], statistics.mean(y[1])-statistics.mean(x[1]), margin))
    if any(d > .05 or w < -.10 for d, w, _, _ in effects):
        return {"decision": "revert"}
    if all(d <= -.05 and w >= 0 and mean + margin < -.02 for d, w, mean, margin in effects):
        return {"decision": "review"}
    return hold
