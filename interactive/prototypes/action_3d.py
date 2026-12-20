import bpy, math, sys, os, random
from mathutils import Vector
from math import sin, cos, pi
kind, folder, mode = sys.argv[sys.argv.index("--")+1:]
rng=random.Random(652)
bpy.ops.object.select_all(action="SELECT"); bpy.ops.object.delete(use_global=False)
s=bpy.context.scene
s.render.engine='CYCLES';s.cycles.samples=14;s.cycles.use_denoising=False;s.cycles.max_bounces=4;s.cycles.diffuse_bounces=2
s.cycles.use_adaptive_sampling=True;s.cycles.adaptive_threshold=.09
s.render.resolution_x=360;s.render.resolution_y=640;s.render.resolution_percentage=100
s.render.threads_mode='FIXED';s.render.threads=4
s.render.fps=12
s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB'
s.world.color=(.02,.024,.033)
s.view_settings.view_transform='AgX';s.view_settings.exposure=-.25

def surf(name,c1,c2,rough=.52,metal=0,scale=12,grain=None,bump=.18):
 m=bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*c2,1)
 nodes=m.node_tree.nodes;L=m.node_tree.links.new
 p=nodes.get('Principled BSDF');p.inputs['Roughness'].default_value=rough;p.inputs['Metallic'].default_value=metal
 uv=nodes.new('ShaderNodeTexCoord');tex=nodes.new('ShaderNodeTexNoise');tex.inputs['Scale'].default_value=scale
 tex.inputs['Detail'].default_value=3.4;tex.inputs['Roughness'].default_value=.73
 if grain:
  vec=nodes.new('ShaderNodeVectorMath');vec.operation='MULTIPLY';vec.inputs[1].default_value=grain
  L(uv.outputs['Generated'],vec.inputs[0]);L(vec.outputs[0],tex.inputs['Vector'])
 else:L(uv.outputs['Generated'],tex.inputs['Vector'])
 ramp=nodes.new('ShaderNodeValToRGB')
 ramp.color_ramp.elements[0].position=.24;ramp.color_ramp.elements[0].color=(*c1,1)
 ramp.color_ramp.elements[1].position=.78;ramp.color_ramp.elements[1].color=(*c2,1)
 L(tex.outputs['Fac'],ramp.inputs[0]);L(ramp.outputs['Color'],p.inputs['Base Color'])
 b=nodes.new('ShaderNodeBump');b.inputs['Strength'].default_value=bump;b.inputs['Distance'].default_value=.08
 L(tex.outputs['Fac'],b.inputs['Height']);L(b.outputs['Normal'],p.inputs['Normal'])
 return m

wood=[surf(f'Pino {k}',(.024*k,.010*k,.004*k),(.22*k,.089*k,.027*k),.70,0,9,(13,1.3,1),.31)
      for k in (.68,.82,1,1.18,1.34)]
iron=surf('Hierro bruñido',(.041,.045,.045),(.29,.30,.29),.43,.78,11,None,.24)
dull=surf('Hierro antiguo',(.021,.017,.013),(.16,.15,.13),.57,.69,9,None,.25)
brass=surf('Latón gastado',(.08,.034,.01),(.40,.16,.034),.44,.65,9,None,.22)
fibers=[surf(f'Yute {i}',(.13*i,.069*i,.012*i),(.66*i,.36*i,.075*i),.76,0,64,None,.3)
        for i in (.74,.94,1.13)]
nylon=surf('Nailon musgo',(.007,.017,.009),(.049,.110,.050),.64,0,44,(1.8,1,2),.23)
dark=surf('Hueco negro',(.002,.003,.003),(.009,.011,.010),.88,0,9)

def cube(n,pos,dims,mat,b=.028,parent=None):
 bpy.ops.mesh.primitive_cube_add(size=1,location=pos)
 o=bpy.context.object;o.name=n;o.dimensions=dims
 bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
 o.data.materials.append(mat)
 if b:
  bevel=o.modifiers.new('Borde gastado','BEVEL');bevel.width=b;bevel.segments=3
  o.modifiers.new('Normales de metal','WEIGHTED_NORMAL')
 if parent:o.parent=parent
 return o

