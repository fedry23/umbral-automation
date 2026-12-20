"""One reviewed six-frame film strip for the special interactive premiere."""
import datetime as dt
import json
from pathlib import Path
import subprocess

from scripts import ig_poll, scene_first, story_format, storyboard


def episode():
    data = json.loads(Path("interactive/estreno.json").read_text(encoding="utf-8"))
    row = data["story"]
    if (row["interactive"]["id"] != "el-saco" or row["interactive"]["path"] != ""
            or row["title"] != "El saco de dormir" or row["episode_number"] != 1
            or data["cut"]["caption"] != row["caption"]
            or not ig_poll.attachment(row)):
        raise ValueError("Estreno incorrecto")
    scene_first.split(row)
    story_format.validate_story_length(row)
    storyboard.validate_storyboard(row)
    return row


def film_frames(row, out):
    """Frame the six cells of the original contact sheet for the vertical edit."""
    if row.get("narration") != episode()["narration"]:
        raise ValueError("Estos planos solo acompañan a la voz del estreno")
    images = []
    for i in range(6):
        x,y = i%3, i//3
        target = out / f"scene_{i:02d}.png"
        # Observed joins in this particular contact sheet, inset for chroma edges.
        start,end = ((.004,.331),(.341,.639),(.650,.996))[x]
        crop = f"crop=iw*{end-start:.6f}:ih*.488:iw*{start}:ih*{y*.5+.006:.6f}"
        subprocess.run(["ffmpeg","-v","error","-y","-i","interactive/refugio.jpg",
                        "-vf",crop+",scale=720:1280:force_original_aspect_ratio=increase:flags=lanczos,crop=720:1280,setsar=1",
                        "-frames:v","1",str(target)],check=True)
        images.append(target)
    return images


def main():
    import render
    story = episode()
    day = dt.date(2026,12,20)
    story["publish_date"] = str(day)
    out = Path("output").resolve()
    print("Montaje del estreno con los seis planos aprobados", flush=True)
    render.render_story_media(story, out, day, "estreno.mp4")
    subs = (out/"subtitles.ass").read_text().replace("\\N"," ")
    for phrase in ("La cremallera seguía mi respiración.", "tú decides.", "Vota en la encuesta"):
        if phrase not in subs:
            raise RuntimeError("Falta texto del estreno")
    marks = json.loads((out/"branding_timing.json").read_text())
    roles = {k:v.get("voice_role") for k,v in marks["sections"].items()}
    if roles != dict(cold_open="natural", intro="grave", story="natural", outro="natural"):
        raise ValueError("El montaje no tiene las voces elegidas")
    print("VOCES_OK", roles, flush=True)
    print("Duración", round(marks["duration"], 2), "s. Vídeo y opciones listos para revisión.")


if __name__ == "__main__":
    main()
