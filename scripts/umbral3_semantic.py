"""Experimental scene discrimination, not a substitute for visual review."""
import math

MODEL = "openai/clip-vit-base-patch32"

def choose_candidate(candidates):
    """Select the valid candidate with strongest target-vs-other-shot margin.
    Require a positive relative margin; no calibrated absolute threshold or
    claims about anatomy or identity continuity.
    """
    valid = []
    for i, c in enumerate(candidates):
        if c["reasons"]:
            continue
        score, margin, technical = c["semantic_score"], c["semantic_margin"], c["score"]
        if score is None and margin is None:
            continue
        if not all(isinstance(x, (int, float)) and math.isfinite(x) for x in (score, margin, technical)):
            raise ValueError("Non-finite semantic result")
        # Being the best of several wrong images is not evidence of alignment.
        # A non-positive margin means another authored shot matches at least as well.
        if margin <= 0:
            continue
        valid.append(((margin, score, technical, -i), i))
    if not valid:
        raise RuntimeError("No technically valid candidate with positive target-shot margin")
    best = max(valid)
    # Appearance is a tie-breaker, never a way to rescue the wrong shot.
    near = [(key, i) for key, i in valid if key[0] >= best[0][0] - 0.75
            and isinstance(candidates[i].get("reference_similarity"), (int, float))
            and math.isfinite(candidates[i]["reference_similarity"])]
    if not near:
        return best[1]
    return max(near, key=lambda entry: (candidates[entry[1]]["reference_similarity"], entry[0]))[1]


def appearance_similarity(reference, candidate):
    """Cosine similarity of normalized visual features, not face recognition."""
    if reference is None or candidate is None:
        return None
    if len(reference) != len(candidate) or not reference:
        raise ValueError("Invalid appearance vector")
    dot = sum(a*b for a,b in zip(reference,candidate))
    denom = math.sqrt(sum(a*a for a in reference)*sum(b*b for b in candidate))
    if not denom or not math.isfinite(dot) or not math.isfinite(denom):
        raise ValueError("Invalid appearance vector")
    return max(-1.0, min(1.0, dot / denom))


class SceneRanker:
    def __init__(self, prompts, revision):
        import torch
        from transformers import CLIPModel, CLIPProcessor
        self.torch = torch
        self.processor = CLIPProcessor.from_pretrained(MODEL, revision=revision)
        self.model = CLIPModel.from_pretrained(MODEL, revision=revision).eval()
        self.prompts = list(prompts)
        if len(self.prompts) < 2:
            raise ValueError("Semantic ranking needs competing scenes")
        tokens = self.processor.tokenizer(self.prompts, padding=True, truncation=False, return_tensors="pt")
        if tokens["input_ids"].shape[1] > self.model.config.text_config.max_position_embeddings:
            raise ValueError("Semantic prompt exceeds token limit")
        self.tokens = tokens

    def score(self, image, index):
        target, margin, _ = self.measure(image, index)
        return target, margin

    def measure(self, image, index):
        # Letterbox so the portrait composition is not silently center-cropped.
        from PIL import ImageOps
        square = ImageOps.pad(image.convert("RGB"), (224, 224), color=(127, 127, 127))
        inputs = self.processor(images=square, return_tensors="pt")
        with self.torch.inference_mode():
            output = self.model(**self.tokens, **inputs)
            logits = output.logits_per_image[0].tolist()
            appearance = output.image_embeds[0].tolist()
        target = float(logits[index])
        competitors = [float(v) for i, v in enumerate(logits) if i != index]
        if not all(math.isfinite(v) for v in [target, *competitors]):
            raise ValueError("Non-finite CLIP logits")
        return target, target - max(competitors), appearance
