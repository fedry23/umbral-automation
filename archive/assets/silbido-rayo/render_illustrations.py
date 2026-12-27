"""Original illustrative graphics, not NASA observations or spacecraft photos."""
from pathlib import Path
import math
import random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W,H=576,1024
ROOT=Path(__file__).parent
rng=np.random.default_rng(42)
Y,X=np.mgrid[:H,:W]
def noise(scale):
    small=Image.fromarray(np.uint8(rng.random((scale,scale))*255))
    return np.asarray(small.resize((W,H),Image.Resampling.BICUBIC),float)/255
def bg():
    v=1-np.clip(np.sqrt(((X-290)/650)**2+((Y-380)/900)**2),0,1)
    a=np.stack([5+v*7,10+v*13,20+v*24],axis=2).astype("uint8")
    return Image.fromarray(a)
def space():
    im=bg(); d=ImageDraw.Draw(im); r=random.Random(44)
    for _ in range(220):
        x,y=r.randrange(W),r.randrange(H)
        c=r.randrange(30,145); d.point((x,y),fill=(c,c,min(255,c+25)))
    return im

def globe(im,cx,cy,r):
    dx=(X-cx)/r; dy=(Y-cy)/r; rho=dx*dx+dy*dy
    z=np.sqrt(np.clip(1-rho,0,1)); n=noise(12)*.55+noise(37)*.3+noise(110)*.15
    cloud=np.clip((n-.47)*4,0,1)
    light=np.clip(.15+z*.70-dx*.29-dy*.3,0,1)
    edge=np.clip((rho-.94)*12,0,1)
    base=np.array([9,40,85])[None,None,:]+cloud[:,:,None]*np.array([125,146,153])
    rgb=base*light[:,:,None]+edge[:,:,None]*np.array([35,92,155])
    result=np.asarray(im).copy()
    mask=rho<=1; result[mask]=np.clip(rgb[mask],0,255).astype("uint8")
    return Image.fromarray(result)

def lightning(im,pts):
    glow=Image.new("RGBA",im.size); d=ImageDraw.Draw(glow)
    d.line(pts, fill=(90,172,255,255),width=17,joint="curve")
    im=Image.alpha_composite(im.convert("RGBA"),glow.filter(ImageFilter.GaussianBlur(14)))
    d=ImageDraw.Draw(im);d.line(pts,fill=(139,197,255,255),width=5,joint="curve")
    d.line(pts,fill=(235,248,255,255),width=2,joint="curve")
    return im.convert("RGB")
def save(im,name):
    im.convert("RGB").save(ROOT/(name+".jpg"),quality=89,optimize=True)
# Orbit: large blue limb, localized flash below it.
im=globe(space(),285,941,617)
im=lightning(im,[(260,505),(252,547),(280,555),(270,581),(291,600),(282,632)])
save(im,"orbit")
# Cloud tops: accumulated texture and a branching local white bolt.
n=noise(8)*.55+noise(27)*.24+noise(88)*.15+noise(180)*.06
light=np.clip((n-.22)*1.45,0,1)
base=np.stack([12+light*82,23+light*101,39+light*125],axis=2)
rad=np.exp(-(((X-302)/250)**2+((Y-475)/280)**2)*2)
base+=rad[:,:,None]*np.array([27,38,61])
im=Image.fromarray(np.uint8(np.clip(base,0,255)))
pts=[(287,140),(322,231),(282,320),(315,398),(260,486),(305,559),(281,648),(310,734)]
for branch in [pts,[(282,320),(198,398),(217,463),(136,511)],[(305,559),(381,580),(415,666),(444,707)]]:
    im=lightning(im,branch)
