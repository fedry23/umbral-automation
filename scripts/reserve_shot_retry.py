"""Bounded visual recovery for the private reserve, preserving shot action."""
import re

from scripts.umbral3_semantic import choose_candidate

MAX_EXTRA_PER_VIDEO = 8
MAX_EXTRA_PER_SHOT = 2


def _trace_focus(shot):
    # The trace-only close-up and a later hand touching the same marks are
    # different actions. Emphasize the visible trace in recovery; do not
    # change the authored target or disguise a character's visible action.
    action = shot['action']
    if (shot.get('visible_cast')
            or re.search(r"\b(?:hand|hands|finger|fingers|fingertips|person|woman|man|face|arm)\b", action, re.I)
            or not re.search(r"\b(?:finger(?:tip)? marks|fingerprints?)\b", action, re.I)
            or not re.search(r"\b(?:misty?|condensation|fogged)\b", action, re.I)
            or not re.search(r"\b(?:window|glass|pane)\b", action, re.I)):
        return None
    return "one continuous pane, only clear oval patches in condensation"


def prompts(shot, continuity, authored, fits):
    """Make action-led alternatives without removing visible cast or visual anchors."""
    action = shot['action']
    camera = shot['camera']
    keys = list(dict.fromkeys([*shot.get('visible_cast', []), *shot['references']]))
    # Do not repeat a prop that already appears verbatim in the action.
    anchors = [continuity[key] for key in keys if continuity[key] not in action]
    focus = ("single subject in the foreground, clear silhouette"
             if shot.get("visible_cast") else "isolated focal detail, uncluttered background")
    from scripts.visual_feedback import focus_cues
    details = focus_cues(shot)[1:]
    trace = _trace_focus(shot)
    if trace:
        # Put the discriminating cue within the first bounded retries, rather
        # than after generic alternatives that may never get attempted.
        details = [trace, *details]
    # Put the differentiating object before the location. A shared location
    # first made close-ups turn into repeated wide views of the same building.
    candidates = [
        authored,
        *(', '.join([action, detail, camera, *anchors]) for detail in details),
        ', '.join([action, camera, focus, *anchors]),
        ', '.join([action, *anchors, camera, 'single realistic photograph']),
        ', '.join([action, *anchors, 'single continuous view, dramatic side light', camera]),
        ', '.join([camera, action, *anchors, 'natural perspective']),
    ]
    # A long shared mood is expendable. The exact action and identity stay.
    for candidates_tail in ([action, *anchors, camera], [action, *anchors]):
        candidates.append(', '.join(candidates_tail))
    found = []
    for value in candidates:
        if value not in found and fits(value):
            found.append(value)
    return found


def needs_retry(attempts):
    """Keep the original positive-margin rule; never turn a rejection into a pass."""
    if not attempts:
        return False
    try:
        choose_candidate(attempts)
    except RuntimeError:
        # All technical rejections can benefit from a different composition.
        return True
    else:
        return False


def failure_summary(attempts):
    return [{"technical": row["reasons"],
             "margin": round(row["semantic_margin"], 3)
             if row["semantic_margin"] is not None else None}
            for row in attempts]
