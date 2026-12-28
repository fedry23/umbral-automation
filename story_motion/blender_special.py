"""Original fixed-camera mechanical inserts. Blender 4.x, no third-party assets."""
import bpy, math, sys
from pathlib import Path
from mathutils import Vector
kind, folder = sys.argv[sys.argv.index("--")+1:]
folder=Path(folder); folder.mkdir(parents=True,exist_ok=True)
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
def mat(name,c,metal=0,rough=.45):
    m=bpy.data.materials.new(name);m.diffuse_color=(*c,1);m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=(*c,1);p.inputs['Metallic'].default_value=metal;p.inputs['Roughness'].default_value=rough
    nodes=m.node_tree.nodes; links=m.node_tree.links; noise=nodes.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=23;noise.inputs['Detail'].default_value=3
    bump=nodes.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.18;bump.inputs['Distance'].default_value=.055;links.new(noise.outputs['Fac'],bump.inputs['Height']);links.new(bump.outputs['Normal'],p.inputs['Normal'])
    return m
steel=mat('worn steel',(.25,.28,.29),.72); black=mat('dark iron',(.06,.075,.08),.65)
wood=mat('old oak',(.22,.105,.05)); red=mat('red enamel',(.4,.055,.035),.25)
floor=mat('weathered concrete',(.18,.19,.18)); brass=mat('dull brass',(.43,.29,.12),.65)
def box(n,loc,scale,m,bevel=.035):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=bpy.context.object;o.name=n;o.dimensions=scale;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.data.materials.append(m)
    mod=o.modifiers.new('rounded edges','BEVEL');mod.width=bevel;mod.segments=2;o.modifiers.new('normals','WEIGHTED_NORMAL');return o
def cyl(n,loc,r,depth,m,rotation=(0,0,0)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=40,radius=r,depth=depth,location=loc,rotation=rotation);o=bpy.context.object;o.name=n;o.data.materials.append(m);return o
def group(name,loc,parts):
    e=bpy.data.objects.new(name,None);bpy.context.collection.objects.link(e);e.location=loc;bpy.context.view_layer.update()
    for o in parts:
        w=o.matrix_world.copy();o.parent=e;o.matrix_world=w
    return e
def animate(o,loc=None,rot=None):
    if loc is not None:
        o.keyframe_insert('location',frame=1);o.location=loc;o.keyframe_insert('location',frame=13)
    if rot is not None:
        o.keyframe_insert('rotation_euler',frame=1);o.rotation_euler=rot;o.keyframe_insert('rotation_euler',frame=13)
    for fc in o.animation_data.action.fcurves:
        for k in fc.keyframe_points:k.interpolation='BEZIER'
box('support surface',(0,0,-.22),(6,6,.4),floor)
if kind=='tag':
    box('old green locker',(0,.52,1.35),(2.6,.60,2.7),mat('green paint',(.07,.17,.13),.25))
    box('door seam',(0,.20,1.36),(.04,.035,2.55),black)
    hook=cyl('short peg',(.26,.08,1.79),.07,.24,steel,(math.pi/2,0,0))
    p=[box('rectangular copper tag',(.26,-.12,1.41),(.31,.075,.63),brass)]
    for x,z in [(0.23,1.63),(.29,1.63)]:p.append(cyl('rivets',(x,-.17,z),.026,.03,black,(math.pi/2,0,0)))
    o=group('tag swivels on hook',(.26,-.12,1.79),p);animate(o,rot=(0,0,math.pi))
else:raise ValueError('unsupported mechanism')
scene=bpy.context.scene
scene.render.engine='CYCLES';scene.cycles.samples=8;scene.cycles.use_denoising=False
scene.render.resolution_x=360;scene.render.resolution_y=640;scene.render.resolution_percentage=100
scene.render.fps=6;scene.frame_start=1;scene.frame_end=14
scene.world.color=(.10,.10,.10)
def light(loc,power,size,color):
    bpy.ops.object.light_add(type='AREA',location=loc);a=bpy.context.object;a.data.energy=power;a.data.shape='DISK';a.data.size=size;a.data.color=color;a.rotation_euler=(Vector((0,0,.45))-a.location).to_track_quat('-Z','Y').to_euler()
light((-3,-3,4),460,3,(1,.79,.58));light((3,1,3),340,2,(.55,.72,1))
bpy.ops.object.camera_add(location=(3.1,-4.7,3.8));cam=bpy.context.object;cam.rotation_euler=(Vector((0,0,1.35))-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.type='ORTHO';cam.data.ortho_scale=3.7;scene.camera=cam
scene.render.image_settings.file_format='PNG';scene.render.filepath=str(folder/'frame-')
scene.render.threads_mode='FIXED';scene.render.threads=3
bpy.ops.render.render(animation=True)
