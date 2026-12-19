"""Format verified copy only at the API boundary. Staged numbering stays intact."""
import re
import unicodedata

TAG = re.compile(r"(?<!\S)#(\w+)")
LEGACY_TAGS = "#UmbralTerror #RelatosDeTerror"


def caption_parts(body):
    body = unicodedata.normalize("NFC", body.strip())
    tags = {}
    for match in TAG.finditer(body):
        name = match[1]
        tags.setdefault(name.casefold(), "#" + name)
    paragraphs = [line.strip() for line in TAG.sub("", body).splitlines() if line.strip()]
    return paragraphs, list(tags.values())


def validate_copy(story):
    caption = story["caption"]
    paragraphs, tags = caption_parts(caption)
    if (not paragraphs or len(paragraphs[0]) > 155 or "¿" not in caption
            or caption.count("¿") != 1 or caption.count("?") != 1
            or not 3 <= len(tags) <= 5 or len(TAG.findall(caption)) != len(tags)
            or len(caption) > 900 or "UMBRAL ·" in caption
            or re.search(r"[.!?]\s+[a-záéíóúñ]", story["narration"])):
        raise ValueError("Revisar el inicio, las mayúsculas, la pregunta y las etiquetas")


def public_copy(text, heading, body):
    # Reject unexpected additions. An earlier generator appended two fixed tags.
    expected = heading + "\n" + body.strip()
    if text.strip() not in (expected, expected + "\n" + LEGACY_TAGS):
        raise ValueError("El texto preparado no coincide con la versión editorial")
    paragraphs, tags = caption_parts(body)
    if not paragraphs:
        raise ValueError("Falta el texto del episodio")
    for tag in ("#UmbralTerror", "#RelatosDeTerror", "#Terror"):
        if len(tags) >= 3:
            break
        if tag.casefold() not in {t.casefold() for t in tags}:
            tags.append(tag)
    return "\n\n".join([*paragraphs, heading, " ".join(tags[:5])])
