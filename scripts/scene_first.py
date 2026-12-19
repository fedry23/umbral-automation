"""One spoken opening sentence before the title, exactly once. No external I/O."""
import math
import re

VERSION = "scene-first-v1"


def enabled(story):
    return story.get("editorial_protocol") == VERSION


def split(story):
    """Keep the original storyboard immutable. Only the timed body loses its hook."""
    hook = story.get("hook")
    shots = story.get("storyboard", {}).get("shots")
    if (story.get("series", "history") != "history" or not shots
            or not isinstance(hook, str) or not re.fullmatch(r"[^.!?…\n]{1,68}[.!?]", hook)
            or not 3 <= len(hook.split()) <= 10
            or not story["narration"].startswith(hook + " ")
            or not shots[0]["narration"].startswith(hook + " ")):
        raise ValueError("La apertura necesita la primera frase completa y contexto en el primer plano")
    rest = story["narration"][len(hook)+1:]
    body = [{**shots[0], "narration": shots[0]["narration"][len(hook)+1:]}, *shots[1:]]
    if (" ".join(s["narration"] for s in body) != rest
            or not rest[0].isupper() and rest[0] not in "¿¡«"
            or hook.casefold() in rest.casefold()):
        raise ValueError("El guion tras la apertura está incompleto o repetido")
    return hook, rest, body


def validate(story, marks):
    cold = marks.get("sections", {}).get("cold_open")
    if not enabled(story):
        if cold is not None:
            raise ValueError("Apertura incompatible con el guion")
        return 0
    hook = split(story)[0]
    if not isinstance(cold, dict) or cold.get("text") != hook:
        raise ValueError("Falta la primera frase narrada antes del título")
    values = [cold.get(k) for k in ("start", "speech_start", "voice_end", "end")]
    if not all(type(v) in (float, int) and math.isfinite(v) for v in values):
        raise ValueError("Tiempo de apertura no válido")
    start, onset, voiced, end = values
    if not (start == 0 <= onset <= .35 and onset + .45 <= voiced <= end <= 6
            and end - voiced <= .65):
        raise ValueError("La apertura empieza tarde o tiene una pausa excesiva")
    return end
