"""Action-first photographic direction for narrated fiction. No downloads or posting."""
import re

from scripts import scene_first
from scripts.visual_feedback import targeted_prompt

# The relative look score is a tie-breaker, never a substitute for an action.
LOOK = (
    "An unsettling live action horror movie still, raking side light, deep shadows, visible detail",
    "A brightly lit commercial product photo on display in a catalogue",
    "A flat cheerful illustration or a surreal collage of disconnected objects",
)

LIGHT = (
    "cold sidelight, ominous empty space",
    "grazing light on the clue, black background",
    "sharp rim light, deep shadows",
    "narrow shaft of light, oppressive darkness",
    "low sidelight, encroaching shadows",
    "harsh sliver of light, surrounding darkness",
)


def enabled(story):
    return story.get("series", "history") == "history" and (
        scene_first.enabled(story) or story.get("editorial_engine") == "causal-v1")


def anchors_for(shot, continuity):
    """Only show referenced props. A container can lose its contents mid-story."""
    anchors = {key: continuity[key] for key in shot["references"]}
    prop = anchors.get("object", "")
    vessel, _, contents = prop.partition(" with ")
    if (vessel.strip() and re.search(r"\b(?:sand|water|liquid|ashes|oil|dust|powder|grains)\b", contents, re.I)
            and re.search(r"\bempty\s+(?:\w+\s+){0,3}" + re.escape(vessel.split()[-1]) + r"\b",
                          shot["action"], re.I)):
        anchors["object"] = vessel
    return anchors


def target_prompts(shots, continuity):
    """Judge the action, visible cast and prop without the recurring set or lighting."""
    targets = []
    for shot in shots:
        anchors = anchors_for(shot, continuity)
        parts = [shot["action"]]
        for role in (*shot.get("visible_cast", ()), "object"):
            if role in anchors and anchors[role].casefold() not in shot["action"].casefold():
                parts.append(anchors[role])
        targets.append(", ".join(parts))
    return targets


def appearance_key(story, shot):
    if not enabled(story) or not shot or "object" not in shot["references"]:
        return None
    if shot.get("visible_cast"):
        return None
    return "__editorial_prop__"


def horror_prompt(prompt, fits, index=0):
    """Reserve tokens for the action first. Never send truncated instructions."""
    base = prompt
    for ending in ("realistic single film still, no text", "realistic horror film still, no text",
                   "single cinematic vertical frame, realistic materials, no text"):
        if base.endswith(", " + ending):
            base = base[:-len(ending)-2]
            break
    variants = [
        f"{base}, photorealistic horror film still, {LIGHT[min(index, 5)]}, no text",
        f"{base}, realistic horror film still, deep shadows, no text",
        f"{base}, realistic horror film still, no text",
        f"{base}, horror film, no text",
    ]
    return next((value for value in variants if fits(value)), prompt)


def shot_prompts(shot, continuity, index, prior, fits):
    """Use the same action, visible evidence and horror direction on every retry."""
    from scripts.reserve_shot_retry import prompts
    anchors = anchors_for(shot, continuity)
    authored = shot["prompt"]
    for name, value in anchors.items():
        if value != continuity[name]:
            authored = authored.replace(continuity[name], value)
    variants = prompts(shot, anchors, authored, fits)
    selected = []
    for value in variants:
        if (shot["action"].casefold() not in value.casefold()
                or not all(v.casefold() in value.casefold() for v in anchors.values())):
            continue
        directed = horror_prompt(value, fits, index)
        if "horror" not in directed.casefold() or not fits(directed):
            continue
        if not selected:
            # Preserve authored focus directions, but only spend remaining tokens
            # on general visual-review hints after the lighting is in place.
            directed = targeted_prompt(shot, prior, fits=fits, base_prompt=directed)
        if directed not in selected:
            selected.append(directed)
    if not selected:
        raise ValueError(f"Shot {index + 1} exceeds actual tokenizer context with action and anchors")
    return selected
