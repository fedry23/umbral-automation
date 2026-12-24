import bpy, math, sys, os, random
from mathutils import Vector
from math import sin, cos, pi
kind, folder, mode = sys.argv[sys.argv.index("--")+1:]
rng=random.Random(652)
bpy.ops.object.select_all(action="SELECT"); bpy.ops.object.delete(use_global=False)
s=bpy.context.scene
s.render.engine='CYCLES';s.cycles.samples=12;s.cycles.use_denoising=False;s.cycles.max_bounces=4;s.cycles.diffuse_bounces=2
s.cycles.use_adaptive_sampling=True;s.cycles.adaptive_threshold=.09
s.render.resolution_x=324;s.render.resolution_y=576;s.render.resolution_percentage=100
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

# Camera stays fixed; all silhouettes, contact and cast shadows come from meshes.
white=surf('Baldosa marfil',(.18,.17,.13),(.67,.63,.52),.47,0,10,None,.13)
black=surf('Baldosa antracita',(.012,.015,.017),(.054,.059,.063),.38,0,11,None,.11)
wall=surf('Yeso del vestíbulo',(.16,.18,.19),(.46,.45,.39),.72,0,8,None,.24)
steel=surf('Acero inoxidable',(.16,.18,.18),(.39,.45,.47),.36,.74,12,(1,6,1),.19)
pearl=surf('Nácar',(.26,.26,.23),(.86,.78,.62),.265,.23,7,None,.09)
blue=surf('Algodón azul',(.013,.029,.067),(.072,.145,.27),.78,0,40,None,.26)

def rot(o,f,angles):
 o.rotation_euler=angles;o.keyframe_insert(data_path='rotation_euler',frame=f)

def material_cube(n,p,d,m,b=.018):
 return cube(n,p,d,m,b)

def empty(name):
 o=bpy.data.objects.new(name,None)
 s.collection.objects.link(o)
 return o

def lobby():
 # The reference camera and the pitch of the checkerboard stay fixed.
 # Leave the shaft open below the grout. One row of separate rigid pieces falls.
 cube('Fondo del hueco',(0,0,-1.15),(7,12,.2),dark,0)
 for y in (-2.4,2.4):
  cube('Forjado',(0,y,-.55),(6,4.03,.96),dull,.006)
 for j in range(-4,6):
  for i in range(-3,4):
   tile=cube('Damero',(i*.76,j*.76,-.04),(.746,.746,.09),white if (i+j)%2==0 else black,.010)
   if j==0 and kind=='tile':
    delay=(i+1)%3*3
    for f,drop,pitch in [(1,0,0),(7+delay,0,0),(11+delay,.048,-.079),
                         (15+delay,.198,-.23),(19+delay,.532,-.38),(23+delay,1.35,-.65)]:
     freq(tile,f,(i*.76,0,-.04-drop))
     rot(tile,f,(pitch,0,0))
 for side in (-1,1):
  cube('Pared de entrada',(side*2.35,.8,1.20),(.29,8,2.50),wall)
  cube('Rodapié',(side*2.17,.8,.084),(.082,8,.16),black,.014)
  for y in (-1.8,0,1.8,3.6):
   cube('Pilastra',(side*2.13,y,1.4),(.17,.18,2.8),wall,.012)
 back=empty('Tabique y puerta')
 cube('Pared del fondo',(0,3.8,1.3),(4.5,.20,2.68),wall,.012,back)
 cube('Zócalo de granito',(0,3.655,.089),(4.5,.10,.175),black,.006,back)
 cube('Cerco',(.1,3.63,1.11),(1.67,.17,2.24),wood[0],.017,back)
 cube('Puerta al fondo',(.1,3.515,1.08),(1.50,.075,2.10),wood[1],.008,back)
 for z in (.48,1.49):
  cube('Panel rehundido',(.10,3.467,z),(1.21,.028,.76),wood[0],.022,back)
  cube('Cuarterón',(.10,3.446,z),(1.15,.026,.70),wood[2],.021,back)
 cube('Placa del picaporte',(.68,3.43,1.01),(.102,.054,.23),brass,.012,back)
 bar('Manilla',(.51,3.353,1.05),(.71,3.353,1.05),.032,brass,back)
 bar('Eje',(.68,3.36,1.05),(.68,3.45,1.05),.031,brass,back)
 cube('Protector',(.10,3.46,.17),(1.43,.04,.22),dull,.01,back)
 cube('Luz de emergencia',(.1,3.565,2.37),(.64,.138,.115),white,.012,back)
 cube('Mostrador',(-1.32,2.29,.49),(1.48,.57,.97),wood[1],.021)
 cube('Encimera',(-1.32,2.29,.99),(1.57,.65,.062),black,.012)
 for z in (.11,.82):
  cube('Junquillo',(-1.32,1.997,z),(1.45,.025,.023),brass,.005)
 for x in (-1.91,-1.45,-.99):
  cube('Listón',(x,1.997,.465),(.025,.025,.68),wood[4],.005)
 for k in range(3):
  cube('Carpetas',(-.95,2.32,1.034+.029*k),(.45,.32,.029),white if k==1 else dull,.005).rotation_euler.z=.12*k
 if kind=='wall':
  # One full tile of travel. The near desk and jamb shadows give scale.
  for f,y in [(1,0),(7,0),(12,-.075),(22,-.705),(25,-.76),(30,-.76)]:
   freq(back,f,(0,y,0))
  cam((0,-1.25,1.52),(0,2.49,.94),32)
 else:
  cam((.27,-3.18,2.16),(0,.48,.26),36)
 lamp('Luz de tubo',(-1.6,-1.52,2.78),(0,.6,0),184,(.55,.76,1),1.9)
 lamp('Luz del pasillo',(1.83,1.26,2.48),(.34,2.42,.51),116,(1,.72,.48),.82)
 lamp('Retorno sobre la junta',(-1,2.33,1.49),(0,-.12,0),32,(.55,.74,1),.85)

