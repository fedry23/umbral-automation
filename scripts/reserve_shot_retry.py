"""Bounded visual recovery for the private reserve, preserving shot action."""
from scripts.umbral3_semantic import choose_candidate

MAX_EXTRA_PER_VIDEO = 8
MAX_EXTRA_PER_SHOT = 2


def prompts(shot, continuity, authored, fits):
    """Make action-led alternatives without removing visible cast or visual anchors."""
    action = shot['action']
    camera = shot['camera']
    keys = list(dict.fromkeys([*shot.get('visible_cast', []), *shot['references']]))
    anchors = [continuity[key] for key in keys]
    candidates = [
        authored,
        ', '.join([action, *anchors, camera, 'single realistic photograph']),
        ', '.join([camera, action, *anchors, 'natural perspective']),
        ', '.join([action, *anchors, camera]),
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
