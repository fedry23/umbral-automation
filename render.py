#!/usr/bin/env python3
"""Render local de UMBRAL. No contiene llamadas a redes sociales."""
import datetime as dt
import json
import os
from pathlib import Path
import re
import subprocess
import time
from zoneinfo import ZoneInfo

from scripts.series_identity import caption_heading, is_archive, series_of
from scripts import scene_first

BASE = Path(__file__).resolve().parent
OUT = BASE / 'output'
WIDTH, HEIGHT = 720, 1280
RATE = 24000


def run(*args, **kwargs):
    subprocess.run([str(a) for a in args], check=True, **kwargs)


def subtitle_lines(text):
    from PIL import ImageFont
    font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 34)
    words = text.split()
    if font.getlength(text) <= 480:
        return [text]
    options = [(' '.join(words[:i]), ' '.join(words[i:])) for i in range(1, len(words))]
    if not options:
        raise ValueError('Palabra demasiado larga para el subtítulo')
    lines = min(options, key=lambda pair: max(font.getlength(line) for line in pair))
    if max(font.getlength(line) for line in lines) > 480:
        raise ValueError('Subtítulo demasiado largo')
    return list(lines)


def phrases(text):
    """Unidades cortas que caben en dos líneas, medidas con la fuente real."""
    result = []
    for sentence in re.split(r'(?<=[.!?…;,:])\s+', text.strip()):
        current = []
        for word in sentence.split():
            candidate = ' '.join(current + [word])
            try:
                subtitle_lines(candidate)
                fits = len(current) < 7
            except ValueError:
                fits = False
            if current and not fits:
                result.append(' '.join(current))
                current = []
            current.append(word)
        if current:
            result.append(' '.join(current))
    return result


def generate_voice(text, out):
    from audio_engine import generate_narration
    return generate_narration(text, out, phrases)


OUTRO_PHRASE = 'Has cruzado el umbral. Y ahora... no mires atrás.'


def episode_intro(story):
    number = story.get('episode_number')
    if not isinstance(number, int) or isinstance(number, bool) or number < 1:
        raise ValueError('La historia necesita un episode_number fijo y positivo')
    if story.get('interactive',{}).get('premiere'):
        return story['interactive']['intro']
    if is_archive(story):
        return f"Archivo UMBRAL número {number}: {story['title']}."
    if scene_first.enabled(story):
        return f"Historia {number}. {story['title']}."
    return f"Historia número {number}: {story['title']}."


def generate_branded_voice(story, out):
    from audio_engine import generate_branded_narration
    options = {}
    if 'technical_profile' in story:
        from scripts.technical_learning import parameters_for
        options['story_speed'] = parameters_for(story['technical_profile'])['story_speed']
    text = story['narration']
    if scene_first.enabled(story):
        options['cold_open'], text, _ = scene_first.split(story)
    if story.get('interactive'):
        options['interactive'] = True
    ending = OUTRO_PHRASE
    if story.get('interactive', {}).get('options'):
        ending = "¿Qué harías tú? Vota en la encuesta de este reel. Tú decides cómo sigue."
    if story.get("interactive", {}).get("premiere"):
        ending = story["interactive"]["outro"]
    return generate_branded_narration(
        episode_intro(story), text, ending, out, phrases, **options)


def ass_time(seconds):
    ticks = round(seconds * 100)
    return f'{ticks // 360000}:{ticks // 6000 % 60:02}:{ticks // 100 % 60:02}.{ticks % 100:02}'


def write_subtitles(cues, dest, outline=3, opening=False, upper_ranges=()):
    if type(outline) is not int or outline not in (3, 4):
        raise ValueError('Invalid subtitle outline')
    header = '''[Script Info]
ScriptType: v4.00+
PlayResX: 720
PlayResY: 1280
WrapStyle: 0
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,DejaVu Sans,34,&H00FFFFFF,&H00FFFFFF,&H00101010,&H90000000,1,0,0,0,100,100,0,0,1,3,1,2,85,95,280,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
'''
    header = header.replace(',1,3,1,2,85,95,280,1', f',1,{outline},1,2,85,95,280,1')
    events = []
    for start, end, text in cues:
        # No se permiten comandos ASS procedentes del relato.
        text = text.replace('\\', '').replace('{', '').replace('}', '')
        text = r'\N'.join(subtitle_lines(text))
        if opening and not events:
            # Fixed local ASS markup after sanitising all author text.
            text = r'{\fs40\bord4\shad1}' + text
        if any(lo-.02 <= start and end <= hi+.02 for lo, hi in upper_ranges):
            # Keep the landing, the thread and the dispensing slot visible.
            text = r'{\an8\pos(355,150)}' + text
        events.append(f'Dialogue: 0,{ass_time(start)},{ass_time(end)},Default,,0,0,0,,{text}')
    dest.write_text(header + '\n'.join(events) + '\n', encoding='utf-8')


def scene_image_prompt(scene):
    """Favor a coherent photographic scene rather than surreal artifacts."""
    if not isinstance(scene, str) or not scene.strip():
        raise ValueError("La escena visual no puede estar vacía")
    scene = ' '.join(scene.split())
    if len(scene) > 850:
        raise ValueError("La descripción de escena es demasiado larga")
    # Put the scene first: SD-Turbo's text encoder truncates long prompts.
    # Keep the camera direction short so the actual scene remains visible.
    return (
        scene + " Realistic live-action film photograph, one clear focal "
        "subject, natural anatomy, plausible lighting, coherent architecture, "
        "35mm cinematic horror, no text, no collage."
    )



