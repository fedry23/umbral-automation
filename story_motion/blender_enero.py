"""Original 3D inserts for UMBRAL. Blender 4.3, Cycles CPU, no external assets.

blender -b -t 8 --python-exit-code 1 -P story_motion/blender_enero.py -- domino /tmp/tomas full
Keep the DCT filter single threaded to avoid scan lines. Use sigma=22 for corcho.
Use preview for the beginning, midpoint and end. Encode the full PNG sequence:
ffmpeg -filter_threads 1 -framerate 24 -i /tmp/tomas/domino/%04d.png -an \
  -vf "format=yuv444p,hqdn3d=8:6:5:4,dctdnoiz=sigma=14:overlap=5,scale=720:1280:flags=lanczos,setsar=1,format=yuv420p" \
  -c:v libx264 -crf 22 -preset medium -movflags +faststart /tmp/domino.mp4
"""
import sys
import math
import random
from math import sin, cos, pi, tau
from pathlib import Path

import bpy
from mathutils import Vector

name, destination, mode = sys.argv[sys.argv.index("--") + 1:]
if mode not in ("preview", "full"):
    raise ValueError("preview or full required")
out = Path(destination).resolve() / name
out.mkdir(parents=True, exist_ok=True)
random.seed(50127)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.world = bpy.data.worlds.new("Noche")
sc.world.color = (.009, .017, .024)
sc.render.engine = "CYCLES"
sc.cycles.samples = 6 if mode == "full" else 3
sc.cycles.max_bounces = 3
sc.cycles.use_denoising = False
sc.cycles.use_animated_seed = False
sc.render.resolution_x, sc.render.resolution_y = (432, 768) if mode == "full" else (270, 480)
sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = "PNG"
sc.render.fps = 24
sc.frame_start, sc.frame_end = 1, 54
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast"
sc.render.use_persistent_data = True


def surface(label, color, metal=0, rough=.42, grain=(1, 1, 1), depth=.08, scale=8):
    mat = bpy.data.materials.new(label)
    mat.use_nodes = True
    nodes, join = mat.node_tree.nodes, mat.node_tree.links.new
    bs = nodes["Principled BSDF"]
    bs.inputs["Metallic"].default_value = metal
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Base Color"].default_value = (*color, 1)
    if depth:
        vec = nodes.new("ShaderNodeVectorMath")
        vec.operation = "MULTIPLY"
        vec.inputs[1].default_value = grain
        join(nodes.new("ShaderNodeTexCoord").outputs["Object"], vec.inputs[0])
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = scale
        noise.inputs["Detail"].default_value = 4
        noise.inputs["Roughness"].default_value = .64
        join(vec.outputs[0], noise.inputs[0])
        ramp = nodes.new("ShaderNodeValToRGB")
        lo, hi = ramp.color_ramp.elements
        lo.position, hi.position = .29, .72
        lo.color = (*(c * .36 for c in color), 1)
        hi.color = (*(c * 1.15 for c in color), 1)
        join(noise.outputs["Fac"], ramp.inputs[0])
        join(ramp.outputs[0], bs.inputs["Base Color"])
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = depth
        bump.inputs["Distance"].default_value = .032
        join(noise.outputs["Fac"], bump.inputs["Height"])
        join(bump.outputs["Normal"], bs.inputs["Normal"])
    return mat


oak = surface("Roble", (.26, .103, .042), 0, .39, (2.7, .12, 1), .26)
ebony = surface("Ébano", (.021, .016, .014), 0, .28, (1, .14, 1))
ivory = surface("Marfil vegetal", (.9, .74, .5), 0, .29, (1, 1, 1), .055)
brass = surface("Latón", (.54, .31, .116), .85, .28, (1, 1, 1), .11, 12)
steel = surface("Acero", (.47, .52, .55), .81, .25, (.1, 3, 1))
red = surface("Lacre", (.54, .018, .007), .08, .27)
black = surface("Hierro", (.029, .04, .045), .62, .32)
blue = surface("Azul prusia", (.014, .094, .27), .04, .24, (1, 1, .2))
warm, cold = (1, .43, .16), (.38, .68, 1)


