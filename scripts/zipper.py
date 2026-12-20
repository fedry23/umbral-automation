"""Original macro insert for El saco. Each side meets at the moving slider.
Synthetic nylon weave and metal highlights, generated without footage or models.
"""
import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 720, 1280


@lru_cache(maxsize=1)
def surface():
    y, x = np.indices((H, W), dtype=np.float32)
    # Tilt the camera, with shallow focus and a side light on the weave.
    u = x - W/2 + (y-600)*.19
    v = y - (x-W/2)*.19
    rng = np.random.default_rng(433)
    grain = rng.normal(0, .043, x.shape).astype('f')
    weave = .039*np.sin(x*2.7+y*.8) + .037*np.sin(y*2.4-x*.5)
    falloff = .23+.95*np.exp(-((y-525)/490)**2-((x-338)/380)**2)
    return u, v, falloff, grain+weave


def plate(draw, points, fill, rim=None, width=2):
    draw.polygon(points, fill=fill)
    if rim:
        draw.line(points + [points[0]], fill=rim, width=width, joint="curve")


def frame(t, duration):
    f = max(0., min(1., t/duration))
    phase = max(0., min(1., (f-.1)/.7))
    closure = (phase-.055*math.sin(phase*math.tau*2))
    h = 655 - 225*closure
    u, v, light, noise = surface()
    gap = np.maximum(0, h-v+56)
    separation = gap*(.19+.00012*gap)
    edge = np.abs(u) - separation
    woven = .55+.24*np.sin(edge*.05-v*.009+np.sin(v*.022))+.16*np.sin(u*.081+v*.013)
    folds = .68 + .22*np.sin(u*.017+v*.005) + .16*np.sin(v*.039+np.cos(u*.028))
    gleam = np.exp(-((edge-139)/117)**2)
    cloth = (.74*woven+.67*folds+.65*gleam+noise*1.65)*light
    cloth = np.where(edge < 90, (.62+.12*np.sin(edge*.43)+noise*1.5)*light, cloth)
    cloth = np.where(edge < 42, .22*light, cloth)
    cloth = np.where(edge < -2, .08, cloth)
    seam = (np.abs(edge-82)<1.9)&((v%16)<11)
    cloth += seam*.67*light
    cloth *= (1-.76*np.exp(-((u-12)/122)**2-((v-h-56)/120)**2))
    rgb = np.stack((cloth*18, cloth*49, cloth*45), axis=2)
    rgb[:,:,0] += (u>0)*light*14*gleam
    rgb[:,:,2] += (u<0)*light*18*gleam
    # Alternating teeth are fixed to their own fabric edge.
    tooth_y = (v + np.where(u>0, 15, 0))%30
    neck = np.where(edge < 12, 7., np.where(edge < 24, 5., 11.))
    metal = (edge>-1)&(edge<44)&(np.abs(tooth_y-15)<neck)
    value = (54+noise*95+21*np.sin(edge*.35)+87*(tooth_y<9)
             +77*(edge<5)+72*np.exp(-((edge-37)/3)**2))*light
    rgb[metal] = value[metal,None]*np.array([.88,.97,1.05])
    im = Image.fromarray(np.uint8(np.clip(rgb,0,255)))
    d = ImageDraw.Draw(im)
    def xy(x,y):
        return (round(360+(x-.19*(y+h-600))/1.0361),round(600+((y+h-600)+.19*x)/1.0361))
    def pts(p):
        return [xy(*e) for e in p]
    body=[(-76,-68),(-57,-80),(57,-80),(76,-68),(74,-18),(53,38),
          (51,80),(38,89),(-38,89),(-51,80),(-53,38),(-74,-18)]
    for depth,base in [(12,"#090f13"),(5,"#303a3e"),(0,"#65737b")]:
        plate(d,pts([(x,y+depth) for x,y in body]),base,"#151d22",3)
    d.line(pts(body), fill="#aebac0",width=3)
    for side in (-1,1):
        d.line(pts([(side*70,-62),(side*67,-17),(side*46,38),(side*46,77)]),
               fill="#d0d5cf" if side<0 else "#334147",width=7)
        d.line(pts([(side*44,-70),(side*35,-20),(side*30,71)]),fill="#4b555d",width=3)
    # Pull tab pivots independently when the zip stops.
    angle = .17+.14*math.sin(f*12)*math.exp(-max(f-.7,0)*5)
    def tab(items):
        return pts([(x*math.cos(angle)-y*math.sin(angle), x*math.sin(angle)+y*math.cos(angle)) for x,y in items])
    outer=[(-38,-13),(38,-13),(44,9),(31,48),(42,181),(26,202),(-26,202),(-42,181),(-31,48),(-44,9)]
    plate(d,tab([(x+7,y+11) for x,y in outer]),"#080f13")
    plate(d,tab(outer),"#435259","#dbe0de",3)
    plate(d,tab([(-23,56),(23,56),(29,171),(20,184),(-20,184),(-29,171)]),"#111f21","#899b9d",4)
    d.line(tab([(-36,8),(-25,48),(-35,171)]), fill="#a5bec7",width=5)
    d.line(tab([(33,16),(27,48),(37,173)]),fill="#20252a",width=5)
    for n,c in [(24,"#161d23"),(19,"#748189"),(12,"#465058")]:
        plate(d,pts([(-n,-55),(n,-55),(n+4,-28),(n,20),(-n,20),(-n-4,-28)]),c)
    d.line(pts([(-18,-45),(-20,-26),(-17,11)]),fill="#edf2e8",width=5)
    d.line(pts([(-14,-50),(15,-50)]),fill="#acbec6",width=5)
    mask=Image.fromarray(np.uint8(255*np.clip((np.abs(v-h)-132)/430,0,1)))
    return Image.composite(im.filter(ImageFilter.GaussianBlur(4.3)),im,mask)