if kind in ('tile','wall'):
 lobby()
elif kind=="button":
 # Drum dimples are recessed, with a bright rolled lip and a dark floor.
 # A continuous fluted fabric mesh ends to the left of the trajectory.
 steel=surf('Acero satinado',(.085,.108,.13),(.44,.55,.65),.29,.82,8,(1,36,1),.033)
 pearl=surf('Concha',(.37,.45,.48),(.94,.82,.62),.19,.18,4,(1,2.4,1),.035)
 shader=pearl.node_tree.nodes.get('Principled BSDF')
 shader.inputs['Coat Weight'].default_value=.48
 if 'Iridescence Weight' in shader.inputs:shader.inputs['Iridescence Weight'].default_value=.72
 cube('Tambor metal',(0,0,-.082),(7,9,.16),steel,.018)
 def mesh(name,verts,faces,mat):
  data=bpy.data.meshes.new(name)
  data.from_pydata(verts,[],faces)
  data.update()
  obj=bpy.data.objects.new(name,data)
  s.collection.objects.link(obj)
  data.materials.append(mat)
  return obj
 vs=[];fs=[];holes=[]
 for j in range(-6,7):
  for i in range(-5,6):
   x=i*.29+(.135 if j%2 else 0);y=j*.31
   start=len(vs)
   for radius,z in ((.066,-.002),(.051,.008),(.045,.009),(.041,.002)):
    for n in range(24):
     a=n*pi/12
     vs.append((x+radius*cos(a),y+radius*sin(a),z))
   for k in range(3):
    off=start+k*24
    for n in range(24):
     a=off+n;b=off+(n+1)%24
     fs.append((a,b,b+24,a+24))
   holes.append(tuple(range(start+72,start+96)))
 plate=mesh('Embuticiones',vs,fs+holes,steel)
 plate.data.materials.append(dark)
 for face in plate.data.polygons:
  if face.index>=len(fs):face.material_index=1
  else:face.use_smooth=True
 vs=[];fs=[]
 for j in range(28):
  for i in range(81):
   u=i/80;v=j/27
   vs.append((-1.63+u-.31*v, .04+1.91*v+.047*sin(12*u),
              .089+.068*sin(22*u+1.8*v)+.013*sin(53*u+v)))
   if i*j:
    b=j*81+i
    fs.append((b-82,b-81,b,b-1))
 fabric=mesh('Manga azul',vs,fs,blue)
 for face in fabric.data.polygons:face.use_smooth=True
 fabric.modifiers.new('Dobladillo','SOLIDIFY').thickness=.015
 # A real broken edge and four bores. No black stickers on the shell.
 pivot=empty('Botón de nácar')
 bpy.ops.mesh.primitive_cylinder_add(vertices=96,radius=.294,depth=.086)
 disc=bpy.context.object;disc.name='Botón mellado';disc.data.materials.append(pearl)
 for x,y,r in [(x,y,.031) for x in (-.072,.072) for y in (-.072,.072)]+[(.302,-.064,.079),(0,0,.219)]:
  bpy.ops.mesh.primitive_cylinder_add(vertices=48,radius=r,depth=.26,location=(x,y,.152 if not x else 0))
  drill=bpy.context.object
  mod=disc.modifiers.new('Tallado','BOOLEAN');mod.operation='DIFFERENCE';mod.object=drill
  bpy.context.view_layer.objects.active=disc
  bpy.ops.object.modifier_apply(modifier=mod.name)
  bpy.data.objects.remove(drill,do_unlink=True)
 bevel=disc.modifiers.new('Pulido','BEVEL');bevel.width=.009;bevel.segments=3
 disc.modifiers.new('Normales','WEIGHTED_NORMAL')
 disc.parent=pivot
 # Ballistic flights, damped impacts. Solve for support after each rotation.
 # The lower edge may touch the rolled lip but never crosses the steel.
 for f in range(1,31):
  t=min((f-1)/24,1)
  travel=1-(1-t)**1.55
  x=-.275+.69*travel;y=.81-1.30*travel
  pitch=.52*(1-t)*cos(14*t)
  tilt=1.44*(1-t)**1.16*sin(10.3*t+.47)
  rot(pivot,f,(pitch,tilt,.25+4.85*travel))
  lift=0
  for a,b,h in ((1,9,.53),(9,16,.255),(16,21,.11),(21,25,.038)):
   if a<=f<=b:
    u=(f-a)/(b-a)
    lift=4*h*u*(1-u)
  low=min((pivot.rotation_euler.to_matrix()@v.co).z for v in disc.data.vertices)
  freq(pivot,f,(x,y,.009-low+lift))
 cam((.28,-1.32,3.95),(.04,.04,.05),54)
 lamp('Ventana fría',(1.50,-.76,2.15),(0,0,0),109,(.45,.73,1),1.04)
 lamp('Luz de lavandería',(-1.28,1.44,1.72),(0,0,0),161,(1,.69,.36),.84)
 lamp('Tubo reflejado',(.55,.36,3.23),(0,0,0),31,(.81,.91,1),1.02)
else:
 raise ValueError(f'Escena no registrada: {kind}')
os.makedirs(folder,exist_ok=True)
s.render.threads=7
s.render.fps=12
s.render.use_persistent_data=True
s.cycles.samples=5 if kind=='wall' else 6
s.cycles.max_bounces=2
s.cycles.diffuse_bounces=1
s.render.image_settings.compression=8
s.render.resolution_x,s.render.resolution_y=360,640
s.render.filepath=os.path.join(folder,kind+"_");s.frame_start=1;s.frame_end=30
if mode=='test':
 s.frame_set(14);s.render.filepath=os.path.join(folder,kind+'_test.png');bpy.ops.render.render(write_still=True)
elif mode=='full':
 bpy.ops.render.render(animation=True)
elif mode=='layers':
 sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
 from plates import capture
 capture(s,kind,folder,pivot if kind=='button' else None)