def bar(n,start,end,r,mat,parent=None,verts=30):
 a,b=Vector(start),Vector(end);d=b-a
 bpy.ops.mesh.primitive_cylinder_add(vertices=verts,radius=r,depth=d.length,location=(a+b)/2)
 o=bpy.context.object;o.name=n;o.rotation_mode='QUATERNION'
 o.rotation_quaternion=d.to_track_quat('Z','Y');o.data.materials.append(mat)
 for p in o.data.polygons:p.use_smooth=len(p.vertices)==4
 bevel=o.modifiers.new('Borde desgastado','BEVEL');bevel.width=min(.016,.16*r);bevel.segments=3
 o.modifiers.new('Ponderación de normales','WEIGHTED_NORMAL')
 if parent:o.parent=parent
 return o

def sphere(n,pos,rad,mat,parent=None):
 bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8,radius=rad,location=pos)
 o=bpy.context.object;o.name=n;o.data.materials.append(mat)
 for p in o.data.polygons:p.use_smooth=True
 if parent:o.parent=parent
 return o

def lamp(n,pos,target,strength,col,size):
 d=bpy.data.lights.new(n,'AREA');d.energy=strength;d.color=col;d.shape='DISK';d.size=size
 o=bpy.data.objects.new(n,d);s.collection.objects.link(o);o.location=pos
 o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
 return o

def cam(loc,target,lens):
 d=bpy.data.cameras.new('Macro');o=bpy.data.objects.new('Macro',d);s.collection.objects.link(o)
 s.camera=o;o.location=loc;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
 d.lens=lens;d.dof.use_dof=True;d.dof.focus_distance=(o.location-Vector(target)).length;d.dof.aperture_fstop=5.6

def freq(o,k,loc):
 o.location=loc;o.keyframe_insert(data_path='location',frame=k)
def screws(x1,x2,y,z,material,parent=None):
 for x in (x1,x2):
  for j in (y-.12,y+.12):
   bar('Cabeza de tornillo',(x,j,z-.005),(x,j,z+.025),.067,material,parent,16)
   q=cube('Ranura', (x,j,z+.026),(.086,.015,.004),dark,.002,parent)
   q.rotation_euler.z=rng.uniform(-1.3,1.3)

if kind=='bolt':
 # Vertical door assembled on the XY plane. The slight diagonal is camera orientation,
 # not movement: the camera is fixed throughout.
 for j in range(10):
  x=(j-4.5)*.81
  if abs(x)<.41: continue
  cube('Tabla de puerta',(x,0,-.15),(.784,9,.23),wood[j%5],.034)
 cube('Montante izquierdo',(-3.1,0,-.02),(.31,9,.33),wood[1])
 cube('Montante derecho',(3.0,0,-.03),(.33,9,.34),wood[2])
 cube('Hoja izquierda',(-.41,0,-.14),(.755,9,.24),wood[2])
 cube('Hoja derecha',(.42,0,-.14),(.76,9,.24),wood[0])
 # A narrow dark seam extends up and down behind the moving latch.
 cube('Quicio oscuro',(0,0,-.18),(.10,9,.07),dark,.004)
 y=.04
 cube('Placa principal',(-.65,y,.025),(1.60,.55,.13),dull,.06);screws(-1.32,-.02,y,.095,iron)
 cube('Placa del recibidor',(.76,y,.024),(.97,.54,.128),dull,.064);screws(.40,1.09,y,.092,iron)
 z=.226
 # Fixed jaws below and above the cylindrical moving bolt, interrupted at the visible seam.
 for x in (-1.0,-.37,.46,.74):
  cube('Pie de guía',(x,y,.126),(.21,.39,.09),iron)
  for dy in (-.171,.171):cube('Oreja guía',(x,y+dy,.207),(.21,.086,.25),iron,.035)
  bar('Puente de guía',(x-.105,y-.154,.29),(x+.105,y-.154,.29),.063,iron)
  bar('Puente de guía',(x-.105,y+.154,.29),(x+.105,y+.154,.29),.063,iron)
 mover=bpy.data.objects.new('Pestillo que se retrae',None);s.collection.objects.link(mover)
 bar('Pasador macizo',(-1.45,y,z),(1.00,y,z),.110,iron,mover)
 for x in (-1.40,.89):bar('Faja del pasador',(x-.041,y,z),(x+.041,y,z),.128,dull,mover)
 # Distinct hand-free action: the grip swings up slightly before the metal bar snaps back.
 bar('Cuello de agarre',(-.58,y,z),(-.58,y,.47),.081,brass,mover)
 bar('Asidero',(-.58,y-.06,.46),(-.58,y+.43,.47),.076,iron,mover)
 sphere('Pomo',(-.58,y+.43,.47),.110,brass,mover)
 for frame, x in [(1,0),(8,0),(12,-.081),(15,-.13),(22,-.76),(26,-.92),(29,-.89),(49,-.89)]:
  freq(mover,frame,(x,0,0))
 cam((.5,-1.03,5.75),(-.21,.13,.16),43)
 lamp('Candil cálido',(-2.2,1.55,2.1),(0,0,0),140,(1,.56,.27),2.1)
 lamp('Raya azul',(2.2,-1.22,1.72),(.1,0,0),107,(.30,.53,1),1.25)
 lamp('Relleno difuso',(.3,1,3.8),(0,0,.1),23,(1,.83,.68),2.4)
