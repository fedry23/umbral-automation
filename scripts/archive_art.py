"""Use pinned illustrations only in the exact episode and series they belong to."""
import hashlib
import io
import json
from pathlib import Path

from scripts.series_identity import is_archive

ROOT = Path(__file__).resolve().parents[1]
PACKS = {
    "three-sounds": ("forest", "red-fox", "dune", "sand-grains", "hydrophone", "iceberg"),
    "cave-lights": ("cavern", "ceiling", "larva", "silk-lines", "trapped-gnat", "trap-reveal"),
}
HISTORIA_PACKS = {
    "butaca-diecisiete": ("seat", "cushion", "screen", "projection", "switch", "impressions"),
    "escalera-aljibe": ("hatch", "chalk", "water", "climb", "push", "kitchen"),
}
STORY_SEQUENCES = frozenset({
    "esponja-seca", "pendulo-escaparate", "nudo-titiritero", "plomada-laton",
    "separador-hierro", "palanca-compuerta", "cuna-roble", "rejilla-inspeccion",
    "cajon-muestras", "rodillo-cinta",
    "jose-cuna-roble", "jose-rejilla-inspeccion",
})
FRAME_NAMES = tuple(f"{i:02}" for i in range(1, 7))


def sequence_digest(story):
    """Bind the spoken lines, shot order and cues. A late episode number is immaterial."""
    from scripts.storyboard import validate_storyboard
    shots = validate_storyboard(story)
    if story["scenes"] != [s["prompt"] for s in shots]:
        raise ValueError("Shot list differs from storyboard")
    keys = ("title", "format", "publish_date", "storyboard", "cover_scene_index", "visual_pack")
    payload = json.dumps({k: story.get(k) for k in keys}, ensure_ascii=False,
                         sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode()).hexdigest()


def _sequence_files(manifest, story):
    variant = "short" if story.get("format") == "cinematic-5" else "full"
    if (manifest.get("version") != 2 or manifest.get("title") != story.get("title")
            or manifest["scripts"][variant] != sequence_digest(story)):
        raise ValueError("Illustrations belong to another script or shot sequence")
    # The internal short can omit shots. Never zip four beats to the first four stills.
    files = manifest["assets"]
    if (tuple(item.get("file") for item in files) != tuple(n + ".jpg" for n in FRAME_NAMES)
            or len({item["sha256"] for item in files}) != len(files)
            or len({item["action"] for item in files}) != len(files)):
        raise ValueError("Invalid or repeated sequence asset")
    ordered = [item["action"] for item in files]
    actions = [s["action"] for s in story["storyboard"]["shots"]]
    subset = [item for item in files if item["action"] in actions]
    if ((variant == "full" and actions != ordered)
            or actions != [item["action"] for item in subset]):
        raise ValueError("Shot actions differ from the bound images")
    return subset


def pinned_assets(story, project):
    """Check order, script and original bytes even in preflight before Pillow is installed."""
    pack = story.get("visual_pack")
    if pack is None:
        return None
    archive = is_archive(story)
    approved = PACKS if archive else HISTORIA_PACKS
    if not isinstance(pack, str) or (pack not in approved and (archive or pack not in STORY_SEQUENCES)):
        raise ValueError("Invalid visual pack for the episode series")
    root = Path(project) / ("archive/assets" if archive else "cinematic5/assets") / pack
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    if pack in STORY_SEQUENCES:
        files = _sequence_files(manifest, story)
    else:
        if (manifest.get("version") != 1 or manifest.get("title") != story.get("title")
                or manifest.get("scenes") != story.get("scenes")):
            raise ValueError("Archivo illustrations are not bound to this exact title and shot list")
        files = manifest["assets"]
        if tuple(item.get("file") for item in files) != tuple(n + ".jpg" for n in approved[pack]):
            raise ValueError("Archivo illustrations out of sequence")
    verified = []
    for item in files:
        p = root / item["file"]
        if p.is_symlink() or not p.is_file() or not 1 <= p.stat().st_size <= 600_000:
            raise ValueError("Missing or invalid Archivo illustration")
        raw = p.read_bytes()
        if hashlib.sha256(raw).hexdigest() != item["sha256"]:
            raise ValueError("Archivo illustration digest mismatch")
        verified.append((item, raw))
    return verified


def load_pinned_images(story, out):
    assets = pinned_assets(story, ROOT)
    if assets is None:
        return None
    from PIL import Image
    out = Path(out)
    verified = []
    for item, raw in assets:
        with Image.open(io.BytesIO(raw)) as im:
            if im.format != "JPEG" or im.size != (576, 1024):
                raise ValueError("Archivo illustration must be portrait JPEG")
            verified.append(im.convert("RGB"))
    paths, reports = [], []
    for i, image in enumerate(verified):
        path = out / f"scene_{i:02}.png"
        image.save(path)
        paths.append(path)
        reports.append({"scene": i + 1, "selected_candidate": 0,
                        "source": "pinned_original_illustration",
                        "source_sha256": assets[i][0]["sha256"], "reasons": []})
    (out / "image_quality_report.json").write_text(json.dumps(reports, indent=2))
    return paths
