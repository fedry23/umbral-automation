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
if kind=='bookend':
    box('oak shelf',(0,0,.03),(4,1.3,.16),wood)
    for j in range(3):box('bound volume',(-1.3+j*.24,0,.61),(.21,.7,1),[black,red,wood][j])
    p=[box('iron upright',(1,0,.54),(.14,.66,.9),black),box('iron foot',(1.16,0,.18),(.45,.66,.11),black)]
    o=group('sliding bookend',(1,0,.1),p);animate(o,loc=(-.64,0,.1))
elif kind=='lever':
    box('metal control housing',(0,0,.13),(2.65,1.3,.3),steel)
    cyl('pivot',(0,0,.4),.18,.34,brass,(math.pi/2,0,0))
    box('steel end stop',(1.02,0,.42),(.18,.46,.30),black)
    p=[box('lever shaft',(0,0,.91),(.11,.14,1.02),steel),box('red handle',(0,0,1.36),(.33,.31,.23),red)]
    o=group('pivoting lever',(0,0,.4),p);animate(o,rot=(0,1.30,0))
elif kind=='wedge':
    box('heavy timber door',(0,.10,1.15),(3,.22,1.8),wood)
    verts=[(-.65,-.25,0),(.65,-.25,0),(.65,.25,0),(-.65,.25,0),(.65,-.25,.19),(.65,.25,.19)]
    mesh=bpy.data.meshes.new('wedge');mesh.from_pydata(verts,[],[(0,1,2,3),(0,4,1),(3,2,5),(0,3,5,4),(1,4,5,2)]);mesh.update()
    o=bpy.data.objects.new('oak wedge',mesh);bpy.context.collection.objects.link(o);o.data.materials.append(wood);o.location=(-.45,-.12,.02);animate(o,loc=(.46,-.12,.02))
elif kind=='shutter':
    box('dark vent recess',(0,.1,.12),(2.2,1.5,.25),black)
    p=[box('steel flap',(0,-.12,.28),(2.02,1.26,.10),steel)]
    for j in range(5):p.append(box('raised rib',(0,-.60+j*.25,.35),(1.8,.04,.045),black))
    o=group('hinged vent flap',(0,.53,.27),p);animate(o,rot=(-1.12,0,0))
elif kind=='drawer':
    box('cabinet top',(0,.28,1.46),(2.4,1.5,.14),wood)
    box('cabinet bottom',(0,.28,.15),(2.4,1.5,.25),wood)
    for x in [-1.12,1.12]:box('cabinet side',(x,.28,.79),(.16,1.5,1.25),wood)
    box('cabinet back',(0,.96,.79),(2.2,.12,1.25),wood)
    box('lower front',(0,-.42,.37),(2.12,.15,.4),wood)
    p=[box('drawer front',(0,-.56,.86),(2.08,.16,.50),wood),box('drawer bottom',(0,-.13,.62),(1.96,.79,.1),wood),box('brass pull',(0,-.69,.86),(.45,.14,.12),brass)]
    o=group('sliding drawer',(0,-.4,.75),p);animate(o,loc=(0,-1.15,.75))
elif kind=='roller':
    box('steel track',(0,0,.06),(3.8,.9,.13),steel)
    for y in [-.48,.48]:box('track rail',(0,y,.15),(3.8,.08,.23),black)
    p=[cyl('steel roller',(-1,0,.39),.28,.65,steel,(math.pi/2,0,0)),box('red stripe',(-1,0,.66),(.07,.65,.025),red)]
    o=group('rolling cylinder',(-1,0,.39),p);animate(o,loc=(1,0,.39),rot=(0,2/.28,0))
else:raise ValueError('unsupported mechanism')
scene=bpy.context.scene
scene.render.engine='CYCLES';scene.cycles.samples=8;scene.cycles.use_denoising=False
scene.render.resolution_x=360;scene.render.resolution_y=640;scene.render.resolution_percentage=100
scene.render.fps=6;scene.frame_start=1;scene.frame_end=14
scene.world.color=(.10,.10,.10)
def light(loc,power,size,color):
    bpy.ops.object.light_add(type='AREA',location=loc);a=bpy.context.object;a.data.energy=power;a.data.shape='DISK';a.data.size=size;a.data.color=color;a.rotation_euler=(Vector((0,0,.45))-a.location).to_track_quat('-Z','Y').to_euler()
light((-3,-3,4),460,3,(1,.79,.58));light((3,1,3),340,2,(.55,.72,1))
bpy.ops.object.camera_add(location=(3.1,-4.7,3.8));cam=bpy.context.object;cam.rotation_euler=(Vector((0,0,.58))-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.type='ORTHO';cam.data.ortho_scale=5.8;scene.camera=cam
scene.render.image_settings.file_format='PNG';scene.render.filepath=str(folder/'frame-')
scene.render.threads_mode='FIXED';scene.render.threads=3
if __name__ == "__main__":
    bpy.ops.render.render(animation=True)
