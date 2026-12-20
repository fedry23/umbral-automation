"""Small, shot-specific in-frame animations for El saco de dormir.

These are layered visual effects on the approved stills, not generative
character animation. The artwork and camera stay put outside the moving area.
"""
import math
from pathlib import Path
import random
import subprocess

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

SIZE = (720, 1280)
FPS = 12
# Each preset is bound to an exact shot action, never guessed from the genre.
MOTION = {
    "Closed silver zipper on bulging green fabric": "fabric",
    "A brass lantern over a wooden bench": "lantern",
    "Two small dents pressing against taut fabric": "fabric",
    "A circular ring pressing through the fabric above wood": "fabric",
    "A steel pocketknife reflecting a brass lamp": "glint",
    "Open pocketknife on a wooden bench beside the door bolt": "lantern",
    "Snowflakes escaping a small slit in green nylon": "rising_snow",
    "A small red wool mitten on the floor under a bench": "rising_snow",
    "A dark stitch on the thumb of a single red wool mitten": "wool",
    "A yellow rope with three knots emerging through a narrow cut": "rope",
    "A taut yellow rope stretching through the open door into the snow": "rope",
    "A red mitten among dark pine trees beyond a rope at the doorway": "wool",
    "An open green sleeping bag with a lone gold ring inside": "glint",
    "A brass lantern casting two long identical shadows": "lantern",
    "Two hiking boots stitched together with green thread": "fiber",
    "A trail of unravelling green thread across the wooden floor": "fiber",
    "A silver needle beside freshly sewn green seams": "glint",
    "A flashlight beside a silver zipper slider on a bench": "glint",
    "Iron bolt firmly closed on the outside of a timber cabin": "glint",
    "An empty flattened bag behind a frosted cabin window": "snow",
    "Huge silver pull ring hanging from the timber roof": "glint",
    "A tiny empty green bedroll beneath a cabin window": "fabric",
    "Two rows of snow covered pines interlocking over a narrow path": "snow",
    "One small green bedroll on an enormous unbroken white snowfield": "snow",
    "A narrow slit in green nylon revealing a child's bedroom floor": "fabric",
    "A single red mitten next to a yellow rope on a striped rug": "rope",
    "A view under a bed of a snowy wooden bench and a torch": "lantern",
    "A severed yellow rope and a pocketknife on a striped rug": "rope",
    "Four steaming bowls of soup on a small wooden table": "steam",
    "A telephone cord disappearing beneath a small wooden bed": "fiber",
    "A red mitten caught in the yellow rope at a cabin doorway": "rope",
    "A folded piece of squared paper resting on a tiny red mitten": "wool",
    "A single wooden wardrobe door upright in a snowy forest": "snow",
    "Two tight knots in yellow rope on the doorstep": "rope",
    "Two child sized red mittens on an old wooden windowsill": "wool",
    "Two small seated silhouettes holding a taut rope behind frosted glass": "rope",
}


def plan(story, shots):
    arc = story.get("interactive", {})
    if arc.get("id") != "el-saco" or not arc.get("path"):
        return ()
    if len(shots or ()) != 6:
        raise ValueError("La animación de El saco necesita sus seis planos")
    try:
        return tuple(MOTION[shot["action"]] for shot in shots)
    except KeyError as exc:
        raise ValueError("La acción del plano no tiene animación comprobada") from exc


def _anchor(base, kind):
    """Choose a bounded center from likely material; no object-ID claim."""
    small = base.resize((60, 106))
    scored = []
    for y in range(13, 94):
        for x in range(8, 52):
            r, g, b = small.getpixel((x, y))
            if kind == "wool":
                score = min(r - g, r - b) if r > 65 else -1
            elif kind in ("rope", "lantern"):
                score = min(r - b, g - b) + (r + g) / 8 if r > 60 and g > 42 else -1
            elif kind in ("fiber", "fabric"):
                score = min(g - r, g - b) + g / 8 if g > 38 else -1
            else:
                score = min(r, g, b)
            score -= .25 * abs(x - 30) + .13 * abs(y - 55)
            if score > 0:
                scored.append((score, x, y))
    if not scored:
        return SIZE[0] // 2, SIZE[1] // 2
    best = sorted(scored, reverse=True)[:28]
    return (round(sum(v[1] for v in best) / len(best) * SIZE[0] / 60),
            round(sum(v[2] for v in best) / len(best) * SIZE[1] / 106))


