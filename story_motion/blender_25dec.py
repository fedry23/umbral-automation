import bpy, math, sys, os, random
from mathutils import Vector
from math import sin, cos, pi
kind, folder, mode = sys.argv[sys.argv.index("--")+1:]
rng=random.Random(652)
bpy.ops.object.select_all(action="SELECT"); bpy.ops.object.delete(use_global=False)
s=bpy.context.scene
s.render.engine='CYCLES';s.cycles.samples=9;s.cycles.use_denoising=False;s.cycles.max_bounces=4;s.cycles.diffuse_bounces=2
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
 o=bpy.data.objects.new(name,None);s.collection.objects.link(o);return o

def polygon(n,points,z,mat,depth=.04,parent=None):
 mesh=bpy.data.meshes.new(n)
 N=len(points)
 verts=[(x,y,z+side*depth) for side in (-.5,.5) for x,y in points]
 faces=[tuple(range(N-1,-1,-1)),tuple(range(N,2*N))]
 faces += [(i,(i+1)%N,(i+1)%N+N,i+N) for i in range(N)]
 mesh.from_pydata(verts,[],faces);mesh.update()
 o=bpy.data.objects.new(n,mesh);s.collection.objects.link(o);o.data.materials.append(mat)
 if parent:o.parent=parent
 return o

def crescent(parent,pos,mat):
 x0,y0,z0=pos
 outside=[(.25*cos(t),.25*sin(t)) for t in (math.radians(a) for a in range(47,320,8))]
 inner=[(.085+.185*cos(t),.22*sin(t)) for t in (math.radians(a) for a in range(318,38,-8))]
 return polygon('Luna tallada',[(x+x0,y+y0) for x,y in outside+inner],z0,mat,.058,parent)

def bench(mat=wood[2]):
 for k in range(-5,6):
  cube('Tabla del fondo',(k*.61,0,-.085),(.60,8,.164),wood[(k+20)%5] if mat==wood[2] else mat,.018)

def frame_room(background='wood'):
 if background=='wood':bench()
 elif background=='tiles':
  cube('Base', (0,0,-.21),(7,10,.29),black)
  for y in range(-5,6):
   for x in range(-4,5):cube('Azulejo',(x*.52,y*.52,-.04),(.513,.512,.082),white if (x+y)%2==0 else wall,.01)
 elif background=='wall':
  cube('Pared', (0,0,-.15),(8,12,.3),wall)
 else:
  cube('Fondo', (0,0,-.14),(8,12,.28),background)
 cam((.16,-.95,4.35),(0,0,.06),49)
 lamp('Candil cálido',(-1.6,.95,2.4),(0,0,0),120,(1,.69,.38),1.75)
 lamp('Ventana fría',(1.4,-1.2,2.24),(0,0,0),91,(.29,.50,1),1.2)

# Eight distinct original actions for the dated 28 Dec–1 Jan reserve.
s.cycles.samples=10;s.cycles.use_denoising=False
s.render.threads=2
green=surf('Verde termo',(.018,.056,.028),(.05,.21,.095),.39,.65,9)
ivory=surf('Plástico marfil',(.19,.17,.13),(.67,.62,.48),.46,0,9)
royal=surf('Plástico azul',(.009,.027,.10),(.032,.16,.60),.32,0,16)
red=surf('Arena granate',(.15,.012,.014),(.52,.047,.03),.86,0,42)
sponge=surf('Espuma amarilla usada',(.19,.103,.015),(.84,.59,.10),.85,0,65,None,.55)
water=surf('Agua oscura',(.025,.013,.008),(.09,.044,.02),.11,.1,8,None,.02)
cardboard=surf('Cartón marrón',(.10,.063,.029),(.38,.23,.10),.8,0,40)
thread=surf('Algodón verde oscuro',(.009,.042,.016),(.035,.19,.07),.88,0,52)
def fixed(loc,target,lens=45,col=(1,.76,.53)):
 cam(loc,target,lens)
 lamp('Luz de ventana',(-2,-2,3),target,240,col,2.3)
 lamp('Luz de relleno',(1.7,1.3,2.6),target,165,(.66,.77,1),2)
def torus(n,pos,major,minor,mat,parent=None):
 bpy.ops.mesh.primitive_torus_add(major_radius=major,minor_radius=minor,major_segments=40,minor_segments=10,location=pos)
 o=bpy.context.object;o.name=n;o.data.materials.append(mat)
 if parent:o.parent=parent
 return o
def cone(n,pos,r1,r2,depth,mat,parent=None):
 bpy.ops.mesh.primitive_cone_add(vertices=40,radius1=r1,radius2=r2,depth=depth,location=pos)
 o=bpy.context.object;o.name=n;o.data.materials.append(mat)
 if parent:o.parent=parent
 return o