def empty(label, loc, parent=None):
    e = bpy.data.objects.new(label, None)
    sc.collection.objects.link(e)
    e.parent = parent
    e.location = loc
    return e


def finish(obj, material, parent, bevel=0):
    obj.parent = parent
    obj.name = material.name
    obj.data.materials.append(material)
    if bevel:
        m = obj.modifiers.new("Canto", "BEVEL")
        m.width, m.segments = bevel, 3
        obj.modifiers.new("Normales", "WEIGHTED_NORMAL")
    return obj


def box(loc, size, material, bevel=.015, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    ob = bpy.context.object
    ob.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(ob, material, parent, bevel)


def cyl(loc, r, h, material, parent=None, rot=(0, 0, 0), bevel=.006):
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=r, depth=h, location=loc, rotation=rot)
    return finish(bpy.context.object, material, parent, bevel)


def ball(loc, radii, material, parent=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=1, location=loc)
    ob = bpy.context.object
    ob.scale = radii
    bpy.ops.object.shade_smooth()
    return finish(ob, material, parent)


def ring(loc, r, thickness, material, parent=None, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(major_radius=r, minor_radius=thickness,
        major_segments=64, minor_segments=12, location=loc, rotation=rot)
    bpy.ops.object.shade_smooth()
    return finish(bpy.context.object, material, parent)


def frame(ob, t, loc=None, rot=None):
    if loc is not None:
        ob.location = loc
        ob.keyframe_insert("location", frame=t)
    if rot is not None:
        ob.rotation_euler = rot
        ob.keyframe_insert("rotation_euler", frame=t)


def camera(loc, aim, lens, aperture=2):
    bpy.ops.object.camera_add(location=loc)
    cam = sc.camera = bpy.context.object
    cam.rotation_euler = (Vector(aim)-cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens
    cam.data.dof.use_dof = True
    cam.data.dof.focus_distance = (cam.location-Vector(aim)).length
    cam.data.dof.aperture_fstop = aperture


def light(loc, aim, watts, size, color):
    bpy.ops.object.light_add(type="AREA", location=loc)
    lamp = bpy.context.object
    lamp.data.energy = watts
    lamp.data.shape = "RECTANGLE"
    lamp.data.size, lamp.data.size_y = size
    lamp.data.color = color
    lamp.rotation_euler = (Vector(aim)-lamp.location).to_track_quat("-Z", "Y").to_euler()


def floorboards():
    for k in range(-6, 7):
        box((k * .97, .3, -.105), (.964, 15, .21), oak, .008)
        for y in (-2.4, 2.4):
            cyl((k*.97 + .3, y, -.009), .025, .02, black)


def domino():
    floorboards()
    box((0, 3.8, 2.2), (9, .24, 4), ebony)
    box((0, 3.6, .35), (9, .18, .27), oak)
    for i, pair in enumerate([(6, 6), (3, 2), (4, 5), (1, 3), (6, 2), (4, 1)]):
        # The lower rear edge remains in contact with the floor.
        base = empty("Ficha", (0, (i-2.5)*.64, .004))
        box((0, -.10, .56), (.56, .20, 1.12), ivory, .028, base)
        box((0, -.20, .56), (.49, .006, .012), ebony, .002, base)
        cyl((0, -.206, .56), .026, .016, brass, base, (pi/2, 0, 0))
        for n, z in zip(pair, (.29, .83)):
            dots = [(-1, -1), (1, 1)] if n > 1 else []
            if n > 3:
                dots += [(-1, 1), (1, -1)]
            if n % 2:
                dots += [(0, 0)]
            if n == 6:
                dots += [(-1, 0), (1, 0)]
            for a, b in dots:
                cyl((a*.138, -.199, z+b*.15), .044, .008, ebony, base, (pi/2, 0, 0), .003)
        start = 5 + i * 6
        lean = -math.acos(.205 / .64) if i < 5 else -pi/2
        for t, angle in [(1, lean), (start, lean), (start+10, 0), (start+12, -.046), (start+15, 0)]:
            frame(base, t, rot=(angle, 0, 0))
    camera((2.3, -5.2, 2.44), (0, -.35, .50), 43, 1.15)
    light((-2, -.8, 2.3), (0, 0, .2), 132, (1.2, 3), cold)
    light((.2, 3.47, .13), (0, 0, .32), 108, (3, .11), warm)
    light((1.6, -2.7, 1.2), (0, -1.6, .47), 27, (.3, .8), (1, .72, .51))


def corcho():
    # A shallow swell followed by two short tugs and a sustained dive.
    water = surface("Agua verde", (.003, .023, .026), .47, .16, depth=0)
    mesh = bpy.data.meshes.new("Ondas concéntricas")
    count, sides = 118, 120
    radii = [(.002 + 7 * (i / (count-1))**1.45) for i in range(count)]
    verts = [(r*cos(j*tau/sides), r*sin(j*tau/sides), 0)
             for r in radii for j in range(sides)]
    faces = [(i*sides+j, (i+1)*sides+j, (i+1)*sides+(j+1)%sides, i*sides+(j+1)%sides)
             for i in range(count-1) for j in range(sides)]
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    pond = bpy.data.objects.new("Agua", mesh)
    sc.collection.objects.link(pond)
    pond.data.materials.append(water)
    for poly in mesh.polygons:
        poly.use_smooth = True
    pond.shape_key_add(name="Superficie")
    for t in range(1, 55):
        key = pond.shape_key_add(name=f"Onda {t}")
        for i, r in enumerate(radii):
            z = 0
            for hit, strength in [(0, .009), (7, .025), (18, .026), (33, .057)]:
                d = r - .103*(t-hit)
                if t >= hit:
                    z += strength * cos(13*d) * math.exp(-3.2*d*d-.56*r)
            for j in range(sides):
                x, y, _ = verts[i*sides+j]
                key.data[i*sides+j].co.z = z + .009*sin(3*x+6*y-.11*t) + .005*sin(4*y-7*x+.2*t)
        for k, v in ((t-1, 0), (t, 1), (t+1, 0)):
            key.value = v
            key.keyframe_insert("value", frame=k)
    for a in range(4):
        box((0, 3.21+.46*a, .22), (9, .447, .22), oak)
    for x in (-1.14, 1.14):
        cyl((x, 3.3, .11), .18, 1.2, oak)
        for z in (.38, .44, .5):
            ring((x, 3.3, z), .174, .027, ivory)
    cork = empty("Corcho", (0, 0, 0))
    ball((0, 0, .11), (.225, .225, .355), red, cork)
    cyl((0, 0, .132), .226, .115, ivory, cork)
    for z in (.064, .20):
        ring((0, 0, z), .22 if z < .1 else .214, .012, ebony, cork)
    cyl((0, 0, .485), .035, .25, ebony, cork)
    cyl((0, 0, .705), .035, .22, red, cork)
    cyl((0, 0, .607), .036, .064, ivory, cork)
    ball((0, 0, .82), (.039, .039, .039), red, cork)
    for t, z, tilt in [(1,.004,.03), (6,.03,.095), (10,-.27,-.15), (14,.07,.07),
                       (17,.02,.025), (21,-.31,-.17), (25,.06,.10), (30,.01,-.05),
                       (33,.02,.02), (40,-.39,.18), (46,-1.16,.22), (54,-1.52,.25)]:
        frame(cork, t, (0, 0, z), (.1, tilt, 0))
    camera((.85, -3.5, 1.84), (0, 0, .23), 55, 1.35)
    light((-1.4, 2.4, 1.65), (0, -.2, 0), 129, (1.7, .66), (.37, .88, 1))
    light((1.1, 2.75, .45), (0, 0, 0), 87, (.13, .57), warm)
    light((1, -1.6, 1.95), (0, 0, .2), 104, (1.3, 1.4), (.9, .73, .48))


def peonza():
    floorboards()
    for x in (-1.25, 1.25):
        cyl((x, 1.86, .32), .14, .64, ebony)
        cyl((x, 1.86, .08), .15, .16, brass)
    box((0, 2, 1.27), (3.3, .64, 1.45), ebony, .066)
    box((0, 1.64, .62), (3.55, .46, .22), oak)
    for x in (-1, -.62, .83, 1.52):
        ball((x, 1.37, .1), (.1, .1, .1), red if x < 0 else brass)
    # Revolved profile. Keep the lowest point on the boards throughout the rise.
    profile = [(.008,0), (.04,.03), (.058,.12), (.11,.17), (.26,.33),
               (.408,.52), (.486,.68), (.5,.76), (.5,.80), (.467,.86),
               (.37,.91), (.21,.95), (.098,.97), (.075,1.1), (.105,1.16),
               (.101,1.2), (.075,1.23), (0,1.24)]
    count = 80
    body = empty("Eje de giro", (0, 0, 0))
    verts = [(r*cos(j*tau/count), r*sin(j*tau/count), h)
             for r,h in profile for j in range(count)]
    faces = [(i*count+j, i*count+(j+1)%count, (i+1)*count+(j+1)%count, (i+1)*count+j)
             for i in range(len(profile)-1) for j in range(count)]
    mesh = bpy.data.meshes.new("Madera torneada")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    top = bpy.data.objects.new("Peonza", mesh)
    sc.collection.objects.link(top)
    finish(top, blue, body)
    for mat in (brass, ivory, oak):
        top.data.materials.append(mat)
    for face in mesh.polygons:
        face.use_smooth = True
        level = face.index // count
        face.material_index = 1 if level < 3 or level == 10 else 2 if level == 7 else 3 if level > 11 else 0
    for z, r in ((.53,.415), (.66,.478), (.85,.472)):
        ring((0,0,z), r, .011, brass, body)
    for j in range(5):
        a = tau*j/5
        ball((.463*cos(a), .463*sin(a), .63), (.027,.027,.027), ivory, body)
    for bar in list(body.children):
        if bar != top:
            bar.parent = top
    for t in range(1,55):
        u = min(1, max(0, (t-5)/32))
        rise = u*u*(3-2*u)
        tilt = 2.26*(1-rise) + (.08+.16*sin(.59*t))*rise*math.exp(-max(t-25,0)/13)
        angle = -.27 + (t-5)*.045*rise
        height = max(r*abs(sin(tilt))-h*cos(tilt) for r,h in profile)
        frame(body, t, (-.92+.83*rise, -.01, height+.009), (0, tilt, angle))
        frame(top, t, rot=(0, 0, .0036*max(0,t-5)**2*2.35))
    camera((.93, -3.69, 1.63), (-.17, .01, .53), 46, 1.25)
    light((-1.9, -.32, 1.6), (0,0,.52), 112, (.46,2.1), cold)
    light((1.12, 1.13, 1.85), (0,0,.45), 142, (.42,1.2), warm)
    light((.08, -2.4, 1.08), (0,0,.71), 42, (1.3,1.3), (.72,.86,1))


def piano():
    felt = surface("Fieltro granate", (.26,.006,.007), 0, .92, scale=64)
    box((0, .2, -.145), (9,3.8,.29), ebony)
    box((0, -1.42, .015), (9,.34,.15), oak)
    box((0, -1.59, -.044), (9,.014,.025), brass, .003)
    box((0, 1.07, 1.25), (9,.38,2.4), ebony)
    box((0, .86, .54), (9,.14,.18), oak)
    box((0, .79, .44), (9,.052,.09), felt)
    cyl((0, .783, .65), .024, 8, brass, rot=(0, pi/2, 0))
    # Three ivory keys turn on the balance rail and stay depressed.
    for i in range(-13,14):
        key = empty("Tecla", (.318*i, .78, .35))
        box((0,-.988,-.105), (.307,1.976,.214), ivory, .011, key)
        box((0,-.988,.015), (.309,2.004,.035), ivory, .008, key)
        if i % 7 not in (2,6):
            box((.318*i+.159, .245, .49), (.169,1.16,.205), ebony, .016)
        if i in (-2, 0, 2):
            start = 6 + (i+2)*8
            for t, angle in ((1,0), (start,0), (start+5,.096), (start+7,.089), (start+9,.093)):
                frame(key, t, rot=(angle,0,0))
    camera((1.24, -4.18, 2.19), (0,-.57,.36), 37, 1.37)
    light((-1.15, -.5, 2.95), (0,-.74,.35), 62, (.64,1.63), (.48,.77,1))
    light((2.25, .6, 1.17), (0,-.36,.41), 89, (.77,.33), warm)
    light((-2.75, -1.7, .66), (0,-1.27,.34), 33, (.34,.8), (.23,.47,.73))


def tijeras():
    velvet = surface("Terciopelo verde", (.026,.088,.063), 0,.91, (2,1,1), .27, 38)
    thread = surface("Cordón rojo", (.81,.011,.006), 0,.54, (.35,2,2), .21, 28)
    box((0,0,-.12), (9,8,.24), velvet)
    for x, y, angle in [(-.91,-1.27,.45), (.76,1.34,.08), (.96,1.16,.63)]:
        cyl((x,y,.026), .139,.048, ebony)
        ring((x,y,.048), .114,.011, brass)
        for a in range(4):
            t = a*pi/2 + angle
            cyl((x+.056*cos(t),y+.056*sin(t),.049), .015,.006, ivory)
    for s in (-1, 1):
        half = empty("Hoja", (0,0,.112-.033*s))
        profile = [(0,-.16), (.096,-.09), (.13,.07), (.112,.42),
                   (.058,1.07), (-.004,1.45), (-.014,.06)]
        verts = [(s*x,y,h) for h in (-.03,.03) for x,y in profile]
        n = len(profile)
        faces = [tuple(reversed(range(n))),tuple(range(n,2*n))]
        faces.extend((j,(j+1)%n,n+(j+1)%n,n+j) for j in range(n))
        mesh = bpy.data.meshes.new("Acero afilado")
        mesh.from_pydata(verts, [], [face if s==1 else tuple(reversed(face)) for face in faces])
        mesh.update()
        blade = bpy.data.objects.new("Hoja",mesh)
        sc.collection.objects.link(blade)
        finish(blade,steel,half,.009)
        arm = box((-s*.081,-.336,0), (.088,.72,.08), brass, .03, half)
        arm.rotation_euler[2] = -s*.255
        eye = ring((-s*.245,-.92,0), .206,.051, brass,half)
        eye.scale.y = 1.53
        for t, angle in [(1,.318), (9,.318), (22,.172), (29,-.014), (30,-.031),
                         (37,.047), (50,.073)]:
            frame(half,t,rot=(0,0,-s*angle))
        # The lower blade passes under the thread, the upper one over it.
        cord = empty("Cabo", (0,.81,.112))
        for strand in range(3):
            curved = bpy.data.curves.new("Trenza", "CURVE")
            curved.dimensions = "3D"
            curved.bevel_depth = .019
            curved.bevel_resolution = 2
            line = curved.splines.new("POLY")
            line.points.add(239)
            for i, point in enumerate(line.points):
                angle = tau*strand/3 + s*.64*i
                point.co = (s*i*.012, .013*cos(angle), .013*sin(angle), 1)
            obj = bpy.data.objects.new("Hilo",curved)
            sc.collection.objects.link(obj)
            finish(obj,thread,cord)
        for t, dx, dy, h in [(1,0,0,.112), (28,0,0,.112), (33,.51,.08,.154),
                             (39,.68,.14,.032), (43,.71,.12,.064), (49,.72,.13,.032)]:
            frame(cord,t,(s*dx,.81+s*dy,h),(0,0,-dy*.5))
    cyl((0,0,.126), .096,.19, brass)
    cyl((0,0,.223), .067,.02, steel)
    box((0,0,.235), (.105,.015,.006), ebony,.002).rotation_euler.z = .6
    camera((.21,-1.54,4.59), (0,.04,.14), 48, 2.2)
    light((-1.67,.43,2.4), (0,.45,.1), 134, (.52,2.15), cold)
    light((1.66,1.78,1.27), (0,.65,.1), 174, (.36,1.5), warm)
    light((.03,-.21,3.54), (0,0,.12), 72, (.39,2), (1,.82,.59))


def cadena():
    # The left keeper is fixed. The right end follows the opening door.
    from math import sinh, cosh, asinh
    from mathutils import Quaternion
    paint = surface("Verde botella", (.025,.102,.091), .1,.43, (2,1,.13),.18)
    door = empty("Puerta", (4.4,0,0))
    box((-2.2,.085,0),(4.36,.17,8),paint,.016,door)
    for x in (-3.21,-.78):
        box((x,-.045,0),(.09,.077,7),oak,.009,door)
    box((-1.22,.13,0),(2.42,.26,8),oak,.008)
    box((-1.06,-.075,0),(.1,.15,8),ebony)
    box((0,3.8,0),(12,.25,12),oak)
    for i in range(-5,5):
        box((i*.52,3.57,0),(.08,.27,9),ebony)
    edge = -.81
    for x, parent in ((edge,None),(-4.16,door)):
        box((x,-.057,0),(.39,.11,.73),brass,.045,parent)
        for z in (-.258, .258):
            cyl((x,-.113,z),.052,.021,steel,parent,(pi/2,0,0))
            box((x,-.125,z),(.078,.006,.013),ebony,.003,parent).rotation_euler.y=.66
        cyl((x,-.242,0),.081,.269,brass,parent,(pi/2,0,0))
        ring((x,-.42,0),.077,.026,brass,parent,(pi/2,0,0))
    origin = Vector((edge,-.42,0))
    def end(angle):
        return Vector((4.4-4.16*cos(angle)+.42*sin(angle),
                       -4.16*sin(angle)-.42*cos(angle), 0))
    stop = .243
    length = (end(stop) - origin).length + .003
    links = []
    for i in range(12):
        ob = ring((0,0,0), .059, .0167, brass)
        ob.scale.x = 1.68
        ob.rotation_mode = "QUATERNION"
        links.append(ob)
    for t in range(1,55):
        u = max(0, min(1,(t-6)/28))
        angle = stop * (u*u*(3-2*u))
        if t > 34:
            angle -= .016*math.exp(-(t-34)*.17)*(1-cos((t-34)*.72))
        frame(door,t,rot=(0,0,angle))
        span = end(angle)-origin
        d = span.length
        axis = span.normalized()
        # Solve 2a sinh(d/2a) = chain length and sample at equal arc intervals.
        lo, hi = .1, 200
        for _ in range(30):
            a = (lo+hi)/2
            if 2*a*sinh(d/(2*a)) > length:
                lo = a
            else:
                hi = a
        for i,link in enumerate(links):
            x = a*asinh(length*((i+.5)/len(links)-.5)/a)
            z = a*(cosh(x/a)-cosh(d/(2*a)))
            frame(link,t,origin + (d/2+x)*axis + Vector((0,0,z)))
            tangent = axis + Vector((0,0,sinh(x/a)))
            link.rotation_quaternion = tangent.to_track_quat("X","Z") @ Quaternion((1,0,0), .44+pi/2*(i%2))
            link.keyframe_insert("rotation_quaternion", frame=t)
    camera((-1.31,-4.75,.84),(-.035,-.66,-.24),38,2.1)
    light((-1.77,-2.16,1.56), (0,-.3,0), 138, (1.3,1.53), cold)
    light((.93,2.79,1.35), (-.34,3.7,0), 455, (.39,1.2), warm)
    light((.33,1.49,.74), (-.08,-1.7,-.65), 114, (.36,1.78), warm)
    light((1.12,-2.7,.32), (0,-.45,0), 49, (.22,2), (1,.62,.44))


def render(make):
    make()
    for i in (range(1, 55) if mode == "full" else (1, 27, 54)):
        sc.frame_set(i)
        sc.render.filepath = str(out / f"{i:04d}.png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    render({"domino": domino, "corcho": corcho, "peonza": peonza, "piano": piano, "tijeras": tijeras, "cadena": cadena}[name])
