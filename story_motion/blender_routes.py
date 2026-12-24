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
 # The lower edge of the ring always rests above the plane of the wood.
 # A cuff behind the ring follows it. Three separate contacts, no clipping.
 cube('Banco de pino',(0,-.64,.01),(3.8,1.05,.14),wood[2],.035)
 cube('Dobladillo del saco',(0,.32,.034),(2.3,.24,.14),nylon,.061)
 cuff=empty('Pliegue del saco')
 top=surf('Sarga verde',(.009,.051,.035),(.064,.19,.107),.82,0,45,None,.20)
 for side in (-1,1):
  bar('Costura',(-1,side*.039+.33,.109),(1,side*.039+.33,.109),.007,fibers[0])
 bpy.ops.mesh.primitive_torus_add(major_radius=.241,minor_radius=.041,major_segments=64,minor_segments=16)
 ring=bpy.context.object;ring.name='Anillo sobre el pliegue';ring.data.materials.append(brass)
 ring.parent=cuff
 for face in ring.data.polygons:face.use_smooth=True
 for j in range(6):
  fold=sphere('Tela en tensión',((j-2.5)*.083,.315,-.059),1,top,cuff)
  fold.scale=(.091,.49-.009*abs(j-2),.043+.012*cos(5*j))
 lamp('Ribete del anillo',(.7,.47,1.09),(0,-.19,.13),37,(1,.78,.51),.46)
 for f,y,angle in [(1,.09,.38),(5,.09,.38),(8,-.25,.04),(11,.01,.37),
                   (14,-.25,.04),(17,.01,.37),(20,-.25,.04),(23,-.07,.27),(26,-.20,.12)]:
  freq(cuff,f,(.15,y,.133+.241*sin(angle)+.35*(y+.25)))
  rot(cuff,f,(angle,.02,0))
elif kind=="cut-rope":
 frame_room(red)
 for j in range(-5,6):
  cube('Raya de la alfombra',(0,j*.36,.003),(5,.051,.009),wood[1],.004)
 # Show only the pre-frayed join and the cut ends pulling apart; no person.
 left=empty('Extremo izquierdo');right=empty('Extremo derecho')
 for k,m in enumerate(fibers):
  d=bpy.data.curves.new('Fibra','CURVE');d.dimensions='3D';d.bevel_depth=.026;d.bevel_resolution=3
  for side,parent in ((-1,left),(1,right)):
   datum=d.copy();spl=datum.splines.new('POLY');spl.points.add(63);datum.materials.append(m)
   for i,pt in enumerate(spl.points):
    u=i/63;q=2*pi*(8*u+k/3)
    pt.co=(side*(.002+1.63*u), -side*.74*u+.032*cos(q),.069+.033*sin(q),1)
   o=bpy.data.objects.new('Fibra trenzada',datum);s.collection.objects.link(o);o.parent=parent
 # The halves meet until the blade reaches the twist.
 for f,delta in [(1,0),(11,0),(13,.05),(17,.39),(21,.34),(25,.37)]:
  freq(left,f,(-delta,.32*delta,.047*sin(delta*7)));freq(right,f,(delta,-.33*delta,.036*sin(delta*7)))
 for side,part in ((-1,left),(1,right)):
  for k in range(8):
   bar('Fibra suelta',(side*.053,.012*(k-4),.065),(-side*rng.uniform(.016,.09),rng.uniform(-.041,.041),rng.uniform(.035,.099)),.004,fibers[k%3],part,10)
 pivot=empty('Navaja del guarda');pivot.rotation_euler.z=-.42
 polygon('Hoja',[(-.068,.15),(-.068,-.49),(-.036,-.62),(.058,-.71),(.066,.15)],0,steel,.033,pivot)
 polygon('Filo',[(-.069,.14),(-.069,-.49),(-.036,-.62),(.058,-.71),(-.043,-.48),(-.039,.14)],.018,white,.004,pivot)
 cube('Mango',(0,.43,.01),(.208,.76,.116),wood[4],.045,pivot)
 cube('Virola',(0,.098,.01),(.217,.116,.135),brass,.019,pivot)
 for y in (.22,.67):
  bar('Remache',(0,y,.054),(0,y,.085),.036,steel,pivot)
 for f,y,z in [(1,.98,.28),(5,.98,.28),(10,.56,.14),(12,.33,.083),(15,.02,.061),(23,-.03,.057)]:
  freq(pivot,f,(.43*y,y,z))
 lamp('Luz de la hoja',(-.42,.6,1.9),(0,0,0),69,(.66,.82,1),.7)
