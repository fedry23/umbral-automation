"""Exact audiovisual rejections, not a global manual approval gate."""
import datetime as dt
import hashlib
import json
from pathlib import Path
import re

REGISTRY = Path(__file__).resolve().parents[1] / "ops" / "visual-holds.json"


class VisualHoldError(ValueError):
    """The specific MP4 bytes were explicitly rejected during review."""


def held_hashes(day, slot):
    """Read trusted main's versioned ledger; never derive holds from artifacts."""
    ledger = json.loads(REGISTRY.read_text(encoding="utf-8"))
    if ledger.get("version") != 1 or not isinstance(ledger.get("holds"), list):
        raise ValueError("Registro de rechazo audiovisual inválido")
    seen = set()
    hashes = set()
    for entry in ledger["holds"]:
        date, part, digest = entry["date"], entry["slot"], entry["sha256"]
        if (dt.date.fromisoformat(date).isoformat() != date or part not in ("09", "21")
                or not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest)
                or not isinstance(entry.get("reason"), str) or not entry["reason"].strip()):
            raise ValueError("Identidad de rechazo audiovisual inválida")
        key = (date, part, digest)
        if key in seen:
            raise ValueError("Rechazo audiovisual duplicado")
        seen.add(key)
        if (date, part) == (day, slot):
            hashes.add(digest)
    return hashes


def require_sha(day, slot, digest):
    if digest in held_hashes(day, slot):
        raise VisualHoldError(f"MP4 rechazado en revisión visual: {day} {slot} {digest}")


def require_bytes(day, slot, data):
    require_sha(day, slot, hashlib.sha256(data).hexdigest())


def require_file(day, slot, file):
    # No hashing overhead for the usual dates without explicit rejections.
    hashes = held_hashes(day, slot)
    if hashes:
        with file.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if digest in hashes:
            raise VisualHoldError(f"MP4 rechazado en revisión visual: {day} {slot} {digest}")