# Curated object-led shots avoid the recurring SD-Turbo failures with people,
# hands, complex multi-character actions and electrical equipment manipulation.
CURATED_VISUAL_SHOTS = {
    'El turno que faltaba': [
        'Empty Spanish factory at night, one attendance terminal glowing on a desk in a small industrial control room, cold fluorescent lighting, cinematic photographic still, no people, no hands, no text.',
        'A single old industrial metal lathe inside an empty Spanish factory workshop at night, long shadows, straight realistic machinery, cinematic photographic still, no people, no hands, no text.',
        'An empty factory locker room, one metal locker door slightly open, a small vintage time clock beside the exit, grounded photographic suspense, no people, no hands, no text.',
        'Close-up of one security surveillance monitor on a factory office desk showing an empty locker-room corridor, realistic screen reflections, dim surroundings, no people, no hands, no text.',
        'An empty security booth at a Spanish factory gate at night, an old telephone resting beside a rain-streaked window, deserted parking area, cinematic photographic still, no people, no hands, no text.',
        'Close-up of one factory attendance terminal glowing deep red beside an abandoned navy work jacket hanging on a chair, empty dark corridor behind, photographic horror still, no people, no hands, no text.',
    ],
    'El contador inverso': [
        'A small basement electricity meter room in an old Spanish apartment building, a single vintage mechanical electricity meter on a concrete wall, straight-on architectural photograph, no people, no hands, no lettering.',
        'An empty third-floor apartment doorway opening onto a modest Spanish living room, a single pendant lamp above an empty armchair, realistic interior photograph, no people, no hands, no lettering.',
        'Close-up of one old mechanical electricity meter mounted on a concrete wall under a fluorescent light, simple realistic utility-room still life, no people, no hands, no lettering.',
        'An empty armchair in a modest Spanish living room, shattered glass from a fallen ceiling lamp on the floor beside the chair, realistic interior photograph, no people, no hands, no lettering.',
        'An empty second-floor apartment corridor with a wall intercom beside a doorway, a thin stream of water visible through the open doorway, realistic architectural photograph, no people, no hands, no lettering.',
        'An empty basement electricity meter room, several vintage meters on a wall, fine dust drifting from a cracked concrete ceiling, cinematic realistic architectural photograph, no people, no hands, no lettering.',
    ],
}


def visual_shots(story):
    if 'storyboard' in story:
        from scripts.storyboard import validate_storyboard
        return [shot['prompt'] for shot in validate_storyboard(story)]
    curated = CURATED_VISUAL_SHOTS.get(story.get('title'))
    if curated is not None:
        if len(curated) != len(story['scenes']):
            raise ValueError('Las escenas visuales revisadas no coinciden con el relato')
        return curated
    return story['scenes']


def apply_visual_tone(image, tone):
    """Apply a bounded common film grade; not a claim of character continuity."""
    if tone == "original":
        return image
    if tone != "cool-film":
        raise ValueError("Invalid film tone")
    from PIL import Image, ImageEnhance
    image = ImageEnhance.Color(image.convert("RGB")).enhance(0.92)
    lut = [min(255, round(x * factor)) for factor in (0.98, 1.0, 1.035) for x in range(256)]
    return image.point(lut)