else:
 # Rope: projected sag changes to a straight, taut line. Three braided strands
 # share a physical centerline; there is no camera move or cross-fade.
 for i in range(-5,6):
  cube('Tabla del banco',(i*.57,0,-.09),(.55,8,.17),wood[(i+20)%5],.025)
 # A rolled edge of green fabric, opening in deep shadow around the rope entry.
 cube('Nailon al fondo',(-.95,1.41,.054),(1.10,1.22,.13),nylon,.061)
 cube('Rasgado negro',(-1.02,1.04,.126),(.72,.22,.07),dark,.04)
 for i in range(7):
  x=-1.42+.127*i
  w=bar('Pliegue del borde',(x,.90,.137),(x+.1,.87,.163),.07,nylon)
 def coords(slack,phase, strand):
  pts=[]
  for j in range(152):
   u=j/151
   x=-1.05+2.18*u + (.62-.62*slack)*u
   y= 1.06-2.27*u + .73*slack*sin(pi*u)+.07*sin(3*pi*u+phase)*(1-slack)*sin(pi*u)
   z=.15+.12*slack*sin(pi*u)+.10*(1-slack)*sin(pi*u)
   # Wind each braid around the curve. Axis lies mostly on the timber plane.
   twist=2*pi*(18*u+strand/3)+.12*sin(2*pi*u)
   pts.append((x+.027*cos(twist),y+.025*cos(twist),z+.035*sin(twist)))
  return pts
 def apply_interpolation(points):
  # Natural pull, a short recoil, then a firm stop.
  if points<9:return 1.
  if points<26:return max(0,1-(points-9)/17)**1.35
  return .11*math.exp(-(points-26)/7)*abs(sin((points-26)*.65))
 curves=[]
 for i, mat in enumerate(fibers):
  d=bpy.data.curves.new('Fibra trenzada','CURVE');d.dimensions='3D';d.resolution_u=1
  d.bevel_depth=.037;d.bevel_resolution=3
  spl=d.splines.new('POLY');spl.points.add(151);d.materials.append(mat)
  o=bpy.data.objects.new('Trenza '+str(i),d);s.collection.objects.link(o);curves.append(spl)
 def change(scene):
  for k, spline in enumerate(curves):
   for pt,xyz in zip(spline.points,coords(apply_interpolation(scene.frame_current),scene.frame_current*.48,k)):
    pt.co=(*xyz,1)
 bpy.app.handlers.frame_change_pre.append(change)
 change(s)
 cam((.09,-1.14,5.1),(.03,.06,.12),49)
 lamp('Luz de refugio',(-1.64,.72,2.45),(0,.2,0),148,(1,.56,.24),1.75)
 lamp('Nieve por la ventana',(1.58,-.88,2.45),(.4,-.4,0),93,(.34,.53,1),1.4)
 lamp('Sombra baja',(0,2.2,2.3),(0,0,.10),24,(.75,.65,.49),1.2)

os.makedirs(folder,exist_ok=True)
s.render.filepath=os.path.join(folder,kind+"_")
s.frame_start=1;s.frame_end=36
if mode=='test':
 s.frame_set(9);s.render.filepath=os.path.join(folder,kind+'_test.png');bpy.ops.render.render(write_still=True)
elif mode=='full':
 bpy.ops.render.render(animation=True)
