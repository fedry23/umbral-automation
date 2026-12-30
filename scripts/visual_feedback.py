"""Bounded prompt adaptation from human-reviewed, published UMBRAL frames.

This is not an anatomy detector. It never uses reach, scores or model output as
review labels, and never copies review text into prompts. Empty feedback keeps
the original photographic treatment.
"""
import json
from pathlib import Path
import re

DEFAULT = Path(__file__).resolve().parents[1] / "learning/visual-review.json"
LABELS = frozenset({"anatomy", "continuity", "abstract", "mismatch"})
BODY = re.compile(r"\b(?:person|figure|man|woman|adult|silhouette|caretaker|driver|resident|tailor|technician|projectionist|restorer|hand|hands|thumb|finger|fingers|face|worker|visitor|neighbor|protagonist|arm|arms|limb|limbs|body|boy|girl|child)\b", re.I)
DETAIL = re.compile(r"\b(?:hand|hands|finger|fingers|thumb|wrist|grip|sleeve|macro|close.up)\b", re.I)

def load_prior(path=DEFAULT):
    """Count each recurring defect at most once per confirmed media ID."""
    try:
        log = json.loads(Path(path).read_text(encoding="utf-8"))
        if log.get("version") != 1 or not isinstance(log.get("reviews"), list):
            return {}
        by_label = {label: set() for label in LABELS}
        for row in log["reviews"]:
            if not isinstance(row, dict) or row.get("status") != "reviewed":
                continue
            media = row.get("instagram_media_id")
            labels = row.get("labels")
            if not isinstance(media, str) or not re.fullmatch(r"[0-9]{5,25}", media) or not isinstance(labels, list):
                continue
            for label in LABELS:
                if label in labels:
                    by_label[label].add(media)
        return {key: len(ids) for key, ids in by_label.items()}
    except (OSError, ValueError, AttributeError):
        return {}

def focus_cues(shot):
    """Match only the reviewed full prompt. Never change the CLIP scoring targets."""
    try:
        table = json.loads(DEFAULT.with_name("shot-focus.json").read_text(encoding="utf-8"))
        cues = table.get(shot.get("prompt"), [])
        if isinstance(cues, list) and all(isinstance(v, str) and 0 < len(v) <= 90 for v in cues):
            return cues[:3]
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    return []


def targeted_prompt(shot, prior, *, fits=lambda prompt: True, base_prompt=None):
    """Preserve the authored action/anchors while adding at most two short cues."""
    base, action = base_prompt or shot["prompt"], shot["action"]
    frame = f'{action} {shot["camera"]}'
    additions = []
    cues = focus_cues(shot)
    if cues and base.startswith(action):
        focused = action + ", " + cues[0] + base[len(action):]
        if fits(focused):
            base = focused
    if prior.get("anatomy", 0) >= 2 and BODY.search(frame):
        if DETAIL.search(frame):
            additions.append("natural framing, connected anatomy")
        else:
            additions.append("coherent silhouette, natural proportions")
    recurring = [
        (max(prior.get("abstract", 0), prior.get("mismatch", 0)), "one single photographic image, physically plausible composition"),
        (prior.get("continuity", 0), "consistent practical light and materials"),
    ]
    additions.extend(cue for count, cue in sorted(recurring, reverse=True) if count >= 2)
    result, included = base, 0
    for cue in additions:
        next_prompt = f"{result}, {cue}"
        if included == 2:
            break
        if fits(next_prompt):
            result, included = next_prompt, included + 1
    return result

def semantic_targets(shots, continuity=None):
    """Judge each picture against what changes in the shot, not the shared mood."""
    continuity = continuity or {}
    actions = [", ".join([shot["action"], *(continuity[role] for role in shot.get("visible_cast", []))])
               for shot in shots]
    if len(set(x.casefold() for x in actions)) != len(shots):
        # Older board entries may differ in framing only.
        return [shot["prompt"] for shot in shots]
    return actions