def generate_images(story, out, *, model_revision=None):
    if story.get('visual_pack') is not None:
        from scripts.archive_art import load_pinned_images
        return load_pinned_images(story, out)
    from PIL import Image
    import torch
    from diffusers import AutoPipelineForText2Image
    torch.set_num_threads(min(4, os.cpu_count() or 1))
    # The higher-quality backend is opt-in until CPU runtime is measured.
    # Keep the known-working production model as the safe default.
    backend = os.getenv('UMBRAL_IMAGE_BACKEND', 'turbo')
    models = {
        'turbo': 'stabilityai/sd-turbo',
        'sd15': 'stable-diffusion-v1-5/stable-diffusion-v1-5',
    }
    if backend not in models:
        raise ValueError('Modelo de imagen desconocido')
    pipe = AutoPipelineForText2Image.from_pretrained(
        models[backend], torch_dtype=torch.float32,
        **({'revision': model_revision} if model_revision is not None else {}))
    # On CPU, attention slicing serializes work and often makes inference slower.
    # Leave it off unless explicitly requested for a memory-constrained runner.
    if os.getenv('UMBRAL_LOW_MEMORY', '0') == '1':
        pipe.enable_attention_slicing()
    import time
    # Quality-first: keep full portrait resolution and four diffusion steps.
    # Fast profile remains available only for explicit diagnostics.
    profile = os.getenv('UMBRAL_IMAGE_PROFILE', 'quality')
    if profile not in ('fast', 'quality'):
        raise ValueError('Perfil de imágenes desconocido')
    if backend == 'sd15':
        # SD 1.5 uses classifier-free guidance and a non-distilled scheduler.
        # This option is intentionally not enabled in the daily workflow.
        steps, height, width, guidance = 25, 768, 512, 7.0
    else:
        steps, height, width = (1, 640, 384) if profile == 'fast' else (4, 896, 512)
        guidance = 0.0
    print(f'UMBRAL_IMAGE_BACKEND={backend} profile={profile} '
          f'steps={steps} size={width}x{height}', flush=True)
    from image_quality import assess_image
    from scripts.technical_learning import parameters_for
    tone = parameters_for(story["technical_profile"])["visual_tone"] if "technical_profile" in story else "original"
    semantic = os.getenv('UMBRAL_SEMANTIC_RANKING', '0')
    if semantic not in ('0', '1'):
        raise ValueError('Invalid semantic ranking mode')
    from scripts.visual_feedback import load_prior, semantic_targets, targeted_prompt
    authored = None
    if 'storyboard' in story:
        from scripts.storyboard import validate_storyboard
        authored = validate_storyboard(story)
    prior = load_prior() if authored else {}
    strict_semantic = semantic == '1'
    reserve_qa = os.getenv('UMBRAL_FINISHED_RESERVE_QA') == '1'
    if reserve_qa:
        strict_semantic = True
    has_cast = authored and any(len(shot.get("visible_cast", [])) == 1 for shot in authored)
    ranker, role_references = None, {}
    # Compare every authored shot for new stories, including scenes without actors.
    # Preserve the existing strict reserve and the bounded regular fallback.
    rank_all = scene_first.enabled(story) and bool(authored)
    if strict_semantic or has_cast or rank_all:
        if not authored:
            raise ValueError('Semantic experiment requires authored storyboard')
        from scripts.umbral3_semantic import SceneRanker, MODEL, appearance_similarity
        try:
            from huggingface_hub import model_info
            revision = os.getenv('UMBRAL_CLIP_REVISION') or model_info(MODEL, timeout=30).sha
            if not revision or len(revision) != 40:
                raise RuntimeError('Cannot pin semantic model')
            ranker = SceneRanker(semantic_targets(authored, story["storyboard"]["continuity"]), revision)
        except Exception as exc:
            if strict_semantic:
                raise
            print(f'Comparación de personaje no disponible en respaldo ({type(exc).__name__})', flush=True)
    paths, report = [], []
    total_start = time.monotonic()
    max_attempts = int(os.getenv('UMBRAL_IMAGE_ATTEMPTS', '3'))
    if not 1 <= max_attempts <= 5:
        raise ValueError('Número de intentos de imagen fuera de rango')
    recovery_budget = 2  # Keep the existing official/legacy limit.
    if reserve_qa:
        from scripts.reserve_shot_retry import MAX_EXTRA_PER_VIDEO, MAX_EXTRA_PER_SHOT
        from scripts.reserve_shot_retry import needs_retry, failure_summary
        recovery_budget = MAX_EXTRA_PER_VIDEO
    for i, scene in enumerate(visual_shots(story)):
        scene_start = time.monotonic()
        prompt = scene_image_prompt(scene)
        if 'storyboard' in story:
            # Authored prompts already contain camera, action and continuity.
            # Fail instead of silently dropping information at CLIP's limit.
            prompt = scene
            tokens = pipe.tokenizer(prompt, truncation=False).input_ids
            if len(tokens) > pipe.tokenizer.model_max_length:
                raise ValueError(f'Shot {i + 1}: prompt exceeds model token limit')
            prompt = targeted_prompt(authored[i], prior, fits=lambda value: (
                len(pipe.tokenizer(value, truncation=False).input_ids)
                <= pipe.tokenizer.model_max_length))
        best_image, best_score, best_reasons = None, float('-inf'), []
        attempts, candidates, appearances = [], [], []
        cast = authored[i].get('visible_cast', []) if authored else []
        # An image embedding of a group cannot tell which person belongs to a role.
        role = cast[0] if len(cast) == 1 else None
        rank_shot = ranker is not None and (strict_semantic or rank_all or role is not None)
        allow_action_retry = rank_shot and not strict_semantic
        attempt_limit = min(max_attempts, 2) if allow_action_retry or reserve_qa else max_attempts
        max_extra = (MAX_EXTRA_PER_SHOT if reserve_qa else
                     int(allow_action_retry and max_attempts > attempt_limit))
        # Technical fallback previously regenerated a failed shot with the
        # exact same wording. Vary only that shot and preserve the attempt cap.
        technical_retry = bool(authored and not rank_shot and not reserve_qa)
        alternatives = None
        for attempt in range(attempt_limit + max_extra):
            attempt_prompt = prompt
            action_retry = attempt >= attempt_limit
            if alternatives is None and (reserve_qa or (technical_retry and attempt)):
                from scripts.reserve_shot_retry import prompts as recovery_prompts
                alternatives = recovery_prompts(authored[i], story['storyboard']['continuity'], prompt,
                    fits=lambda value: len(pipe.tokenizer(value, truncation=False).input_ids)
                                       <= pipe.tokenizer.model_max_length)
            if reserve_qa:
                if action_retry:
                    if not recovery_budget or not needs_retry(attempts):
                        break
                    recovery_budget -= 1
                # Alternate framing only for this shot; previously selected shots stay fixed.
                if alternatives:
                    attempt_prompt = alternatives[attempt % len(alternatives)]
            elif technical_retry and attempt and alternatives:
                attempt_prompt = alternatives[attempt % len(alternatives)]
            elif action_retry:
                from scripts.umbral3_semantic import choose_candidate
                # A model outage is not evidence that a different seed will help.
                if recovery_budget == 0 or not any(a['semantic_margin'] is not None for a in attempts):
                    break
                try:
                    choose_candidate(attempts)
                except (RuntimeError, ValueError):
                    recovery_budget -= 1
                else:
                    break
                shot = authored[i]
                continuity = story['storyboard']['continuity']
                action_first = ', '.join([
                    shot['action'], *(continuity[key] for key in shot['references']),
                    shot['camera'], 'single cinematic photograph',
                ])
                if len(pipe.tokenizer(action_first, truncation=False).input_ids) <= pipe.tokenizer.model_max_length:
                    attempt_prompt = action_first
            seed = int(story.get('image_seed_base', 7300)) + i + attempt * 1009
            image = pipe(prompt=attempt_prompt, num_inference_steps=steps, guidance_scale=guidance,
                         height=height, width=width,
                         generator=torch.Generator('cpu').manual_seed(seed)).images[0]
            image = apply_visual_tone(image, tone)
            if paths:
                with Image.open(paths[-1]) as prev:
                    score, reasons = assess_image(image, prev)
            else:
                score, reasons = assess_image(image)
            if rank_shot:
                if strict_semantic or rank_all:
                    for previous in paths[:-1]:
                        with Image.open(previous) as prev:
                            _, prior_reasons = assess_image(image, prev)
                        if 'near_duplicate' in prior_reasons and 'near_duplicate' not in reasons:
                            reasons.append('near_duplicate')
                target, margin, appearance = None, None, None
                if not reasons:
                    try:
                        if role is None:
                            target, margin = ranker.score(image, i)
                        else:
                            target, margin, appearance = ranker.measure(image, i)
                    except Exception:
                        if strict_semantic:
                            raise
                        # Preserve the unaided long cut if model inference fails.
                        pass
                try:
                    similarity = appearance_similarity(role_references.get(role), appearance)
                except ValueError:
                    similarity, appearance = None, None
                attempts.append({'seed': seed, 'score': score, 'reasons': reasons,
                                 'semantic_score': target, 'semantic_margin': margin,
                                 'reference_similarity': similarity,
                                 **({'action_retry': True} if action_retry else {})})
                candidates.append(image if not reasons else None)
                appearances.append(appearance)
                continue
            attempts.append({'seed': seed, 'score': score, 'reasons': reasons})
            if not reasons:
                best_image, best_score, best_reasons = image, score, reasons
                break
            if score > best_score:
                best_image, best_score, best_reasons = image, score, reasons
            print(f'Imagen {i + 1}: intento {attempt + 1} rechazado '
                  f'({", ".join(reasons)}); regenerando', flush=True)
        if rank_shot:
            from scripts.umbral3_semantic import choose_candidate
            semantic_match = True
            try:
                selected = choose_candidate(attempts)
            except (RuntimeError, ValueError):
                semantic_match = False
                selected = next((j for j, candidate in enumerate(candidates) if candidate is not None), None)
                if rank_all and selected is not None:
                    # Even a fallback must prefer the closest match, and stay flagged.
                    eligible = (j for j, img in enumerate(candidates) if img is not None)
                    def rank(j):
                        margin = attempts[j].get('semantic_margin')
                        return (margin if margin is not None else float('-inf'), attempts[j]['score'])
                    selected = max(eligible, key=rank)
                if strict_semantic or selected is None:
                    report.append({'scene': i + 1, 'attempts': attempts,
                                   'accepted_score': None, 'selected_candidate': None,
                                   'semantic_revision': revision, 'visual_approved': False,
                                   'failure': 'no_acceptable_semantic_candidate'})
                    (out / 'image_quality_report.json').write_text(
                        json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
                    print(f'Plano {i + 1}: sin candidato visual que supere la comparación semántica', flush=True)
                    if reserve_qa:
                        print('UMBRAL_RESERVE_SHOT_REJECTED=' + json.dumps(
                            {'scene': i + 1, 'attempts': failure_summary(attempts)},
                            ensure_ascii=False), flush=True)
                    raise
            best_image = candidates[selected]
            best_score, best_reasons = attempts[selected]['score'], []
            if semantic_match and role is not None and appearances[selected] is not None:
                # The first matching view stays the reference for that character.
                role_references.setdefault(role, appearances[selected])
        if best_reasons:
            # Do not silently publish an objectively defective frame.
            raise RuntimeError(f'Imagen {i + 1} sin candidato válido tras '
                               f'{max_attempts} intentos: {best_reasons}')
        path = out / f'scene_{i:02}.png'
        best_image.save(path)
        review_required = (rank_all or role is not None) and (not rank_shot or not semantic_match)
        if review_required:
            print(f'Plano {i + 1}: revisar acción y personaje; respaldo solo técnico', flush=True)
        report.append({'scene': i + 1, 'attempts': attempts,
                       'accepted_score': best_score,
                       'prompt_profile': ('review-informed' if authored and prompt != scene else 'original'),
                       **({'visual_review_required': True} if review_required else {}),
                       **({'selected_candidate': selected, 'semantic_revision': revision,
                           'semantic_match': semantic_match, 'visual_approved': False} if rank_shot else {})})
        print(f'Imagen: {i + 1}/{len(story["scenes"])} '
              f'({time.monotonic() - scene_start:.1f}s; '
              f'{len(attempts)} intento(s))', flush=True)
        paths.append(path)
    (out / 'image_quality_report.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'UMBRAL_IMAGE_TOTAL_SECONDS={time.monotonic() - total_start:.1f}', flush=True)
    return paths



def scene_boundaries_from_cues(cues, branding, count):
    """Align scene transitions to narrated story cues, not arbitrary video time."""
    if count < 1:
        raise ValueError('No hay escenas')
    start, end = float(branding['intro_end']), float(branding['outro_start'])
    story_cues = [(float(a), float(b), text) for a, b, text in cues
                  if a >= start - 0.02 and b <= end + 0.02 and text.strip()]
    if not story_cues:
        return [start + (end - start) * i / count for i in range(count + 1)]
    weights = [max(1, len(text.split())) for _, _, text in story_cues]
    total = sum(weights)
    boundaries = [start]
    for index in range(1, count):
        target = total * index / count
        running = 0
        chosen = None
        for (a, b, _), weight in zip(story_cues, weights):
            if running + weight >= target:
                fraction = (target - running) / weight
                chosen = a + (b - a) * fraction
                break
            running += weight
        boundaries.append(max(boundaries[-1] + 0.001, min(end - 0.001, chosen if chosen is not None else end)))
    return boundaries + [end]


def motion_filters(clips, continuity=None):
    """Composite on the 24 fps scene clock, then burn in captions once."""
    import math
    previous = 'pre_motion'
    filters = []
    for index, (source, start, end) in enumerate(clips):
        # A rounded decimal timestamp could skip the first sample, or leave
        # one frame of the underlying still exposed before the cut.
        first, stop = (math.ceil(t*24 - 1e-6) for t in (start, end))
        padding = ''
        if continuity and source in continuity:
            # Sustain the actual set between consecutive angles. Cutting back
            # to a separately generated floor can bring the missing row back.
            lo, hi = (math.ceil(t*24 - 1e-6) for t in continuity[source])
            if not lo <= first < stop <= hi:
                raise ValueError("Acción fuera de los límites del plano")
            padding = f"tpad=start_mode=clone:start={first-lo}:stop_mode=clone:stop={hi-stop},"
            first, stop = lo, hi
        filters.append(f";[{source}:v]fps=24,{padding}setpts=PTS-STARTPTS+{first}[action{index}];"
                       f"[{previous}][action{index}]overlay=eof_action=pass:"
                       f"enable='gte(n,{first})*lt(n,{stop})'[motion{index}]")
        previous = f"motion{index}"
    return ''.join(filters) + f";[{previous}]ass=subtitles.ass[v]"


def encode(out, images, duration, outfile, branding=None, cues=None, music_gain=1.0, zoom_step=0.000055, storyboard=None):
    if type(zoom_step) is not float or zoom_step not in (0.000055, 0.00012):
        raise ValueError('Perfil de cámara no autorizado')
    if type(music_gain) not in (int, float) or music_gain not in (1.0, 0.85):
        raise ValueError('Perfil de mezcla no autorizado')
    if not images:
        raise ValueError('Se necesitan imágenes para renderizar')
    # Rutas relativas controladas; subprocess nunca utiliza shell.
    if branding is None:
        # The small technical fixture can still render an unbranded sample.
        timeline = [(image, duration / len(images)) for image in images]
    else:
        intro_end = float(branding['intro_end'])
        outro_start = float(branding['outro_start'])
        total = float(branding['duration'])
        if abs(total - duration) > 0.04:
            raise ValueError('La voz y las tarjetas no tienen la misma duración')
        if not (1 <= intro_end < outro_start - 10 < duration - 1):
            raise ValueError('Duraciones de intro, historia y outro imposibles')
        intro = out / 'intro_card.png'
        outro = out / 'outro_card.png'
        bounds = (scene_boundaries_from_cues(cues, branding, len(images))
                  if cues else [intro_end + (outro_start - intro_end) * i / len(images)
                                for i in range(len(images) + 1)])
        if storyboard is not None:
            from scripts.storyboard import shot_boundaries
            bounds = shot_boundaries(storyboard, cues, branding)
            if len(bounds) != len(images) + 1:
                raise ValueError('Storyboard/image count mismatch')
        lead = branding.get('sections', {}).get('cold_open', {}).get('end', 0)
        prefix = []
        if lead:
            lead_story = json.loads((out / 'brand_story.json').read_text())
            prefix = [(images[lead_story["cover_scene_index"]], lead)]
        timeline = (prefix + [(intro, intro_end - lead)]
                    + [(img, bounds[i + 1] - bounds[i]) for i, img in enumerate(images)]
                    + [(outro, duration - outro_start)])
    animated_inputs = []
    motion_clips = []
    continuity = {}
    zipper = False
    if branding is not None:
        from scripts.brand_animation import render_brand
        story = json.loads((out / 'brand_story.json').read_text())
        brand_dir = out / 'branding'
        brand_dir.mkdir(exist_ok=True)
        for kind, seconds in [('intro', intro_end-lead), ('outro', duration-outro_start)]:
            clip = render_brand(story, kind, seconds, brand_dir)
            animated_inputs.extend(['-i', str(clip.resolve())])
        arc = story.get('interactive', {})
        if lead and arc.get('id') == 'el-saco' and arc.get('path') == '':
            insert = render_brand(story, 'zipper', lead, brand_dir)
            animated_inputs.extend(['-i', str(insert.resolve())])
            zipper = True
        from scripts import interactive_motion
        effects = interactive_motion.plan(story, storyboard)
        if effects:
            for index, (image, effect) in enumerate(zip(images, effects)):
                clip = interactive_motion.render(image, effect, bounds[index+1]-bounds[index],
                                                 brand_dir / f"action_{index+1:02}.mp4", index+810)
                motion_clips.append((3+len(animated_inputs)//2, bounds[index], bounds[index+1]))
                animated_inputs.extend(['-i', str(clip.resolve())])
            if lead:
                clip = brand_dir / f"action_{story['cover_scene_index']+1:02}.mp4"
                motion_clips.append((3+len(animated_inputs)//2, 0, lead))
                animated_inputs.extend(['-i', str(clip.resolve())])
            (out / 'interactive_motion.json').write_text(json.dumps({
                'version': 'interactive-motion-v1', 'scope': 'layered-effects',
                'shots': [{'action': shot['action'], 'effect': effect, 'start': bounds[i], 'end': bounds[i+1]}
                          for i, (shot, effect) in enumerate(zip(storyboard, effects))]
            }, ensure_ascii=False))
        from scripts import story_motion
        physical = story_motion.find_plan(story, story.get("storyboard", {}).get("shots", storyboard))
        if physical:
            masters = {i: path.name for i, _, path in physical}
            for i, clip, begin, end, _ in story_motion.prepare(story, storyboard, cues, bounds, out, lead=lead):
                source = 3 + len(animated_inputs)//2
                if masters[i] in story_motion.CONTINUOUS_SET:
                    continuity[source] = (bounds[i], bounds[i+1])
                motion_clips.append((source, begin, end))
                animated_inputs.extend(['-i', str(clip.resolve())])
    # ffconcat can restart the filter clock when a 512x896 card interrupts
    # 720x1280 scenes. Decode each distinct input into one fixed RGB format.
    from PIL import Image
    normalized = {}
    lines = []
    for image, seconds in timeline:
        if (image.parent.resolve() != out.resolve() or "'" in image.name
                or seconds <= 0):
            raise ValueError('Tarjeta o escena fuera del directorio de render')
        if image not in normalized:
            with Image.open(image) as picture:
                canonical = (picture.size == (WIDTH,HEIGHT) and picture.mode == "RGB"
                             and picture.format == "PNG")
            if canonical:
                normalized[image] = image
            else:
                fixed = out / f"normalized_{len(normalized):02}.png"
                run('ffmpeg', '-v', 'error', '-y', '-i', image,
                    '-vf', 'scale=720:1280:force_original_aspect_ratio=increase:flags=lanczos,crop=720:1280,setsar=1,format=rgb24',
                    '-frames:v','1','-threads','1', fixed)
                normalized[image] = fixed
        lines.extend([f"file '{normalized[image].name}'", f'duration {seconds:.6f}'])
    lines.append(f"file '{normalized[timeline[-1][0]].name}'")
    (out / 'scenes.txt').write_text('\n'.join(lines) + '\n')
    # Movimiento lento de cámara Ken Burns y ambiente original sintetizado con FFmpeg.
    # Sin bibliotecas de música, material de terceros ni servicios de pago.
    vf = ("[0:v]scale=720:1280:force_original_aspect_ratio=increase,"
          "crop=720:1280,setsar=1,fps=24,"
          + ("zoompan=z='min(zoom+0.000055,1.08)':" if zoom_step == 0.000055 else
             "zoompan=z='min(1+on*0.00012,1.08)':") +
          "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
          "d=1:s=720x1280:fps=24,ass=subtitles.ass[v]")
    if branding is not None:
        vf = vf.replace('ass=subtitles.ass[v]', 'null[base]')
        vf += (f";[3:v]setpts=PTS-STARTPTS+{lead}/TB[intro];"
               f"[4:v]setpts=PTS-STARTPTS+{outro_start}/TB[outro];"
               f"[base][intro]overlay=eof_action=pass:enable='gte(t,{lead})*lt(t,{intro_end})'[opened];"
               f"[opened][outro]overlay=eof_action=pass:enable='gte(t,{outro_start})',"
               "ass=subtitles.ass[v]")
    if zipper:
        vf = vf.replace("ass=subtitles.ass[v]", "null[story]")
        vf += (f";[story][5:v]overlay=eof_action=pass:enable='lt(t,{lead})',"
               "ass=subtitles.ass[v]")
    if motion_clips:
        vf = vf.replace("ass=subtitles.ass[v]", "null[pre_motion]")
        vf += motion_filters(motion_clips, continuity)
    af = (f"[1:a]volume=1[voice];[2:a]volume={music_gain:g}[music];"
          "[voice][music]amix=inputs=2:duration=first:normalize=0,"
          "alimiter=limit=0.92[mixed]")
    run('ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-f', 'concat',
        '-safe', '1', '-i', 'scenes.txt', '-i', 'voice.wav',
        '-i', 'music.wav', *animated_inputs,
        '-filter_complex', vf + ';' + af,
        '-map', '[v]', '-map', '[mixed]', '-t', f'{duration:.6f}',
        '-c:v', 'libx264', '-threads', '2', '-preset', os.getenv('UMBRAL_ENCODE_PRESET', 'superfast'), '-crf', '22',
        '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '128k', '-ar', '48000',
        '-movflags', '+faststart', outfile.name, cwd=out)
    validate_video(outfile, duration)


def validate_video(path, expected):
    info = json.loads(subprocess.check_output([
        'ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', str(path)]))
    video = next(s for s in info['streams'] if s['codec_type'] == 'video')
    audio = next(s for s in info['streams'] if s['codec_type'] == 'audio')
    from scripts.track_length import require_tracks
    require_tracks(video, audio, expected)
    assert (video['width'], video['height']) == (WIDTH, HEIGHT)
    assert video['codec_name'] == 'h264' and audio['codec_name'] == 'aac'
    assert audio.get('sample_rate') == '48000', 'Audio AAC debe salir a 48 kHz para Meta'
    assert audio.get('channels') in (1, 2), 'Meta solo admite 1-2 canales'
    assert video.get('pix_fmt') == 'yuv420p', 'Video debe ser 4:2:0'
    fps_num, fps_den = map(int, video['avg_frame_rate'].split('/'))
    assert fps_den and 23 <= fps_num / fps_den <= 60, 'FPS fuera de rango para Meta'
    assert abs(float(info['format']['duration']) - expected) < 0.3
    run('ffmpeg', '-v', 'error', '-i', path, '-f', 'null', '-')


def load_stories():
    stories = json.loads((BASE / 'stories.json').read_text(encoding='utf-8'))
    if not stories:
        raise ValueError('No hay relatos')
    seen_numbers = set()
    seen_dates = set()
    for story in stories:
        if not isinstance(story.get('narration'), str) or not story['narration'].strip():
            raise ValueError('Narración vacía o inválida: ' + str(story.get('title')))
        if ' '.join(story['narration'].split()) != story['narration']:
            raise ValueError('La narración contiene saltos o espacios no normalizados: ' + str(story.get('title')))
        if not isinstance(story.get('scenes'), list) or not all(isinstance(s, str) and s.strip() for s in story['scenes']):
            raise ValueError('Escenas vacías o inválidas: ' + str(story.get('title')))
        if not 140 <= len(story['narration'].split()) <= 170:
            raise ValueError(f"Longitud incorrecta: {story['title']}")
        if not 3 <= len(story['scenes']) <= 8:
            raise ValueError('Se requieren de tres a ocho escenas')
        episode = story.get('episode_number')
        if episode is not None:
            if not isinstance(episode, int) or isinstance(episode, bool) or episode < 1 or episode in seen_numbers:
                raise ValueError('Número de episodio ausente o repetido: ' + str(episode))
            seen_numbers.add(episode)
        if story.get('publish_date'):
            day = story['publish_date']
            if day in seen_dates:
                raise ValueError('Dos historias diarias con la misma fecha ' + day)
            seen_dates.add(day)
            if (episode is None and os.getenv('UMBRAL_DYNAMIC_EPISODES') != '1') or len(story['scenes']) != 6:
                raise ValueError('Un episodio diario necesita número fijo y seis escenas')
        if story.get('test_date') and story.get('publish_date'):
            raise ValueError('Un episodio de prueba no debe ocupar una fecha diaria')
    return stories


def evening_can_anticipate_morning(day, now):
    from scripts.publication_reliability import morning_generation
    current_day, still_open = morning_generation(now=now, root=BASE)
    return day.isoformat() > current_day or (day.isoformat() == current_day and still_open)


def render():
    now = dt.datetime.now(ZoneInfo('Europe/Madrid'))
    date = dt.date.fromisoformat(os.getenv('UMBRAL_DATE', now.date().isoformat()))
    morning = os.getenv('UMBRAL_SLOT') == '09'
    stories = load_stories()
    if morning:
        morning_file = BASE / 'stories_morning.json'
        stories = json.loads(morning_file.read_text(encoding='utf-8'))
        if not isinstance(stories, list):
            raise ValueError('Archivo de historias matinales inválido')
    daily = next((s for s in stories if s.get('publish_date') == date.isoformat()), None)
    test_title = os.getenv('UMBRAL_STORY_TITLE', '')
    replacement_file = os.getenv('UMBRAL_REPLACEMENT_STORY_FILE', '')
    if replacement_file:
        if replacement_file != 'stories/replacement_latest_2026-11-17.json' or test_title:
            raise ValueError('Ruta de sustitución no autorizada')
        story = json.loads((BASE / replacement_file).read_text(encoding='utf-8'))
        story = {**story, 'episode_number': 8}
        if story.get('publish_date') or len(story.get('scenes', [])) != 6 or not 140 <= len(story.get('narration','').split()) <= 170:
            raise ValueError('Relato de sustitución inválido')
    elif test_title:
        # Test autorizado de una sola vez; no puede reemplazar el Reel diario.
        authorized_tests = {
            'cinematic-episode-6': ('La luz del rellano', 6),
            'cinematic-episode-7': ('El maniquí del escaparate', 7),
        }
        expected = authorized_tests.get(os.getenv('UMBRAL_TEST_MODE'))
        if expected is None or test_title != expected[0]:
            raise ValueError('Selección de relato de prueba no autorizada')
        test_story = next((s for s in stories if s['title'] == test_title), None)
        if test_story is None or test_story.get('episode_number') != expected[1]:
            raise ValueError('Relato de prueba no disponible o fecha incorrecta')
        # A test gets a dated output ONLY in the artifact, not in the production queue.
        story = {**test_story, 'publish_date': date.isoformat()}
    else:
        if os.getenv('UMBRAL_REQUIRE_DATED_STORY') == '1' and daily is None:
            raise ValueError('Falta un relato original fechado para ' + date.isoformat())
        story = daily if daily is not None else stories[(date - dt.date(2026, 11, 15)).days % len(stories)]
    active_profile = None
    if (os.getenv('UMBRAL_DYNAMIC_EPISODES') == '1' and daily is not None
            and not test_title and not replacement_file):
        from scripts.episode_state import planned_episode
        story = {**story, 'episode_number': planned_episode(
            date.isoformat(), '09' if morning else '21', BASE,
            anticipate_morning=(os.getenv('UMBRAL_ANTICIPATE_MORNING') == '1'
                               and evening_can_anticipate_morning(date, now)),
            series=series_of(story))}
        from scripts.technical_learning import load_profile
        active_profile = load_profile(date.isoformat(), '09' if morning else '21', BASE)
        story['technical_profile'] = active_profile
    return render_story_media(story, OUT, date,
                              f'umbral_{date:%Y%m%d}{"_09" if morning else ""}.mp4',
                              active_profile=active_profile)


def render_story_media(story, out, date, filename, *, active_profile=None, reserve_store=None, reserve_slot=None, prepared_images=None):
    """Render media only; never publish or select a production episode."""
    if not isinstance(filename, str) or Path(filename).name != filename or not filename.endswith('.mp4'):
        raise ValueError('Invalid output filename')
    if 'episode_number' not in story:
        raise ValueError('La historia seleccionada no tiene número de episodio fijo')
    # Explicit dated editorial cuts only; never change the publishing clock or episode.
    if active_profile is not None and story.get('publish_date') == str(date) and reserve_store is None and prepared_images is None:
        try:
            from scripts.cinematic5 import scheduled_variant, render_scheduled
            from scripts.technical_learning import parameters_for
            slot = '09' if filename.endswith('_09.mp4') else '21'
            variant = scheduled_variant(story, str(date), slot)
            if variant is not None:
                return render_scheduled(story, variant, out, date, filename,
                                        music_gain=parameters_for(active_profile)['music_gain'])
        except Exception as exc:
            # The reserve requires the exact short; rendering a long backup here
            # wastes CPU and will never satisfy its short-format manifest.
            if os.getenv('UMBRAL_FINISHED_RESERVE_QA') == '1':
                raise
            # No partial experimental artifact is published. Preserve the existing daily route.
            print(f'::warning::Cinematic 5 fallback to original format ({type(exc).__name__})', flush=True)
    storyboard = None
    if 'storyboard' in story:
        from scripts.storyboard import validate_storyboard
        storyboard = validate_storyboard(story)
        if scene_first.enabled(story):
            storyboard = scene_first.split(story)[2]
    out.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    cues, duration = generate_branded_voice(story, out)
    marks_path = out / 'branding_timing.json'
    timing = json.loads(marks_path.read_text(encoding='utf-8'))
    from scripts.opening_hook import hook_marker
    marker = hook_marker(story)
    if marker:
        timing['opening_hook'] = marker
        marks_path.write_text(json.dumps(timing, ensure_ascii=False), encoding='utf-8')
    from scripts.story_format import validate_full_story
    if story.get('publish_date') == str(date):
        validate_full_story(story, date, timing, duration)
    from music_engine import generate_ambient_score
    from scripts import story_motion
    interactive_sound = story.get('interactive', {}).get('id') == 'el-saco' and bool(story['interactive'].get('path'))
    inserts = story_motion.identities(story)
    audible_dread = interactive_sound or bool(inserts)
    generate_ambient_score(duration, cues, out, seed=7300 + date.toordinal() % 10000,
                           interactive=audible_dread)
    voiced = time.monotonic()
    from scripts.technical_learning import parameters_for, DEFAULT_PARAMETERS
    params = parameters_for(active_profile) if active_profile is not None else DEFAULT_PARAMETERS
    subtitles = list(cues)
    if scene_first.enabled(story):
        # The complete opening is readable even when the phone is muted.
        lead = timing['sections']['cold_open']['end']
        opening = [t for a, b, t in cues if b <= lead]
        if ' '.join(opening) != story['hook']:
            raise ValueError("La voz de apertura no corresponde al guion")
        try:
            subtitle_lines(story['hook'])
        except ValueError:
            # Longer sentences use the original voice-aligned chunks, also from frame zero.
            subtitles[0] = (0, cues[0][1], cues[0][2])
        else:
            subtitles = [(0, lead, story['hook']), *cues[len(opening):]]
    upper_ranges = []
    if storyboard is not None:
        from scripts.storyboard import shot_boundaries
        bounds = shot_boundaries(storyboard, cues, timing)
        upper_ranges = [(bounds[x["shot"]-1], bounds[x["shot"]]) for x in inserts
                        if x["clip"] in story_motion.UPPER_CAPTIONS]
        from scripts.archive_sound import add_archive_foley
        add_archive_foley(story, bounds, out)
        (out / 'shot_timeline.json').write_text(json.dumps([
            {'shot': i + 1, 'start': bounds[i], 'end': bounds[i + 1],
             'narration': shot['narration']}
            for i, shot in enumerate(storyboard)
        ], ensure_ascii=False, indent=2), encoding='utf-8')
    write_subtitles(subtitles, out / 'subtitles.ass', outline=params['subtitle_outline'],
                    opening=scene_first.enabled(story), upper_ranges=upper_ranges)
    if prepared_images is not None:
        if reserve_store is not None or reserve_slot not in ('09', '21'):
            raise ValueError("Prepared scenes need an exclusive trusted civil slot")
        from scripts.umbral3_reserve import validated_prepared_images
        images = validated_prepared_images(prepared_images, story, date.isoformat(),
                                           reserve_slot, out)
        (out / 'reserve_status.json').write_text(json.dumps({
            'status': 'private_candidate_scenes_reused',
            'story_sha256': prepared_images['story_sha256'],
            'visual_approved': prepared_images['visual_approved'],
        }), encoding='utf-8')
    elif story.get('interactive', {}).get('premiere'):
        from scripts.premiere_render import film_frames
        images = film_frames(story, out)
    elif reserve_store is None:
        images = generate_images(story, out)
    else:
        from scripts.umbral3_prepare import visual_recipe
        from scripts.umbral3_storage import get_or_prepare
        recipe = visual_recipe()
        if recipe['clip_revision']:
            os.environ['UMBRAL_CLIP_REVISION'] = recipe['clip_revision']
        images, reserve_status = get_or_prepare(
            reserve_store, story, date.isoformat(), reserve_slot, recipe, out,
            lambda s, folder: generate_images(s, folder, model_revision=recipe['revision']))
        (out / 'reserve_status.json').write_text(json.dumps({
            'status': reserve_status, 'visual_approved': False
        }), encoding='utf-8')
    # Lightweight visual QA: a single contact sheet makes it easy to inspect
    # all six generated scenes without downloading large intermediate PNGs.
    from PIL import Image, ImageOps, ImageDraw
    thumb_w, thumb_h, gap = 192, 320, 12
    sheet = Image.new('RGB', (3 * thumb_w + 4 * gap, 2 * thumb_h + 3 * gap), '#111111')
    for idx, scene_path in enumerate(images[:6]):
        with Image.open(scene_path) as src:
            tile = ImageOps.fit(src.convert('RGB'), (thumb_w, thumb_h))
        x = gap + (idx % 3) * (thumb_w + gap)
        y = gap + (idx // 3) * (thumb_h + gap)
        sheet.paste(tile, (x, y))
    sheet.save(out / 'scene_contact_sheet.jpg', quality=85, optimize=True)
    # Cover is a distinct downloadable JPEG. Brand cards are original
    # graphics; they NEVER reuse any generated story scene.
    from scripts.thumbnail import make_thumbnail
    from scripts.brand_cards import make_brand_cards
    make_thumbnail(story, images, out / 'cover.jpg')
    make_brand_cards(story, out)
    (out / 'brand_story.json').write_text(json.dumps(story, ensure_ascii=False))
    illustrated = time.monotonic()
    outfile = out / filename
    shot_options = {'storyboard': storyboard} if storyboard is not None else {}
    if active_profile is None:
        encode(out, images, duration, outfile, branding=timing, cues=cues, **shot_options)
    else:
        encode(out, images, duration, outfile, branding=timing, cues=cues,
               music_gain=params['music_gain'], zoom_step=params['zoom_step'], **shot_options)
    story_motion.seal(story, out, outfile)
    timings = {'voice_seconds': voiced - started, 'images_seconds': illustrated - voiced,
               'encoding_seconds': time.monotonic() - illustrated,
               'total_seconds': time.monotonic() - started}
    (out / 'timings.json').write_text(json.dumps(timings, indent=2))
    print(json.dumps(timings), flush=True)
    (out / 'story_used.json').write_text(json.dumps({'date': str(date), **story}, ensure_ascii=False, indent=2))
    (out / 'caption.txt').write_text(
        caption_heading(story) + "\n"
        + story['caption'] + '\n',
        encoding='utf-8')
    print(f'Vídeo verificado: {outfile} ({duration:.2f}s)')
    return outfile


if __name__ == '__main__':
    render()
