"""One authorized release separate from both daily episodes. No network access."""
from datetime import datetime
import hashlib
import json
from pathlib import Path
from zoneinfo import ZoneInfo

KEY = "estreno-el-saco-1"
MARKER = "🩸 UMBRAL · EL SACO DE DORMIR · PARTE 1/3"
DAY = "2026-12-20"
TZ = ZoneInfo("Europe/Madrid")
ROLES = dict(cold_open="natural", intro="grave", story="natural", outro="natural")


def in_window(day, now):
    return day == DAY and (datetime(2026,12,20,23,0,tzinfo=TZ) <= now <
                           datetime(2026,12,21,5,0,tzinfo=TZ))


def script(root=Path(".")):
    row = json.loads((root / "interactive/estreno.json").read_text(encoding="utf-8"))["story"]
    arc = row["interactive"]
    if (row["title"] != "El saco de dormir" or row["episode_number"] != 1
            or arc["id"] != "el-saco" or not arc["premiere"] or arc["path"] != ""
            or arc["options"] != ["A · Gritar pidiendo ayuda", "B · Cortar el saco"]):
        raise ValueError("El estreno no coincide con la historia autorizada")
    return dict(row, date=DAY, publish_date=DAY)


def metadata(row, staged, root=Path(".")):
    if row != script(root):
        raise ValueError("Guion de estreno modificado")
    timing = json.loads((staged / "branding_timing.json").read_text())
    if {k:v.get("voice_role") for k,v in timing["sections"].items()} != ROLES:
        raise ValueError("Las voces no corresponden a la nueva serie")
    if not 35 < timing["duration"] < 180:
        raise ValueError("Duración incorrecta")
    requested = json.loads((root / "ops/saco-estreno-publicar.json").read_text())
    if requested.get("key") != KEY:
        raise ValueError("Entrega incorrecta")
    for name in ("estreno.mp4","cover.jpg"):
        if hashlib.sha256((staged/name).read_bytes()).hexdigest() != requested["assets"][name]:
            raise ValueError("Medio cambiado desde la revisión")
    return {"slot":"especial", "editorial_protocol":"interactive-premiere-v1",
            "duration_seconds":timing["duration"], "poll_requested":True}


def stage():
    import subprocess
    from .stage_daily_reel import validate_cover, validate_mp4, github_get
    from .story_format import validate_full_story
    from .ensure_meta_compatible import verify
    from .ig_poll import attachment
    if not in_window(DAY, datetime.now(TZ)):
        raise RuntimeError("Fuera de la noche autorizada")
    if any((Path("docs") / sub / (KEY+".json")).exists() for sub in ("published","pending")):
        raise RuntimeError("Hay un recibo o intento del estreno. No repetir.")
    request = json.loads(Path("ops/saco-estreno-publicar.json").read_text())
    run_id = int(request["run_id"])
    run = github_get(f"repos/fedry23/umbral-automation/actions/runs/{run_id}")
    if (run["conclusion"] != "success" or run["head_sha"] != request["render_commit"]
            or run["head_branch"] != "integration/umbral-estreno-saco-20261220"
            or run["path"] != ".github/workflows/cinematic_7_render.yml"
            or run["event"] != "push" or run["head_repository"]["full_name"] != "fedry23/umbral-automation"):
        raise ValueError("Render ajeno o incompleto")
    subprocess.run(["gh","run","download",str(run_id),"--name","el-saco-estreno","--dir","staged"],check=True)
    out = Path("staged")
    row = json.loads((out/"story_used.json").read_text(encoding="utf-8"))
    data = metadata(row,out)
    if not attachment(row):
        raise ValueError("Falta encuesta")
    duration = validate_mp4(out/"estreno.mp4")
    validate_cover(out/"cover.jpg")
    verify(out/"estreno.mp4",allow_audio_fix=False)
    validate_full_story(row,DAY,json.loads((out/"branding_timing.json").read_text()),duration)
    (out/"caption.txt").write_text(row["caption"]+"\n",encoding="utf-8")
    print("ESTRENO_VALIDADO", data["duration_seconds"], "s. Dos opciones y voces verificadas.")


if __name__ == "__main__":
    stage()
