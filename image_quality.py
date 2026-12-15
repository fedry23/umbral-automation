"""Fast, dependency-light image QA for UMBRAL.

Detects objective rendering defects, not semantic mistakes or bad anatomy.
"""
import numpy as np
from PIL import Image, ImageOps


def split_panel(image):
    """Catch narrow white dividers crossing a second panel edge, not bright skies."""
    if min(image.size) < 256:
        return False
    gray = np.asarray(image.convert("L"))
    h, w = gray.shape
    # Require an almost continuous, high-contrast white seam inside the frame.
    for y in np.flatnonzero((gray >= 232).mean(axis=1) > .95):
        if not h // 10 < y < h * .9:
            continue
        if max(gray[y - 10].mean(), gray[y + 10].mean()) > 195:
            continue
        # A montage may have a vertical divider only above the horizontal one.
        for region in (gray[:y-10], gray[y+10:]):
            if len(region) < h * .3:
                continue
            inner = region[:, w // 5: -w // 5]
            light = (inner >= 208).mean(axis=0)
            for x in np.flatnonzero(light > .44):
                if 10 <= x < len(light)-10 and max(light[x-10], light[x+10]) < light[x] - .23:
                    return True
    return False


def assess_image(image, previous=None):
    """Return (score, reasons). Higher score is better; hard failures are flagged."""
    rgb = ImageOps.exif_transpose(image).convert('RGB').resize((128, 192))
    pixels = np.asarray(rgb, dtype=np.float32)
    gray = pixels.mean(axis=2)
    contrast = float(gray.std())
    saturation = float((pixels.max(axis=2) - pixels.min(axis=2)).mean())
    detail = float(np.abs(np.diff(gray, axis=0)).mean() +
                   np.abs(np.diff(gray, axis=1)).mean())
    mean = float(gray.mean())
    reasons = []
    if split_panel(image):
        reasons.append("split_panel")
    # Low-key lighting is intentional in horror; reject only near-flat frames.
    if contrast < 2 and detail < 1:
        reasons.append('low_contrast')
    if detail < 0.8 and contrast < 8:
        reasons.append('blur_or_flat')
    if mean < 3 or mean > 252:
        reasons.append('exposure')
    if saturation < 1 and contrast < 7:
        reasons.append('near_monochrome_flat')
    similarity = 0.0
    if previous is not None:
        prev = np.asarray(ImageOps.exif_transpose(previous).convert('RGB').resize((128, 192)), dtype=np.float32)
        similarity = float(np.abs(pixels - prev).mean())
        if similarity < 5:
            reasons.append('near_duplicate')
    score = min(contrast, 60) * .5 + min(detail, 30) + min(saturation, 45) * .1
    if previous is not None:
        score += min(similarity, 30) * .3
    score -= len(reasons) * 30
    return round(score, 2), reasons
