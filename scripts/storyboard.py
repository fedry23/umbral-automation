"""Versioned shot contract. Structural validation is not visual or narrative QA."""
import math
import re

def _text(value, field):
    if not isinstance(value, str) or not value.strip() or value != ' '.join(value.split()):
        raise ValueError(f'Invalid {field}')
    return value

def validate_storyboard(story):
    board = story.get('storyboard')
    if not isinstance(board, dict) or board.get('version') != 1:
        raise ValueError('Unsupported storyboard')
    canon = board.get('continuity')
    if not isinstance(canon, dict) or not canon:
        raise ValueError('Missing continuity bible')
    for ident, description in canon.items():
        if not isinstance(ident, str) or not re.fullmatch(r'[a-z][a-z0-9_]{0,39}', ident):
            raise ValueError('Invalid continuity identifier')
        _text(description, 'continuity description')
    shots = board.get('shots')
    if not isinstance(shots, list) or not 3 <= len(shots) <= 8:
        raise ValueError('Expected three to eight shots')
    if len(shots) != len(story.get('scenes', [])):
        raise ValueError('Scene/shot count mismatch')
    cast = board.get('cast', [])
    if (not isinstance(cast, list)
            or any(not isinstance(role, str) or role not in canon for role in cast)
            or len(cast) != len(set(cast))):
        raise ValueError('Invalid storyboard cast')
    seen_cast = set()
    used, prompts = set(), set()
    for index, shot in enumerate(shots):
        if not isinstance(shot, dict):
            raise ValueError('Invalid shot')
        for key in ('narration', 'action', 'camera', 'prompt'):
            _text(shot.get(key), key)
        if "reveal_cue" in shot:
            cue = _text(shot["reveal_cue"], "reveal cue")
            from scripts.story_motion import normalize
            text = normalize(shot["narration"])
            phrase = normalize(cue)
            if (not index or not phrase or cue not in shot["narration"]
                    or len(re.findall(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", text)) != 1):
                raise ValueError("Reveal cue must be unique within its narrated shot after the opener")
        prompt = shot['prompt']
        if not 8 <= len(prompt.split()) <= 50:
            raise ValueError('Prompt must contain 8–50 words before token validation')
        if prompt.casefold() in prompts:
            raise ValueError('Repeated shot prompt')
        prompts.add(prompt.casefold())
        refs = shot.get('references')
        if (not isinstance(refs, list) or not refs
                or any(not isinstance(ref, str) or ref not in canon for ref in refs)
                or len(set(refs)) != len(refs)):
            raise ValueError('Unknown or repeated continuity reference')
        # Require each referenced concise visual anchor literally in the prompt.
        for ref in refs:
            if canon[ref].casefold() not in prompt.casefold():
                raise ValueError(f'Prompt omits continuity anchor: {ref}')
        if cast or any(k in shot for k in ('visible_cast', 'character_framing')):
            visible = shot.get('visible_cast')
            if (not isinstance(visible, list)
                    or any(not isinstance(role, str) or role not in cast or role not in refs for role in visible)
                    or len(visible) != len(set(visible))
                    or set(cast).intersection(refs) != set(visible)):
                raise ValueError('Visible cast and continuity references disagree')
            framing = shot.get('character_framing')
            if (visible and framing not in ('full', 'medium', 'occluded', 'detail')) or (not visible and framing is not None):
                raise ValueError('Visible cast needs intentional character framing')
            seen_cast.update(visible)
        used.update(refs)
    if set(cast) != seen_cast:
        raise ValueError('Declared cast never appears')
    if set(canon) != used:
        raise ValueError('Unused continuity reference')
    if ' '.join(shot['narration'] for shot in shots) != story.get('narration'):
        raise ValueError('Shot narration must partition the original text exactly')
    return shots

def cast_identity(story):
    """Match the same declared character anchors between cuts, not shot counts."""
    board = story.get('storyboard', {})
    return {role: board['continuity'][role] for role in board.get('cast', [])}


def shot_boundaries(shots, cues, branding):
    """Map a shot to real speech cue boundaries, never interpolate word counts.
    Subtitle positions within a sentence remain estimated by the existing TTS.
    Reject partial cues, missing text and impossible time ranges.
    """
    start, end = float(branding['intro_end']), float(branding['outro_start'])
    if not math.isfinite(start) or not math.isfinite(end) or not 0 <= start < end:
        raise ValueError('Invalid story timing')
    if not cues or not shots:
        raise ValueError('Missing shot cues')
    story_cues = [(float(a), float(b), t) for a, b, t in cues
                  if a >= start - .02 and b <= end + .02 and t.strip()]
    previous = start - .02
    for a, b, _ in story_cues:
        if not math.isfinite(a) or not math.isfinite(b) or not previous <= a < b:
            raise ValueError('Non-monotonic cues')
        previous = b
    pos, boundaries = 0, [start]
    for i, shot in enumerate(shots):
        if pos >= len(story_cues):
            raise ValueError('Missing cue for shot')
        if i:
            boundaries.append(story_cues[pos][0])
        target = shot['narration']
        actual = ''
        while pos < len(story_cues):
            actual = (actual + ' ' + story_cues[pos][2]).strip()
            pos += 1
            if actual == target:
                break
            if not target.startswith(actual + ' '):
                raise ValueError('Shot boundary must coincide with a complete speech cue')
        if actual != target:
            raise ValueError('Incomplete shot narration')
    if pos != len(story_cues):
        raise ValueError('Unassigned story cues')
    boundaries.append(end)
    if any(b <= a for a, b in zip(boundaries, boundaries[1:])):
        raise ValueError('Non-positive shot duration')
    return boundaries


def image_boundaries(shots, cues, speech_bounds):
    """Keep the preceding view until the line revealing the new evidence is heard.

    Voice, subtitle and physical-insert times always use the original speech bounds.
    """
    from scripts.story_motion import cue_start
    bounds = list(speech_bounds)
    if len(bounds) != len(shots) + 1:
        raise ValueError("Missing shot boundaries")
    for i, shot in enumerate(shots):
        if "reveal_cue" in shot:
            start, end = speech_bounds[i:i + 2]
            onset = cue_start(shot["reveal_cue"], cues, start, end)
            if i == 0 or onset < start - .02 or onset >= end:
                raise ValueError("Reveal outside its shot")
            bounds[i] = max(onset, start)
    return bounds
