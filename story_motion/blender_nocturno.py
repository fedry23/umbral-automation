"""Re-light the existing ten mechanisms in Cycles. No image planes or external assets.

blender -b -t 4 -P story_motion/blender_nocturno.py -- esponja /tmp/renders preview
Use 'full' for 28 numbered PNGs at 12 fps, or 'preview' for start/middle/end.
"""
import math
from pathlib import Path
import runpy
import sys
import bpy
from mathutils import Vector

kind, destination, mode = sys.argv[sys.argv.index("--") + 1:]
folder = Path(destination).resolve() / kind
folder.mkdir(parents=True, exist_ok=True)
old = kind in {"esponja", "pendulo", "carrete", "plomada"}
source = "blender_25dec.py" if old else "blender_editorial.py"
saved = sys.argv
try:
    sys.argv = ["blender", "--", kind, str(folder)] + (["setup"] if old else [])
    kit = runpy.run_path(str(Path(__file__).with_name(source)))
finally:
    sys.argv = saved

scene = bpy.context.scene
objects = bpy.data.objects
for ob in list(scene.objects):
    if ob.type in ("LIGHT", "CAMERA"):
        objects.remove(ob, do_unlink=True)
scene.world.use_nodes = False
scene.world.color = (.003, .005, .008)
scene.render.threads = 4
scene.render.resolution_x, scene.render.resolution_y = 405, 720
scene.render.fps = 12
scene.cycles.samples = 8
scene.cycles.max_bounces = 3
scene.cycles.use_denoising = False
scene.cycles.use_adaptive_sampling = True
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.view_settings.exposure = -.28
scene.frame_start, scene.frame_end = 1, 28
if not old:
    # Preserve the physical path but sample the moving object at 12 fps.
    for obj in scene.objects:
        if obj.animation_data:
            for curve in obj.animation_data.action.fcurves:
                for key in curve.keyframe_points:
                    key.co.x = 2 * key.co.x - 1
                curve.update()

# Use close perspectives, including the contact surface and the end of travel.
views = {
    "esponja": ((1.31, -3.27, 1.35), (.055, -.18, .29), 58),
    "pendulo": ((.06, -.69, 4.65), (0, .08, .20), 44),
    "carrete": ((1.55, -2.19, 2.45), (.24, -.1, .30), 54),
    "plomada": ((.88, -.6, 4.9), (.77, .03, .15), 39),
    "bookend": ((1.45, -4.85, 1.72), (.15, -.14, .56), 39),
    "lever": ((1.48, -3.2, 1.82), (.43, 0, .89), 49),
    "wedge": ((.96, -4.7, .60), (.07, -.26, .20), 38),
    "shutter": ((1.16, -4.6, 3.65), (0, .06, .52), 43),
    "drawer": ((1.3, -4.7, 4.7), (0, -.78, .82), 44),
    "roller": ((2.23, -4.12, 2.28), (.08, 0, .36), 36),
}
position, target, lens = views[kind]
bpy.ops.object.camera_add(location=position)
cam = scene.camera = bpy.context.object
cam.rotation_euler = (Vector(target) - cam.location).to_track_quat("-Z", "Y").to_euler()
cam.data.lens = lens
cam.data.dof.use_dof = True
cam.data.dof.focus_distance = (cam.location - Vector(target)).length
cam.data.dof.aperture_fstop = 1.1

def lamp(pos, watts, size, color, aim=target):
    bpy.ops.object.light_add(type="AREA", location=pos)
    light = bpy.context.object
    light.data.energy = watts
    light.data.shape = "RECTANGLE"
    light.data.size, light.data.size_y = size
    light.data.color = color
    light.rotation_euler = (Vector(aim) - light.location).to_track_quat("-Z", "Y").to_euler()

