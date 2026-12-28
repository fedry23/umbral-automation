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

def horror_prompt(prompt, fits):
    """Strengthen horror atmosphere without replacing depicted action/anchors.

    Prefer a short style substitution; never truncate or add subjects.
    Leave the authored prompt unchanged if no candidate fits the tokenizer.
    """
    base = next((suffix for suffix in ("realistic single film still, no text", "realistic horror film still, no text") if prompt.endswith(", " + suffix)), None)
    variants = []
    if base is not None:
        variants.extend(prompt[:-len(base)] + suffix for suffix in (
            "photorealistic horror film still, deep shadows, visible focal detail, no text",
            "photorealistic horror film still, deep shadows, no text",
            "realistic horror film still, no text",
        ))
    elif "horror film still" not in prompt.casefold():
        variants.extend((prompt + ", deep readable shadows, realistic horror",
                         prompt + ", realistic horror"))
    return next((value for value in variants if fits(value)), prompt)