def scale(o,f,xyz):o.scale=xyz;o.keyframe_insert(data_path='scale',frame=f)
def floor(m=wood[2]):cube('Superficie',(0,0,-.17),(9,9,.32),m,.025)
def cord_curve(n,points,r,mat):
 c=bpy.data.curves.new(n,'CURVE');c.dimensions='3D';c.bevel_depth=r;c.resolution_u=12
 spl=c.splines.new('POLY');spl.points.add(len(points)-1)
 for p,xyz in zip(spl.points,points):p.co=(*xyz,1)
 o=bpy.data.objects.new(n,c);s.collection.objects.link(o);o.data.materials.append(mat);return o

if kind=='termo':
 floor(wood[2]);fixed((2.3,-4.1,2.5),(0,0,.80),52)
 bar('Cuerpo verde',(0,0,.02),(0,0,1.15),.40,green)
 torus('Abolladura marcada',(.29,-.21,.36),.07,.012,dull)
 bar('Cuello metálico',(0,0,1.08),(0,0,1.38),.245,steel)
 for z in [1.17,1.22,1.27,1.32]:torus('Rosca de cuello',(0,0,z),.252,.018,steel)
 cap=empty('Tapón desenroscado')
 bar('Tapón negro',(0,0,0),(0,0,.25),.31,black,cap)
 for i in range(20):
  a=i*2*pi/20;g=cube('Estría',(.30*cos(a),.30*sin(a),.125),(.04,.04,.22),dull,.01,cap);g.rotation_euler.z=a
 for f,z,a in [(1,1.12,0),(5,1.12,0),(12,1.24,2.2),(21,1.43,5.1),(28,1.48,6.1)]:
  freq(cap,f,(0,0,z));rot(cap,f,(0,0,a))
elif kind=='polea':
 floor(wall);fixed((.2,-1.7,4.2),(0,0,.3),50)
 cube('Soporte taquilla',(0,0,.05),(1.9,3.8,.18),steel)
 pivot=empty('Polea');pivot.location=(0,.48,.21)
 torus('Aro marfil',(0,0,.14),.48,.085,ivory,pivot)
 bar('Buje',(0,0,.05),(0,0,.28),.13,ivory,pivot)
 for i in range(5):
  a=i*2*pi/5;bar('Radio',(0,0,.13),(.43*cos(a),.43*sin(a),.13),.06,ivory,pivot)
 strap=cube('Cinta desgastada',(.40,-.68,.22),(.17,1.62,.065),dark,.018)
 for f,a,length in [(1,0,1),(5,0,1),(14,-1.6,.68),(22,-3.3,.25),(28,-3.7,.17)]:
  rot(pivot,f,(0,0,a));scale(strap,f,(1,length,1));freq(strap,f,(.40,.1-.78*length,.22))
elif kind=='ficha':
 floor(wood[1]);fixed((1.6,-4.2,2.15),(0,0,.22),47)
 cube('Banco de vestuario',(0,0,.035),(2.8,1.13,.14),wood[3])
 chip=empty('Ficha azul que rebota')
 bar('Disco azul',(0,0,0),(0,0,.085),.25,royal,chip)
 torus('Bisel del disco',(0,0,.087),.185,.018,royal,chip)
 cube('Muesca oscura',(.23,.05,.083),(.07,.08,.019),black,.01,chip)
 for f,x,z,a in [(1,-.82,.38,.35),(7,-.51,.1,-.11),(11,-.23,.38,.25),(16,.03,.105,-.18),(20,.26,.23,.12),(24,.40,.093,0),(28,.41,.093,0)]:
  freq(chip,f,(x,0,z));rot(chip,f,(a,.15*a,a))
elif kind=='arena':
 floor(wood[0]);fixed((2.1,-4.6,2.3),(0,0,.87),52)
 # Glass hourglass: original double tapered mesh with clear surface and moving grains.
 glass=bpy.data.materials.new('Cristal transparente');glass.use_nodes=True
 p=glass.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=(.82,.89,.92,1);p.inputs['Transmission Weight'].default_value=1;p.inputs['Roughness'].default_value=.06;p.inputs['IOR'].default_value=1.45
 for z in (.12,1.57):bar('Base latón',(0,0,z-.045),(0,0,z+.045),.52,brass)
 for x,y in [(-.37,-.31),(.37,-.31),(-.37,.31),(.37,.31)]:bar('Pilar latón',(x,y,.17),(x,y,1.52),.027,brass)
 cone('Ampolla inferior',(0,0,.50),.40,.075,.65,glass)
 cone('Ampolla superior',(0,0,1.18),.075,.40,.65,glass)
 bottom=cone('Montículo inferior',(0,0,.24),.32,0,.24,red)
 top=cone('Montículo superior',(0,0,1.01),.035,.25,.23,red);top.scale=(.1,.1,.1)
 for f,k in [(1,0),(5,0),(14,.52),(28,1)]:
  scale(bottom,f,(1-.9*k,1-.9*k,1-.9*k));scale(top,f,(.12+.88*k,.12+.88*k,.12+.88*k))
 for i in range(18):
  g=sphere('Grano ascendente',(0,0,.4),.012+rng.random()*.008,red)
  x=.024*sin(i*1.7);y=.024*cos(i*1.7)
  phase=i/18
  for f in range(1,29):freq(g,f,(x,y,.45+((phase+(f-1)/18)%1)*.52))