def streaks(material, scale, dark=.09):
    """Use the existing base pigment, modulated by wood grain or worn paint."""
    nodes, link = material.node_tree.nodes, material.node_tree.links.new
    shader = nodes.get("Principled BSDF")
    color = shader.inputs["Base Color"]
    source = color.links[0].from_socket if color.is_linked else None
    vec = nodes.new("ShaderNodeVectorMath")
    vec.operation = "MULTIPLY"
    vec.inputs[1].default_value = scale
    link(nodes.new("ShaderNodeTexCoord").outputs["Generated"], vec.inputs[0])
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 5
    noise.inputs["Detail"].default_value = 6
    noise.inputs["Roughness"].default_value = .72
    link(vec.outputs[0], noise.inputs[0])
    ramp = nodes.new("ShaderNodeValToRGB")
    lo, hi = ramp.color_ramp.elements
    lo.position, hi.position = .34, .67
    lo.color, hi.color = (dark, dark, dark, 1), (1.35, 1.35, 1.35, 1)
    link(noise.outputs["Fac"], ramp.inputs[0])
    multiply = nodes.new("ShaderNodeMixRGB")
    multiply.blend_type = "MULTIPLY"
    multiply.inputs[0].default_value = 1
    if source:
        link(source, multiply.inputs[1])
    else:
        multiply.inputs[1].default_value = color.default_value
    link(ramp.outputs[0], multiply.inputs[2])
    link(multiply.outputs[0], color)

cold, gold = (.43, .69, 1), (1, .57, .25)
if kind == "pendulo":
    cube, bar = kit["cube"], kit["bar"]
    wood, brass, black = kit["wood"], kit["brass"], kit["dark"]
    # Recessed pendulum compartment and a fixed indexed dial.
    cube("Caja en sombra", (0, -.68, .148), (1.62, 2.02, .014), black, .006)
    for x in (-.845, .845):
        cube("Montante", (x, 0, .16), (.135, 3.65, .18), wood[2], .018)
        cube("Filete", (x * .92, 0, .245), (.015, 3.65, .015), brass, .003)
    for y in (-1.71, .425, 1.74):
        cube("Moldura", (0, y, .161), (1.84, .12, .15), wood[2], .023)
    kit["torus"]("Bisel de esfera", (0, 1.12, .182), .56, .035, brass)
    bar("Eje", (0, 1.12, .22), (0, 1.12, .27), .043, brass)
    for j in range(60):
        a = j * math.pi / 30
        tick = cube("Minuto", (.474*math.sin(a), 1.12+.474*math.cos(a), .195),
                    (.016 if j % 5 == 0 else .006, .081 if j % 5 == 0 else .023, .006), black, .001)
        tick.rotation_euler.z = -a
    pivot = objects["Péndulo"]
    kit["torus"]("Aro", (0, -1.18, .049), .225, .012, brass, pivot)
    kit["torus"]("Centro", (0, -1.18, .049), .041, .009, brass, pivot)
    lamp((-2, .8, 1.2), 94, (.4, 1.9), gold)
    lamp((1.7, -.7, 1.3), 34, (.24, 2), cold)
    lamp((0, .7, 3.6), 19, (1.2, 2.1), (1, .79, .53))
elif kind == "esponja":
    # Cracked glazed rim, basin recess and faucet. Replace the old row of beads
    # with a growing connected trickle from a pore to the edge of the sink.
    cube, bar, curve = kit["cube"], kit["bar"], kit["cord_curve"]
    white, water, brass = kit["white"], kit["water"], kit["brass"]
    for obj in list(scene.objects):
        if obj.name.startswith(("Gota oscura", "Grieta", "Superficie", "Lavabo blanco")):
            objects.remove(obj, do_unlink=True)
    white.node_tree.nodes.get("Principled BSDF").inputs["Roughness"].default_value = .24
    cube("Borde", (0, -.06, -.044), (4.4, 1.01, .31), white, .072)
    cube("Pared lavabo", (0, -.10, -.58), (4.4, .9, .92), white, .07)
    cube("Azulejos", (0, 1.02, .63), (5, .15, 3.1), kit["black"], .012)
    curve("Grieta", [(.13,-.38,.113),(.23,-.464,.113),(.212,-.50,.111),
                     (.23,-.556,.07),(.238,-.567,-.01),(.208,-.567,-.18)], .005, water)
    bar("Grifo", (-.66,.35,.10), (-.66,.35,.76), .052, brass)
    curve("Caño", [(-.66+.23*(1-math.cos(a/20*math.pi)),.35,.76+.23*math.sin(a/20*math.pi))
                     for a in range(21)], .052, brass)
    bar("Boca",(-.2,.35,.715),(-.2,.35,.799),.066,brass)
    streaks(kit["sponge"], (12, 7, 4), .035)
    flow = curve("Agua", [(.22,-.428,.235),(.22,-.432,.17),(.211,-.437,.121),
                  (.23,-.464,.117),(.212,-.50,.114),(.23,-.552,.095),
                  (.244,-.572,.048),(.238,-.574,-.018),(.211,-.574,-.12),
                  (.215,-.574,-.25)], .014, water)
    flow.data.bevel_factor_end = 0
    flow.data.keyframe_insert(data_path="bevel_factor_end", frame=16)
    flow.data.bevel_factor_end = 1
    flow.data.keyframe_insert(data_path="bevel_factor_end", frame=28)
    lamp((1.64,.52,1.42), 60, (.5, .74), (.72,.86,1))
    lamp((-1.43,-.74,1.49), 23, (.31,1.45), (.96,.8,.55))
    lamp((.24,-2.16,.85), 13, (1.4,1.6), cold)
