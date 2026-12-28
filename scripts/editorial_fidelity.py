"""Visual cues for causal-v1 drafts; no model downloads or publishing."""
def enabled(story):
    return story.get("editorial_engine") == "causal-v1"

def target_prompts(shots, continuity):
    # Score the action and its stable prop, not ambience or the shared room.
    prop=continuity["object"]
    return [shot["action"] if prop.casefold() in shot["action"].casefold()
            else f'{shot["action"]}, {prop}' for shot in shots]

def appearance_key(story, shot):
    # Full-frame CLIP appearance is only a tie-breaker, not identity proof.
    if not enabled(story) or not shot or "object" not in shot["references"]:
        return None
    if shot.get("visible_cast"):
        return None
    return "__editorial_prop__"