elif kind=='esponja':
 floor(white);fixed((2,-4,2.0),(0,0,.28),51,col=(1,.83,.68))
 cube('Lavabo blanco',(0,0,.04),(2.3,1.45,.14),white,.12)
 curve=cord_curve('Grieta',[(.2,-.48,.113),(.15,-.1,.114),(.27,.23,.115),(.17,.48,.115)],.009,water)
 sp=cube('Esponja vieja',(0,-.10,.26),(1.12,.62,.30),sponge,.12)
 for f,k in [(1,1),(4,1),(12,1.5),(22,2.1),(28,2.02)]:
  scale(sp,f,(1+.05*(k-1),1+.06*(k-1),k));freq(sp,f,(0,-.1,.112+.15*k))
 for i in range(7):
  d=sphere('Gota oscura',(.55+i*.068,-.16,.13),.035,water)
  for f,k in [(1,.01),(10,.01),(12+i*2,1),(28,1)]:scale(d,f,(k,k,.5*k))
elif kind=='pendulo':
 floor(wood[0]);fixed((.15,-.82,4.6),(0,0,.10),46)
 cube('Caja reloj',(0,.0,.04),(1.9,3.65,.18),wood[1],.07)
 bar('Cara fija',(0,1.12,.14),(0,1.12,.19),.54,ivory)
 bar('Manecilla fija',(0,1.12,.215),(0,1.52,.215),.026,black)
 bar('Manecilla corta',(0,1.12,.217),(.29,1.01,.217),.034,black)
 pivot=empty('Péndulo');pivot.location=(0,.44,.28)
 bar('Varilla de péndulo',(0,0,0),(0,-1.18,0),.026,brass,pivot)
 bar('Disco de latón',(0,-1.18,-.045),(0,-1.18,.045),.25,brass,pivot)
 for f,a in [(1,0),(5,0),(10,.30),(17,-.45),(23,.58),(28,-.43)]:rot(pivot,f,(0,0,a))
elif kind=='carrete':
 floor(cardboard);fixed((1.6,-3.3,3.4),(0,0,.32),53)
 cube('Caja abierta',(0,.0,.018),(2.7,2.2,.06),cardboard)
 for x in (-1.36,1.36):cube('Pared cartón',(x,0,.23),(.07,2.2,.46),cardboard)
 spool=empty('Carrete de madera')
 for z in (.10,.51):bar('Brida de madera',(0,0,z-.035),(0,0,z+.035),.33,wood[3],spool)
 bar('Núcleo',(0,0,.10),(0,0,.50),.17,wood[3],spool)
 for z in [i*.019+.15 for i in range(17)]:torus('Vuelta de hilo',(0,0,z),.25,.017,thread,spool)
 line=empty('Hilo que sale del carrete')
 bar('Tramo de hilo',(0,0,.065),(.94,-.63,.065),.018,thread,line)
 line.location=(.20,0,.08)
 for f,a,k in [(1,0,.06),(5,0,.06),(12,-4,.37),(22,-9,.82),(28,-11,1)]:
  rot(spool,f,(0,0,a));scale(line,f,(k,k,1));freq(spool,f,(-.05*k,.04*k,0))
elif kind=='plomada':
 floor(wall);fixed((.60,-.72,5.1),(.60,0,.13),38,col=(1,.64,.40))
 cube('Viga de madera',(0,1.34,.08),(2.8,.32,.28),wood[2])
 torus('Círculo de lápiz',(0,-1.0,.008),.19,.010,dark)
 pivot=empty('Peso y cuerda');pivot.location=(0,1.13,.28)
 bar('Cordón',(0,0,0),(0,-1.67,0),.017,ivory,pivot)
 tip=cone('Peso latón',(0,-1.78,0),.17,.025,.32,brass,pivot);tip.rotation_euler.x=pi/2
 for f,a in [(1,.0),(5,.03),(12,.36),(21,.91),(28,1.10)]:rot(pivot,f,(0,0,a))
else:raise ValueError(kind)
os.makedirs(folder,exist_ok=True)
s.render.filepath=os.path.join(folder,kind+"_");s.frame_start=1;s.frame_end=28
if mode=='test':
 s.frame_set(16);s.render.filepath=os.path.join(folder,kind+'_test.png');bpy.ops.render.render(write_still=True)
elif mode=='full':bpy.ops.render.render(animation=True)