else:
    if kind == "carrete":
        bar = kit["bar"]
        bar("Agujero", (0,0,.54), (0,0,.547), .064, kit["dark"], objects["Carrete de madera"])
        for y in (-1.10,1.10):
            kit["cube"]("Pared de caja", (0,y,.35), (2.68,.04,.65), kit["cardboard"], .012)
        streaks(kit["cardboard"], (3, 5, 1))
    if kind == "plomada":
        # Floorboards and shadowy wall behind the beam.
        floor = objects["Superficie"]
        floor.data.materials[0] = kit["wood"][1]
        for j in range(-4, 5):
            kit["cube"]("Junta", (.42*j-.20, 0, -.007), (.008, 8, .006), kit["dark"], .001)
        weight = objects["Peso latón"]
        weight.rotation_euler.x = math.pi / 2
        kit["bar"]("Cuello", (0, -1.60, 0), (0, -1.67, 0), .078,
                   kit["brass"], objects["Peso y cuerda"])
    if not old:
        streaks(kit["wood"], (1.2, 2, 24))
        streaks(kit["floor"], (5, 5, 1))
        streaks(kit["steel"], (4, 9, 3), .16)
        if kind == "bookend":
            lamp((-.23,-1.23,1.08), 25, (.72,.33), (1,.79,.53))
            lamp((.81,-.44,1.14), 9, (.32,.48), cold)
            objects["bound volume.002"].data.materials[0] = kit["red"]
            kit["box"]("Lado oscuro", (0,.71,1), (6,.11,3.8), kit["wood"],.018)
            kit["box"]("Estante alto", (0,0,1.42), (6,1.4,.11), kit["wood"],.02)
            kit["box"]("Estante bajo", (0,0,-.84), (6,1.4,.11), kit["wood"],.02)
            objects["support surface"].hide_render = True
            for j in range(15):
                shade = ("black", "red", "wood")[j % 3]
                kit["box"]("Volumen",(-2+j*.24,0,2.1),(.21,.76,1.25),kit[shade],.022)
                kit["box"]("Tomo",(-2+j*.24,0,-.47),(.21,.76,.61),kit[shade],.022)
            for x in (-1.35, -1.11, -.87):
                for z in (.19, .245, .891, .95):
                    kit["box"]("Lomo", (x+.05,-.352,z), (.189,.01,.012), kit["brass"], .002)
            for y in (-.27,.20):
                kit["box"]("Surco", (.23,y,.111), (1.8,.016,.005),kit["black"],.002)
        if kind == "lever":
            objects["red handle"].hide_render = True
            objects["lever shaft"].hide_render = True
            group = objects["pivoting lever"]
            stem = kit["cyl"]("Eje de acero", (0,0,.48), .063, .91, kit["steel"])
            stem.parent = group
            handle = kit["cyl"]("Mango rojo", (0,0,.94), .117, .37, kit["red"])
            handle.parent = group
            bevel = handle.modifiers.new("Esmalte", "BEVEL")
            bevel.width, bevel.segments = .089, 7
            handle.modifiers.new('Normales', 'WEIGHTED_NORMAL')
            lamp((-.42,-1.60,1.66), 29, (1.3, .22), (.45,1,.62))
            for j in range(7):
                kit["cyl"]("Tubería",(-2+j*.68,1.2,1.3), .16, 5, kit["black"])
            kit["box"]("Guía", (.51,.0,.279), (1.39,.31,.025),kit["black"],.007)
            for x in (-.88,1.22):
                for y in (-.46,.46):
                    kit["cyl"]("Tornillo", (x,y,.29),.052,.035,kit["brass"])
            kit["box"]("Grasa",(.48,-.30,.285),(.10,.39,.01),kit["black"],.003)
        if kind == "wedge":
            lamp((-.32, .82, .15), 21, (2.8, .12), (.52,.75,1), (0,-.20,.04))
            lamp((-.40, -1.60, .46), 21, (.42,.81), (1,.84,.60), (0,-.23,.04))
            kit["box"]("Surco", (0,-.39,-.017), (5,.055,.006), kit["black"], .002)
        if kind == "shutter":
            # A real recessed shaft, left open when the hinged plate rises.
            objects["dark vent recess"].hide_render = True
            objects["support surface"].hide_render = True
            for x in (-2.97, 2.97):
                kit["box"]("Hormigón",(x,0,-.50), (4.0,12,1.43), kit["floor"],.02)
            for y in (-3.72, 3.52):
                kit["box"]("Hormigón",(0,y,-.50), (1.94,6,1.43),kit["floor"],.02)
                kit["cyl"]("Bisagra",(y/5.4,.53,.27),.075,.46,kit["black"],(0,math.pi/2,0))
            kit["box"]("Pozo", (0, -.10, -1.41), (2.15,1.6,.04), kit["black"],.02)
            for x in (-1.08,1.08):
                kit["box"]("Marco",(x,-.10,.22),(.19,1.62,.041),kit["black"],.008)
                for y in (-.77,.57):
                    kit["cyl"]("Remache",(x,y,.247),.038,.014,kit["steel"])
        if kind == "roller":
            for j in range(5):
                kit["box"]("Soporte",(-1.6+j*.86,1.49,.74),(.10,.09,1.60),kit["black"],.01)
            kit["box"]("Protección",(0,1.49,1.04),(6,.09,.07),kit["steel"],.01)
            # First contact of the paint stripe after half a revolution.
            mark = kit["box"]("Pintura", (-1 + .28*math.pi,0,.131), (.071,.65,.005),kit["red"],.001)
            mark.hide_render = True
            mark.keyframe_insert(data_path="hide_render",frame=11)
            mark.hide_render = False
            mark.keyframe_insert(data_path="hide_render",frame=12)
        if kind == "drawer":
            kit["box"]("Travesaño",(0,-.44,1.24),(2.12,.15,.25),kit["wood"],.018)
            for j in range(2):
                kit["box"]("Nivel",(0,.1,1.84+j*.63),(2.4,1.31,.61),kit["wood"],.022)
                kit["box"]("Tirador",(0,-.61,1.84+j*.63),(.45,.14,.12),kit["brass"],.022)
            lamp((-.5,-2,2), 38, (.5, .76), (1,.78,.53))
            for x in (-.95, .95):
                side = kit["box"]("Lateral", (x,0,.81),(.065,1,.43),kit["wood"],.012)
                side.parent = objects["sliding drawer"]
                side.location.y += .4
                side.location.z -= .75
            for x in (-.61, 0, .61):
                for y in (-.26, .06):
                    if x > .60 and y > 0:
                        continue
                    sample = kit["box"]("Muestra", (x,y,.70), (.30,.30,.05), kit["wood"],.008)
                    sample.parent = objects["sliding drawer"]
                    sample.location.y += .4
                    sample.location.z -= .75
    lamp((-1.6,.57,1.82), 92, (.58, 1.6), cold)
    lamp((2.35,-.84,1.53), 63, (.31, 1.46), gold)
    lamp((-.32,-2.9,1.85), 17, (1.2, 1.2), (.58,.72,1))
if old:
    for m in kit["wood"]:
        streaks(m, (1.3, 13, 2))
if kind not in {"esponja", "pendulo"}:
    scene.render.resolution_x, scene.render.resolution_y = 360, 640
    scene.cycles.samples = 7
if mode not in {"preview", "full"}:
    raise ValueError(mode)
for frame in (1, 14, 28) if mode == "preview" else range(1, 29):
    scene.frame_set(frame)
    scene.render.filepath = str(folder / f"{frame:04d}.png")
    bpy.ops.render.render(write_still=True)