elif kind=="seam":
 frame_room('wood')
 thread=surf('Hilo verde',(.009,.058,.032),(.085,.56,.178),.53,0,53)
 cube('Bajo del pantalón',(-.31,.84,.025),(1.96,1.19,.093),nylon,.052)
 cube('Dobladillo',(-.31,.29,.105),(1.96,.144,.084),nylon,.034)
 # As each stitch slips out of the hem, another length of thread falls to the floor.
 for i in range(11):
  x=-.82+i*.131
  stitch=bar('Puntada',(x,.23,.153),(x+.104,.33,.149),.015,thread)
  for f,z in [(4+i*2,.15),(6+i*2,.04)]:
   freq(stitch,f,(x+.052,.28,z))
 d=bpy.data.curves.new('Hebra','CURVE');d.dimensions='3D';d.bevel_depth=.019;d.bevel_resolution=4
 path=d.splines.new('POLY');path.points.add(149)
 for j,pt in enumerate(path.points):
  u=j/149
  pt.co=(-.81+1.35*u+.226*sin(17*u),.226-1.11*u-.096*sin(13*u),.029+.128*max(0,1-7*u),1)
 thread_obj=bpy.data.objects.new('Costura que se deshace',d)
 s.collection.objects.link(thread_obj);d.materials.append(thread)
 for f,v in [(1,.015),(4,.015),(26,1)]:
  d.bevel_factor_end=v;d.keyframe_insert(data_path='bevel_factor_end',frame=f)
 lamp('Luz sobre el hilo',(.08,-.5,1.2),(0,0,0),65,(.72,1,.91),1)
elif kind=="snow":
 frame_room(nylon)
 cube('Raja en la tela',(.02,-.64,.008),(.89,.095,.013),dark,.033)
 for side in (-1,1):
  cube('Nailon cortado',(.02,-.64+side*.072,.03),(.93,.078,.075),nylon,.024)
 for i in range(56):
  flake=sphere('Copo de nieve',(0,0,0),rng.uniform(.009,.043),paper)
  start=rng.uniform(-2,24);x=rng.uniform(-.346,.346)
  height=rng.uniform(.67,1.74);wind=rng.uniform(-.45,.45)
  for f in range(1,31):
   u=max(0,min(1,(f-start)/16))
   flake.scale=(min(1,u*7,(1-u)*7),)*3
   flake.keyframe_insert(data_path='scale',frame=f)
   freq(flake,f,(x+u*wind+.047*sin(u*8+i),-.64+u*height,.035+.28*u))
 lamp('Corte de luz',(.67,-.31,1.63),(0,0,0),71,(.42,.66,1),.64)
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
 # The hinge still opens in the same direction. Two real knots on the
 # threshold come into view along the moving edge, not just a black gap.
 for f,y in [(1,0),(6,0),(13,-.39),(21,-.78),(26,-1.02)]:rot(pivot,f,(0,y,0))
 for k in range(3):
  d=bpy.data.curves.new('Amarre','CURVE');d.dimensions='3D';d.bevel_depth=.023;d.bevel_resolution=2
  d.materials.append(fibers[k])
  line=d.splines.new('POLY');line.points.add(119)
  for j,pt in enumerate(line.points):
   t=j/119
   a=2*pi*(8*t+k/3)
   pt.co=(-.15+1.47*t,-1.09+.032*cos(a),.093+.026*sin(a),1)
  for x in (.38,.72):
   spline=d.splines.new('POLY');spline.points.add(139);spline.use_cyclic_u=True
   for j,pt in enumerate(spline.points):
    t=j*pi/70; a=2*pi*(j/13+k/3)
    pt.co=(x+.051*(sin(t)+2*sin(2*t))+.021*cos(a),-1.09+.054*(cos(t)-2*cos(2*t)),.1+.043*sin(3*t)+.024*sin(a),1)
  o=bpy.data.objects.new('Cuerda amarilla con dos nudos',d);s.collection.objects.link(o)
 lamp('Umbral helado',(.71,-1.36,.63),(.61,-1.09,.05),11,(.68,.82,1),.55)
else:raise ValueError(kind)

os.makedirs(folder,exist_ok=True)
s.render.filepath=os.path.join(folder,kind+"_");s.frame_start=1;s.frame_end=28
if mode=='test':
 s.frame_set(12);s.render.filepath=os.path.join(folder,kind+'_test.png');bpy.ops.render.render(write_still=True)
elif mode=='full':
 bpy.ops.render.render(animation=True)
elif mode=='layers':
 sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
 from plates import capture
 capture(s,kind,folder)
