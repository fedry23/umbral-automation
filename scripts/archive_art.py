"""Use pinned illustrations only in the exact episode and series they belong to."""
import hashlib
import io
import json
from pathlib import Path

from scripts.series_identity import is_archive

ROOT = Path(__file__).resolve().parents[1]
PACKS = {
    "silbido-rayo": ("orbit", "storm", "field", "receiver", "satellite", "spectrogram"),
    "three-sounds": ("forest", "red-fox", "dune", "sand-grains", "hydrophone", "iceberg"),
    "cave-lights": ("cavern", "ceiling", "larva", "silk-lines", "trapped-gnat", "trap-reveal"),
}
HISTORIA_PACKS = {
    "butaca-diecisiete": ("seat", "cushion", "screen", "projection", "switch", "impressions"),
    "escalera-aljibe": ("hatch", "chalk", "water", "climb", "push", "kitchen"),
}


def load_pinned_images(story, out):
    pack = story.get("visual_pack")
    if pack is None:
        return None
    archive = is_archive(story)
    approved = PACKS if archive else HISTORIA_PACKS
    if not isinstance(pack, str) or pack not in approved:
        raise ValueError("Invalid visual pack for the episode series")
    from PIL import Image
    out = Path(out)
    root = ROOT / ("archive/assets" if archive else "cinematic5/assets") / pack
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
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
                        "source_sha256": files[i]["sha256"], "reasons": []})
    (out / "image_quality_report.json").write_text(json.dumps(reports, indent=2))
    return paths
