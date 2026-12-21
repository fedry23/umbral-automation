"""Offline Cycles passes and FFmpeg composition. No dependencies on the runner."""
from pathlib import Path
import subprocess
import sys
import tempfile

# Bottom, top, first and last moving frames (inclusive). These are render
# windows, not camera crops. They include travel, contacts and cast shadows.
BANDS = {
    'tile': [(.26,.55,8,29)], 'wall': [(.16,.88,8,25)],
    'button': [(.44,1,1,8),(.29,.80,9,15),(.15,.60,16,25)],
    'porthole': [(.22,.74,4,27)], 'ring': [(.21,.89,5,26)], 'cut-rope': [(.19,1,5,25)],
    'seam': [(.11,.69,4,26)], 'snow': [(.19,.89,2,30)], 'wardrobe': [(0,1,6,26)],
    'lock': [(.21,.76,6,26)], 'cap': [(.14,.81,5,24)],
    'coins': [(.16,.84,3,27)], 'drops': [(.17,.75,2,28)],
    'phone': [(.16,.80,5,26)], 'moon': [(.29,.84,2,28)],
    'cloth': [(.18,.72,6,26)], 'dog': [(.22,.76,4,27)], 'photo': [(.04,.67,4,27)],
}


def capture(s, kind, folder, isolated=None):
    import bpy
    s.render.use_persistent_data = True
    s.render.image_settings.compression = 8
    s.render.threads = 7
    s.cycles.max_bounces = 2
    s.cycles.diffuse_bounces = 1
    s.cycles.samples = 8
    if kind not in ('tile','wall','button'):
        s.render.resolution_x,s.render.resolution_y = 288,512
    if isolated:
        for obj in isolated.children:
            obj.hide_render = True
        s.cycles.samples = 10
    s.frame_set(1)
    s.render.filepath = str(Path(folder) / (kind+'_base.png'))
    bpy.ops.render.render(write_still=True)
    if isolated:
        for obj in isolated.children:
            obj.hide_render = False
    s.cycles.samples = {'button':5,'tile':6,'wall':5}.get(kind,4)
    s.render.use_border = s.render.use_crop_to_border = True
    for a,b,first,last in BANDS[kind]:
        s.render.border_min_y,s.render.border_max_y = a,b
        s.render.filepath = str(Path(folder) / (kind+'_'))
        s.frame_start,s.frame_end = first,last
        bpy.ops.render.render(animation=True)


def composite(kind, folder, dest):
    with tempfile.TemporaryDirectory() as tmp:
        encode(kind, Path(folder), Path(tmp), dest)


def encode(kind, folder, tmp, dest):
    args = ['ffmpeg','-y','-v','error','-filter_complex_threads','2',
            '-framerate','12','-i',str(folder/(kind+'_base.png'))]
    graph = ['[0:v]loop=loop=29:size=1:start=0,setpts=N/(12*TB),format=yuv444p[p0]']
    for i,(_,top,first,last) in enumerate(BANDS[kind],1):
        # image2 otherwise reads through the boundary into a differently
        # sized pass and restarts the filter graph.
        for n in range(first,last+1):
            frame = (folder/f'{kind}_{n:04}.png').resolve(strict=True)
            (tmp/f'{i}-{n:04}.png').symlink_to(frame)
        end = last if i < len(BANDS[kind]) else 30
        args += ['-threads','1','-framerate','12','-start_number',str(first),
                 '-i',str(tmp/f'{i}-%04d.png')]
        # Align the overlay exactly on the pixel grid that Cycles used.
        graph += [f'[{i}:v]trim=end_frame={last-first+1},setpts=PTS-STARTPTS+{first-1}/(12*TB)[band{i}]',
                  f'[p{i-1}][band{i}]overlay=0:H-floor(H*{top}):format=yuv444:'
                  f'enable=between(n\\,{first-1}\\,{end-1})[p{i}]']
    # Preserve the full silhouette. Remove isolated Monte Carlo specks before
    # scaling. One shadowed lintel occludes the open edge of the hallway set.
    finish = 'median=radius=1:planes=7,gblur=sigma=0.63,unsharp=5:5:0.68,'
    if kind=='wall':
        finish += ('drawbox=x=0:y=0:w=iw:h=98:color=0x303a42:t=fill,'
                   'drawbox=x=0:y=91:w=iw:h=7:color=0x161a1c:t=fill,'
                   'drawbox=x=65:y=21:w=230:h=26:color=0x111618:t=fill,'
                   'drawbox=x=74:y=25:w=212:h=5:color=0x96a6a8:t=fill,'
                   'drawbox=x=74:y=37:w=212:h=5:color=0x94a2a3:t=fill,'
                   'gblur=sigma=0.56,')
    graph.append(f'[p{i}]'+finish+'eq=contrast=1.08:saturation=0.88,vignette=PI/5,'
                 'scale=720:1280:flags=lanczos,setsar=1,fps=24,format=yuv420p[out]')
    subprocess.run(args + ['-filter_complex',';'.join(graph),'-map','[out]',
                   '-frames:v','60','-an','-c:v','libx264','-preset','veryfast','-threads','2',
                   '-crf','16','-movflags','+faststart',str(dest)], check=True)


if __name__ == '__main__':
    composite(*sys.argv[1:])