class Shot:
    def __init__(self, base, kind, seed):
        self.base = ImageOps.fit(base.convert("RGB"), SIZE)
        self.kind = kind
        self.x, self.y = _anchor(self.base, kind)
        width, height = (310, 338) if kind != "glint" else (160, 228)
        l = max(0, min(SIZE[0] - width, self.x - width // 2))
        t = max(0, min(SIZE[1] - height, self.y - height // 2))
        self.box = (l, t, l + width, t + height)
        self.patch = self.base.crop(self.box)
        mask = Image.new("L", self.patch.size)
        ImageDraw.Draw(mask).ellipse((22, 24, width-22, height-24), fill=235)
        self.mask = mask.filter(ImageFilter.GaussianBlur(25))
        rng = random.Random(seed)
        self.particles = [(rng.random(), rng.random(), rng.uniform(0.7, 2.8),
                           rng.uniform(.65, 1.30)) for _ in range(39)]

    def frame(self, t):
        if self.kind in ("snow", "rising_snow", "steam"):
            return self._particles(t)
        if self.kind in ("lantern", "glint"):
            return self._light(t)
        return self._distort(t)

    def _distort(self, t):
        w, h = self.patch.size
        # An elastic displacement within a feathered region. It is not a pan:
        # the cabin, camera, edge of the frame and cuts remain fixed.
        pulse = math.sin(math.tau * t / (2.6 if self.kind == "fabric" else 3.9))
        tail = math.sin(math.tau * t / 4.7)
        dx, dy = {"fabric": (3, 10), "rope": (14, 6),
                  "wool": (7, 7), "fiber": (8, 3)}[self.kind]
        sx, sy = dx * pulse, dy * tail
        stretch = 1 - abs(pulse) * (.034 if self.kind == "fabric" else .019)
        adjusted = self.patch.transform(self.patch.size, Image.Transform.AFFINE,
            (stretch, .012 * pulse, .5 * w * (1-stretch) - sx,
             .008 * tail, stretch, .5 * h * (1-stretch) - sy),
            resample=Image.Resampling.BICUBIC)
        result = self.base.copy()
        result.paste(adjusted, self.box[:2], self.mask)
        return result

    def _light(self, t):
        result = self.base.copy()
        wash = Image.new("RGB", self.patch.size,
                         (112, 62, 16) if self.kind == "lantern" else (89, 84, 69))
        bright = ImageChops.screen(self.patch, wash)
        pulse = (.12 + .28 * (1 + math.sin(2.2*t+.45*math.sin(5.3*t))) / 2
                 if self.kind == "lantern" else
                 .39 * ((1 + math.sin(1.7*t)) / 2) ** 9)
        result.paste(bright, self.box[:2], self.mask.point(lambda v: round(v*pulse)))
        return result

    def _particles(self, t):
        layer = Image.new("RGBA", SIZE)
        pen = ImageDraw.Draw(layer)
        for u, v, r, speed in self.particles:
            if self.kind == "snow":
                x = (u*SIZE[0] + t*20*speed + 17*math.sin(t+v*5)) % SIZE[0]
                y = (v*SIZE[1] + t*48*speed) % SIZE[1]
                alpha = round(80 + r*22)
            else:
                p = (v + .34*t*speed) % 1
                span = 115 if self.kind == "steam" else 185
                x = self.x + (u-.5)*(28+span*p) + 10*math.sin(5*p + t)
                y = self.y - p*(220 if self.kind == "steam" else 390)
                alpha = round(125 * math.sin(math.pi*p))
                if self.kind == "steam":
                    r *= 1 + 6*p
                    alpha //= 6
            pen.ellipse((x-r, y-r, x+r, y+r), fill=(222,231,236,alpha))
        if self.kind == "steam":
            layer = layer.filter(ImageFilter.GaussianBlur(7))
        return Image.alpha_composite(self.base.convert("RGBA"), layer).convert("RGB")


def render(image, kind, seconds, output, seed):
    if not math.isfinite(seconds) or not 0 < seconds <= 45:
        raise ValueError("Duración inválida para el plano animado")
    output = Path(output)
    with Image.open(image) as base:
        shot = Shot(base, kind, seed)
    command = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pixel_format", "rgb24",
               "-video_size", f"{SIZE[0]}x{SIZE[1]}", "-framerate", str(FPS), "-i", "-",
               "-an", "-threads", "2", "-c:v", "libx264", "-preset", "ultrafast",
               "-crf", "18", "-pix_fmt", "yuv420p", str(output)]
    with subprocess.Popen(command, stdin=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
        try:
            for frame in range(math.ceil(seconds * FPS) + 1):
                proc.stdin.write(shot.frame(frame / FPS).tobytes())
        except BrokenPipeError:
            pass
        proc.stdin.close()
        detail = proc.stderr.read()
        if proc.wait():
            raise RuntimeError("Falló la animación de plano: " + detail.decode(errors="replace")[:200])
    return output
