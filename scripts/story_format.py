"""Release contract for full-length, branded UMBRAL Historias."""
import math

try:
    from .series_identity import is_archive
    from . import scene_first
    from .opening_hook import validate_opening_hook
except ImportError:
    from series_identity import is_archive
    import scene_first
    from opening_hook import validate_opening_hook

START = "2026-12-07"
MIN_STORY_SECONDS = 35
MIN_WORDS, MAX_WORDS = 140, 170


def full_story_required(story, day):
    return str(day) >= START and not is_archive(story)


def validate_story_length(story):
    count = len(story["narration"].split())
    if not MIN_WORDS <= count <= MAX_WORDS:
        raise ValueError(f"Historia completa: esperadas {MIN_WORDS}–{MAX_WORDS} palabras, hay {count}")


def validate_full_story(story, day, marks, video_duration):
    """Check voiced sections, not just the presence of intro/outro PNGs."""
    if not full_story_required(story, day):
        return
    if story.get("cinematic_render") is not None:
        raise ValueError("Historia abreviada obsoleta; regenerar el relato completo")
    validate_story_length(story)
    validate_opening_hook(story, marks)
    try:
        sections = marks["sections"]
        intro, narrative, outro = (sections[key] for key in ("intro", "story", "outro"))
        values = [video_duration, marks["duration"], marks["intro_end"], marks["outro_start"],
                  *(part[k] for part in (intro, narrative, outro) for k in ("start", "voice_end", "end"))]
        if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
                   for v in values):
            raise ValueError("marcas no numéricas")
        end_intro, start_outro, total = (marks[k] for k in ("intro_end", "outro_start", "duration"))
        lead = scene_first.validate(story, marks)
        if (intro["start"] != lead
                or not math.isclose(intro["end"], end_intro, abs_tol=.02)
                or not math.isclose(narrative["start"], end_intro, abs_tol=.02)
                or not math.isclose(narrative["end"], start_outro, abs_tol=.02)
                or not math.isclose(outro["start"], start_outro, abs_tol=.02)
                or not math.isclose(outro["end"], total, abs_tol=.02)
                or not math.isclose(total, video_duration, abs_tol=.30)
                or end_intro - lead < 1 or total-start_outro < 1
                or narrative["voice_end"] - narrative["start"] < MIN_STORY_SECONDS
                or any(not part["start"] + .60 <= part["voice_end"] <= part["end"]
                       for part in (intro, narrative, outro))):
            raise ValueError("secciones de voz o duración inválidas")
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("Historia sin intro, relato completo y cierre comprobables") from error
