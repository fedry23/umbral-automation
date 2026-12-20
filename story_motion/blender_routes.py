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

red=surf('Terciopelo granate',(.062,.009,.012),(.31,.031,.048),.82,0,20,None,.29)
paper=surf('Papel fotográfico',(.29,.26,.23),(.85,.82,.73),.52,0,10)
yellow=surf('Trapo amarillo',(.20,.11,.015),(.68,.47,.12),.76,0,28,None,.34)
cobalt=surf('Pintura cobalto',(.006,.026,.13),(.035,.18,.52),.49,0,9,None,.12)
copper=surf('Cobre oxidado',(.12,.044,.014),(.52,.22,.062),.43,.68,10)

if kind=="ring":
 frame_room(nylon)
 cube('Banco de pino',(0,-.64,.01),(3.8,1.05,.14),wood[1],.035)
 cube('Dobladillo del saco',(0,.20,.034),(2.3,.24,.14),nylon,.061)
 bpy.ops.mesh.primitive_torus_add(major_radius=.241,minor_radius=.034,major_segments=38,minor_segments=11)
 ring=bpy.context.object;ring.name='Anillo que golpea el banco';ring.data.materials.append(brass)
 for i, f in enumerate((1,5,8,11,14,18,21,25,28)):
  y=(.12,-.19,-.28,-.20,-.28,-.20,-.28,-.23,-.27)[i]
  z=(.14,.28,.10,.23,.10,.21,.10,.12,.10)[i]
  freq(ring,f,(.19,y,z));rot(ring,f,(.48 if i%2==0 else .60,-.11+.056*i,i*.10))
elif kind=="cut-rope":
 frame_room(red)
 # Show only the pre-frayed join and the cut ends pulling apart; no person.
 left=empty('Extremo izquierdo');right=empty('Extremo derecho')
 for k,m in enumerate(fibers):
  d=bpy.data.curves.new('Fibra','CURVE');d.dimensions='3D';d.bevel_depth=.026;d.bevel_resolution=3
  for side,parent in ((-1,left),(1,right)):
   datum=d.copy();spl=datum.splines.new('POLY');spl.points.add(63);datum.materials.append(m)
   for i,pt in enumerate(spl.points):
    u=i/63;q=2*pi*(8*u+k/3)
    pt.co=(side*(.015+1.63*u), -side*.74*u+.032*cos(q),.13+.033*sin(q),1)
   o=bpy.data.objects.new('Fibra trenzada',datum);s.collection.objects.link(o);o.parent=parent
 for f,delta in [(1,0),(7,0),(12,.07),(17,.27),(22,.41),(28,.39)]:
  freq(left,f,(-delta,.15*delta,.06*sin(delta*9)));freq(right,f,(delta,-.14*delta,.04*sin(delta*9)))
 blade=cube('Navaja de acero',(.17,.57,.17),(.11,.70,.03),iron,.009)
 blade.rotation_euler.z=-.37
 for f,y in [(1,.81),(5,.50),(9,.29),(13,.08),(20,-.01),(28,-.01)]:
  freq(blade,f,(.14,y,.18))
elif kind=="wardrobe":
 frame_room('wall')
 # A free-standing timber door opens on its hinge in a snowy setting.
 cube('Umbral claro',(0,-1.62,.02),(4.2,1.1,.07),white)
 cube('Marco derecho',(1.0,0,.07),(.13,3.54,.20),wood[0])
 cube('Marco izquierdo',(-1.0,0,.07),(.13,3.54,.20),wood[0])
 cube('Dintel',(0,1.70,.07),(2.08,.14,.20),wood[0])
 cube('Negro al otro lado',(0,0,-.008),(1.85,3.29,.018),dark)
 pivot=empty('Bisagra del armario');pivot.location=(-.88,0,.15)
 cube('Puerta sobre bisagra',(.88,0,0),(1.77,3.29,.115),wood[2],.038,pivot)
 for x in (.32,1.39):cube('Listón de puerta',(x,0,.062),(.10,3.20,.04),wood[1],.016,pivot)
 bar('Base del pomo',(1.47,.05,.05),(1.47,.05,.16),.090,brass,pivot)
 sphere('Pomo',(1.47,.05,.175),.115,brass,pivot)
 for f,y in [(1,0),(6,0),(14,-.27),(21,-.54),(28,-.68)]:rot(pivot,f,(0,y,0))
else:raise ValueError(kind)

os.makedirs(folder,exist_ok=True)
s.render.filepath=os.path.join(folder,kind+"_");s.frame_start=1;s.frame_end=28
if mode=='test':
 s.frame_set(12);s.render.filepath=os.path.join(folder,kind+'_test.png');bpy.ops.render.render(write_still=True)
elif mode=='full':
 bpy.ops.render.render(animation=True)