save(im,"storm")
# Schematic Earth and dipole-like magnetic field loops (illustrative, not measured).
im=globe(space(),288,490,141)
overlay=Image.new("RGBA",im.size);d=ImageDraw.Draw(overlay)
for side in [-1,1]:
    for reach in [100,147,198,245]:
        points=[]
        for i in range(101):
            t=math.pi*i/100
            points.append((288+side*reach*math.sin(t),348+284*(1-math.cos(t))/2))
        d.line(points,fill=(103,179,241,150),width=2)
        j=44; px,py=points[j]
        d.ellipse((px-3,py-3,px+3,py+3),fill=(238,236,166,255))
im=Image.alpha_composite(im.convert("RGBA"),overlay).convert("RGB")
im=lightning(im,[(302,376),(285,393),(301,402),(284,426)])
save(im,"field")
# Same laboratory receiver, identical bezel and screen in both shots. Schematic
# descending traces follow f(t) ~ 1/(t+c)^2, not an actual observation.
def monitor(close=False):
    im=bg(); d=ImageDraw.Draw(im)
    d.rounded_rectangle((36,228,540,765),radius=22,fill=(26,35,47),outline=(87,108,124),width=3)
    d.rounded_rectangle((51,243,525,716),radius=12,fill=(7,15,28),outline=(3,7,12),width=6)
    left,top,right,bottom=78,275,498,686
    for g in range(9):
        x=left+(right-left)*g//8
        d.line((x,top,x,bottom),fill=(34,58,77),width=1)
    for g in range(8):
        y=top+(bottom-top)*g//7
        d.line((left,y,right,y),fill=(34,58,77),width=1)
    d.line((left,top,left,bottom,right,bottom),fill=(110,151,169),width=2)
    glow=Image.new("RGBA",im.size);g=ImageDraw.Draw(glow)
    for offset in (0,132,252):
        # Higher frequency at left, falling rapidly then levelling to lower
        # frequency as time increases. Each trace strictly descends.
        xy=[(left+12+offset+x,top+22+int(338*(1-(1+x/43)**-2)))
            for x in range(min(140,right-left-16-offset))]
        g.line(xy,fill=(83,204,255,230),width=7)
    im=Image.alpha_composite(im.convert("RGBA"),glow.filter(ImageFilter.GaussianBlur(6)))
    g=ImageDraw.Draw(im)
    for offset in (0,132,252):
        xy=[(left+12+offset+x,top+22+int(338*(1-(1+x/43)**-2)))
            for x in range(min(140,right-left-16-offset))]
        g.line(xy,fill=(128,236,237,255),width=2)
    g.ellipse((491,735,505,749),fill=(116,241,177,255))
    g.line((228,766,228,822,348,822,348,766),fill=(77,95,113,255),width=10)
    if close:
        im=im.crop((19,67,557,1024)).resize((W,H),Image.Resampling.LANCZOS)
    return im.convert("RGB")
save(monitor(),"receiver")
# Schematic spacecraft body and long wire antennas, not an exact Polar CAD model.
im=globe(space(),280,1100,532);d=ImageDraw.Draw(im)
d.line((100,430,480,302),fill=(164,185,208),width=3)
d.line((85,290,508,554),fill=(154,175,190),width=3)
d.polygon([(242,362),(323,345),(347,425),(266,447)],fill=(177,156,98),outline=(224,213,166),width=2)
d.polygon([(212,390),(242,362),(266,447),(237,477)],fill=(108,97,77))
for pts in [[(237,403),(93,380),(67,443),(214,467)],[(335,386),(490,357),(506,416),(350,447)]]:
    d.polygon(pts,fill=(21,45,95),outline=(111,149,191),width=2)
    x0=min(x for x,y in pts);x1=max(x for x,y in pts)
    y0=min(y for x,y in pts);y1=max(y for x,y in pts)
    for i in range(x0+10,x1-10,15):
        d.line((i,y0+16,i,y1-16),fill=(55,90,144),width=1)
d.ellipse((255,363,318,384),fill=(185,190,192),outline=(234,235,236),width=2)
save(im,"satellite")
save(monitor(True),"spectrogram")
