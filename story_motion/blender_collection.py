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

if kind=="photo":
 frame_room(steel)
 cube('Frente de fotomatón',(0,1.42,.203),(2.4,2.13,.08),dull,.024)
 for x in (-.58,.58):
  bar('Tornillo',(x,.58,.235),(x,.58,.262),.04,iron)
  cube('Ranura',(x,.58,.264),(.052,.009,.005),dark,.001)
 cube('Boca negra',(0,.33,.079),(1.2,.19,.075),dark,.026)
 cube('Labio de metal',(0,.398,.198),(1.31,.10,.079),iron,.028)
 roll=empty('Tira de fotos que sale')
 cube('Papel',(0,0,.13),(.65,1.74,.026),paper,.012,roll)
 for i in range(4):
  y=.621-i*.41
  cube('Marco fotográfico',(0,y,.147),(.55,.38,.004),black,.01,roll)
  sphere('Cabello',(0,y+.045,.150),1,wood[0],roll).scale=(.124,.142,.002)
  sphere('Retrato',(0,y+.027-.018*(i==2),.153),1,paper,roll).scale=(.081,.105,.002)
  sphere('Hombros',(0,y-.139,.154),1,blue,roll).scale=(.195,.049,.002)
  cube('Bufanda en el papel',(.022,y-.09,.157),(.233,.058,.004),red,.007,roll).rotation_euler.z=.22
 for f,y in [(1,1.13),(4,1.13),(11,.56),(15,.49),(22,-.13),(27,-.41)]:freq(roll,f,(0,y,0))
elif kind in ("chairs","fold"):
 frame_room('tiles')
 # A real hinge/pivot on a square stool/metal chair. Rotation is independent of the set.
 if kind=='fold':cam((2.02,-2.56,2.62),(0,0,.68),47)
 else:cam((.12,-2.38,4.80),(0,.1,.52),49)
 for i in ((0,) if kind=='fold' else (-1,0,1)):
  body=empty(f"Silla {i}")
  body.location=(i*.70,abs(i)*.27,0)
  pivot=empty('Bisagra del asiento');pivot.parent=body;pivot.location=(0,.21,.65)
  mat=steel if kind=='fold' else dull
  for x in (-.23,.23):
   bar('Tubo posterior',(x,.23,.09),(x,.23,1.12),.037,mat,body)
   bar('Tubo delantero',(x,-.29,.05),(x,.18,.68),.040,mat,body)
  cube('Respaldo',(0,.222,.96),(.48,.16,.29),mat,.04,body)
  cube('Asiento',(0,-.23,-.025),(.49,.51,.069),mat,.04,pivot)
  if kind=='fold':
   bar('Taco rojo',(.23,-.29,.01),(.23,-.29,.09),.055,red,body)
   for f,x in [(1,-1.45),(5,-1.45),(9,-1.17),(20,.08),(24,.015),(30,0)]:rot(pivot,f,(x,0,0))
  else:
   for f,z in [(1,0),(7,0),(13,.08),(20,.26),(26,.29),(30,.29)]:rot(body,f,(0,0,z))
elif kind=="dog":
 # Glazed cobalt relief. Articulated limbs stay flush to the wall, with
 # separate depth planes to prevent the old coplanar black patches.
 frame_room('tiles')
 dog=empty('Galgo pintado')
 def ink(points,z=.022):
  return polygon('Esmalte',points,z,cobalt,.002,dog)
 ink([(-.43,.04),(-.39,.12),(-.21,.17),(.03,.16),(.23,.18),(.31,.09),
      (.24,-.05),(.12,-.09),(-.11,.005),(-.29,.018),(-.39,-.07)])
 ink([(.13,.12),(.25,.33),(.37,.32),(.46,.26),(.60,.23),(.57,.18),
      (.36,.18),(.28,.025)],.026)
 ink([(.28,.29),(.15,.37),(.22,.27)],.03)
 ink([(-.37,.12),(-.52,.045),(-.62,-.09),(-.73,-.125),(-.64,-.14),
      (-.58,-.12),(-.47,.012),(-.34,.04)],.025)
 sphere('Ojo',(.39,.256,.035),.016,paper,dog).scale.z=.09
 for side in (-1,1):
  for back in (False,True):
   z=.033+.006*side+.003*back
   leg=empty('Cadera' if back else 'Hombro')
   leg.parent=dog;leg.location=(-.33 if back else .203,.052,z)
   bar('Muslo',(0,0,0),(.04 if back else -.04,-.16,0),.044,cobalt,leg).scale.x=.16
   calf=empty('Corvejón')
   calf.parent=leg;calf.location=(.04 if back else -.04,-.16,0)
   bar('Caña',(0,0,0),(-.057 if back else .037,-.20,0),.024,cobalt,calf).scale.x=.21
   sphere('Pata',(-.02 if back else .068,-.21,0),1,cobalt,calf).scale=(.061,.026,.004)
   for f in range(1,28):
    a=2*pi*(max(f-4,0)/12+(.55 if back else 0)+side*.12)
    stride=min(1,(27-f)/3)
    rot(leg,f,(0,0,.81*sin(a)*stride))
    rot(calf,f,(0,0,max(0,cos(a))*stride*(1.12 if back else -1.31)))
 for f in range(1,28):
  u=max(0,(f-4)/23)
  freq(dog,f,(-.391+.778*u,.012+.058*sin(4*pi*u)**2,.011))
  dog.scale=(.72,.85,.82)
elif kind=="porthole":
 # A rising waterline behind a fixed chrome rim. The track is wiped into
 # condensation in two lobes, with a droplet following the low point.
 frame_room(steel)
 cam((0,-.01,4.35),(0,0,.02),47)
 mist=surf('Vaho',(.071,.115,.144),(.46,.53,.54),.35,.2,9,None,.04)
 clear=surf('Vidrio mojado',(.005,.017,.024),(.019,.062,.08),.18,.19,7,None,.025)
 wet=surf('Agua',(.008,.045,.086),(.072,.18,.235),.2,.39,12,(1,4,1),.064)
 bar('Goma',(0,0,.006),(0,0,.072),1.04,black,verts=120)
 bar('Cristal',(0,0,.071),(0,0,.091),.895,mist,verts=120)
 for r,depth,z,mat in [(1,.114,.135,steel),(.895,.034,.127,black),(.861,.013,.124,iron)]:
  bpy.ops.mesh.primitive_torus_add(major_radius=r,minor_radius=depth,major_segments=128,minor_segments=20,location=(0,0,z))
  rim=bpy.context.object;rim.data.materials.append(mat)
  for face in rim.data.polygons:face.use_smooth=True
 for i in range(42):
  x,y=rng.uniform(-.84,.84),rng.uniform(-.76,.78)
  if x*x+y*y<.69:
   sphere('Gota',(x,y,.094),rng.uniform(.005,.018),steel).scale=(1,1.42,.27)
 # Circular segment of water. Its ends track the inside of the porthole.
 vertices=[(.867*cos(pi+i*pi/96),.867*sin(pi+i*pi/96)) for i in range(97)]
 water=polygon('Agua tras el cristal',vertices,.1,wet,.004)
 for index in range(2):
  key=water.shape_key_add(name='Nivel')
  for side in (0,1):
   for j in range(97):
    a=pi+(.99 if not index else .152)+(pi-2*(.99 if not index else .152))*j/96
    key.data[side*97+j].co.xy=(.867*cos(a),.867*sin(a))
 for f,v in [(1,0),(4,0),(16,1),(30,1)]:
  key.value=v;key.keyframe_insert(data_path='value',frame=f)
 curve=bpy.data.curves.new('Trazo en el cristal','CURVE')
 curve.dimensions='3D';curve.bevel_depth=.039;curve.bevel_resolution=4
 path=curve.splines.new('POLY');path.points.add(100)
 for i,pt in enumerate(path.points):
  a=i*pi/50
  x=.46*sin(a)**3
  y=.24+.024*(13*cos(a)-5*cos(2*a)-2*cos(3*a)-cos(4*a))
  pt.co=(x+.17*y,y-.21*x,.109,1);pt.radius=1+.09*sin(i*.27)
 trace=bpy.data.objects.new('Corazón torcido',curve)
 s.collection.objects.link(trace);curve.materials.append(clear)
 for f,v in [(1,0),(11,0),(26,1),(30,1)]:
  curve.bevel_factor_end=v;curve.keyframe_insert(data_path='bevel_factor_end',frame=f)
 dribble=sphere('Lágrima',(-.03,-.16,.116),.023,steel)
 dribble.scale=(.7,1.45,.54)
 for f,y in [(1,-.16),(19,-.16),(27,-.63)]:freq(dribble,f,(-.03,y,.116))
elif kind=="coins":
 frame_room('tiles')
 # Three coins strike at different times under a fixed circular stool.
 bar('Taburete',(0,1.08,.004),(0,1.08,.065),.56,iron,verts=80)
 bar('Pie',(0,1.08,.046),(0,1.08,.72),.13,steel,verts=40)
 bar('Asiento',(0,1.08,.72),(0,1.08,.86),.48,red,verts=80)
 for j,(x,y) in enumerate([(-.48,-.31),(.28,-.48),(.56,.07)]):
  coin=empty('Moneda')
  bar('Canto',(0,0,-.021),(0,0,.021),.148,steel,coin,48)
  bar('Relieve',(0,0,.019),(0,0,.027),.111,dull,coin,48)
  for k in range(10):
   a=2*pi*k/10
   sphere('Punto',(.086*cos(a),.086*sin(a),.026),.009,paper,coin).scale.z=.3
  for f in range(1,28):
   t=max(0,min(1,(f-3-j*3)/17))
   a=(1-t)*1.62*cos(t*12)
   z=.025+.148*abs(sin(a))
   for lo,hi,h in [(0,.45,.75),(.45,.77,.24),(.77,1,.081)]:
    if lo<=t<=hi:
     u=(t-lo)/(hi-lo)
     z+=h*(1-u*u if not lo else 4*u*(1-u))
   freq(coin,f,(.083*j+(x-.083*j)*t,.38+(y-.38)*t,z))
   rot(coin,f,(a,0,4*t))
elif kind=="cap":
 frame_room(black)
 for j in range(-4,5):
  cube('Lama',(j*.47,0,-.034),(.466,5,.078),wood[(j+7)%5],.005)
 cube('Base de la puerta',(0,1.53,.29),(3.1,2.38,.21),wood[1],.015)
 cube('Umbral de metal',(0,.39,.232),(3.11,.104,.089),iron,.01)
 cube('Sombra',(0,.44,.063),(2.96,.14,.118),dark,.01)
 part=empty('Taco rojo')
 rubber=surf('Goma roja',(.17,.002,.003),(.62,.018,.012),.56,0,21)
 bar('Taco',(0,0,-.088),(0,0,.088),.166,rubber,part,48)
 bar('Alojamiento',(0,0,.088),(0,0,.091),.114,dark,part,48)
 for j in range(12):
  a=j*pi/6
  bar('Estría',(.164*cos(a),.164*sin(a),-.061),(.164*cos(a),.164*sin(a),.066),.009,red,part,10)
 for f,y in [(1,.58),(6,.58),(14,-.33),(19,-.68),(24,-.72)]:
  freq(part,f,(.07+.19*y,y,.097));rot(part,f,(0,0,.47*y))
 lamp('Luz del suelo',(.51,-.99,1.37),(0,-.5,0),62,(1,.57,.37),1.01)
elif kind=="lock":
 frame_room(wood[2])
 cube('Escudo',(.026,.09,.028),(.83,1.72,.071),iron,.035)
 for y in (-.591,.769):screws(-.29,.34,y,.064,brass)
 bar('Bombín',(0,0,.042),(0,0,.143),.318,brass,verts=60)
 bar('Rotor',(0,0,.141),(0,0,.164),.187,iron,verts=60)
 key=empty('Llave que gira en vacío')
 bar('Tija',(0,.02,.165),(0,.02,.555),.061,steel,key)
 bpy.ops.mesh.primitive_torus_add(major_radius=.183,minor_radius=.041,major_segments=48,minor_segments=12,location=(0,-.30,.553))
 grip=bpy.context.object;grip.parent=key;grip.data.materials.append(brass)
 cube('Cuello',(0,-.06,.556),(.108,.20,.067),brass,.012,key)
 cube('Muesca',(0,.034,.165),(.054,.223,.009),dark,.004,key)
 for f,a in [(1,-.12),(6,-.12),(14,1.4),(17,1.54),(23,.95),(26,1.43)]:rot(key,f,(0,0,a))
elif kind=="drops":
 frame_room('wood')
 # Water collecting below the mould. The trailing drop separates from
 # the plaster and hits the dusty bench, sending out concentric ripples.
 porcelain=surf('Escayola',(.36,.34,.29),(.82,.78,.70),.62,0,29)
 bar('Muñeca',(-.18,1.77,.249),(-.18,.68,.249),.337,porcelain,verts=40)
 sphere('Talón de la mano',(-.18,.66,.242),1,porcelain).scale=(.352,.24,.319)
 wet=surf('Agua sobre pino',(.03,.017,.007),(.11,.055,.024),.08,.42,27,None,.045)
 sphere('Charco',(-.144,-.41,.006),1,wet).scale=(.53,.329,.024)
 for f0,x in [(4,-.23),(13,.01)]:
  drop=sphere('Gota',(0,0,0),1,steel)
  bpy.ops.mesh.primitive_torus_add(major_radius=.16,minor_radius=.009,major_segments=56,minor_segments=8,location=(x,-.39,.031))
  ripple=bpy.context.object;ripple.data.materials.append(steel)
  for f in range(1,29):
   u=min(1,max(0,(f-f0)/6));r=min(1,max(0,(f-f0-6)/8))
   freq(drop,f,(x,.41-.80*u*u,.396-.36*u*u))
   scale=max(.001,min(1,(f-f0+3)/4)) if u<1 else .001
   drop.scale=(.059*scale,.09*scale,.057*scale);drop.keyframe_insert(data_path='scale',frame=f)
   # Sink the edge back into the water as each wave dissipates.
   freq(ripple,f,(x,-.39,.031-.047*r**6))
   ripple.scale=(max(.001,r*1.68),max(.001,r*1.12),max(.01,1-r))
   ripple.keyframe_insert(data_path='scale',frame=f)
elif kind=="star":
 frame_room('wall')
 for x in (-1.09,1.09):cube('Marco de escaparate',(x,0,.032),(.10,6,.12),iron)
 cube('Reflejo del cristal',(0,0,.018),(2.02,6,.033),steel,.008)
 def make_star(n,p,z,color):
  pts=[((.43 if i%2==0 else .19)*cos(pi/2+i*pi/5),(.43 if i%2==0 else .19)*sin(pi/2+i*pi/5)) for i in range(10)]
  return polygon(n,pts,z,color,.036,p)
 hanging=empty('Estrella reflejada que permanece')
 hanging.location=(.05,.72,.082);make_star('Estrella en el reflejo',hanging,0,brass)
 real=empty('Estrella de cartón que se desprende')
 real.location=(-.04,.57,.17);make_star('Cartón',real,0,yellow)
 for f,y,z,a in [(1,.57,.17,0),(7,.57,.17,0),(13,.29,.26,-.04),(20,-.26,.27,-.18),(30,-.88,.27,-.53)]:
  freq(real,f,(-.04,y,z));rot(real,f,(0,a,-a))
elif kind=="cloth":
 frame_room(wall)
 cube('Alero interior',(0,-1.5,.015),(4,.32,.13),white)
 glass=surf('Vaho',(.032,.068,.093),(.31,.41,.42),.34,.28,5,(2,6,1),.05)
 cube('Cristal empañado',(0,0,.014),(2.02,3.8,.028),glass)
 for x in (-1.045,1.04):cube('Marco viejo',(x,0,.058),(.12,4,.13),wood[1])
 for j in range(75):
  x=rng.uniform(-.90,.90);y=rng.uniform(-1.35,1.26)
  if -.82<y<.56:continue
  r=rng.uniform(.004,.016)
  sphere('Condensación',(x,y,.032),r,steel).scale=(1,1.5,.45)
 rag=empty('Bayeta que seca sin mano')
 # A continuous woven surface with a darker double hem. The trailing corner
 # lags the centre on the diagonal stroke and settles flat against the glass.
 hem=surf('Dobladillo',(.11,.05,.007),(.36,.17,.03),.86,0,66)
 vs=[];faces=[]
 for j in range(41):
  for i in range(49):
   u=i/48;v=j/40
   x=.69*(u-.5)+.018*sin(v*8+u*5)+.025*sin(9*v)
   y=.50*(v-.5)+.017*sin(11*u+v)+.02*sin(6*u*v)
   z=.044+.032*(1+sin(25*u+6*v))*(.62-.48*cos(4*v+3*u))+.005*cos(16*v-19*u)
   vs.append((x,y,z))
   if i*j:
    b=j*49+i;faces.append((b-50,b-49,b,b-1))
 data=bpy.data.meshes.new('Microfibra');data.from_pydata(vs,[],faces);data.update()
 fabric=bpy.data.objects.new('Bayeta',data);s.collection.objects.link(fabric);fabric.parent=rag
 data.materials.append(yellow);data.materials.append(hem)
 for face in data.polygons:
  face.use_smooth=True
  if face.index%48 in (1,46) or face.index//48 in (1,38):face.material_index=1
 fabric.modifiers.new('Grosor','SOLIDIFY').thickness=.009
 fabric.shape_key_add(name='Reposo')
 fold=fabric.shape_key_add(name='Arrastre')
 for v in fold.data:
  w=max(0,-v.co.x*2.7)*max(0,-v.co.y*4)
  v.co.x-=.081*w;v.co.y-=.036*w;v.co.z+=.041*w
 for f,x,y,theta,lag in [(1,-.48,-.41,-.09,0),(6,-.48,-.41,-.09,0),(14,.12,-.12,.02,1),
                          (21,.43,.09,.19,.3),(26,.40,.09,.15,0),(30,.40,.09,.15,0)]:
  freq(rag,f,(x,y,0));rot(rag,f,(0,0,theta))
  fold.value=lag;fold.keyframe_insert(data_path='value',frame=f)
elif kind=="hook":
 frame_room(steel)
 # Empty cabinet hook sways past a bright scrape on gray sheet metal.
 cube('Chapa del armario',(0,0,-.035),(2.4,5,.068),dull,.025)
 cube('Arañazo claro',(.12,-.75,.008),(.076,1.04,.01),steel,.02).rotation_euler.z=-.37
 pivot=empty('Gancho oscilante');pivot.location=(0,.57,.086)
 bar('Eje fijo',(0,.72,.025),(0,.72,.22),.10,steel)
 bar('Tramo recto',(0,.075,.09),(0,-.78,.09),.052,copper,pivot)
 def arc_ring(name,cx,cy,r,z,a,b,material,parent):
  points=[(cx+r*cos(t),cy+r*sin(t),z) for t in (math.radians(a+(b-a)*i/28) for i in range(29))]
  for start,end in zip(points,points[1:]):bar(name,start,end,.052,material,parent,14)
 arc_ring('Curva del gancho',.22,-.77,.22,.09,186,348,copper,pivot)
 for f,a in [(1,-.28),(7,-.02),(14,.27),(20,.06),(27,-.22),(30,-.25)]:rot(pivot,(f),(0,0,a))
elif kind=="phone":
 frame_room(black)
 cube('Tapicería',(0,0,-.02),(1.85,4,.21),blue,.16)
 for x in (-.59,.59):
  cube('Costura',(x,.12,.087),(.031,3.95,.016),dull,.003)
  for j in range(-10,11):
   cube('Pespunte',(x,j*.16,.096),(.006,.078,.004),white,.002)
 bar('Palanca del freno',(.77,-1.47,.15),(.77,.48,.28),.103,black)
 bar('Pulsador',(.77,.43,.28),(.77,.59,.29),.058,steel)
 cell=empty('Móvil que vibra en el asiento')
 cube('Borde',(0,0,.135),(.69,1.27,.1),steel,.049,cell)
 cube('Bisel',(0,0,.174),(.67,1.24,.05),black,.024,cell)
 cube('Pantalla',(0,0,.198),(.62,1.11,.009),cobalt,.004,cell)
 bar('Auricular',(-.077,.586,.199),(.077,.586,.199),.01,dull,cell)
 for cy,r in ((.215,.105),):
  bar('Contacto',(0,cy,.204),(0,cy,.21),r,paper,cell)
 sphere('Perfil',(0,.042,.206),1,paper,cell).scale=(.165,.069,.004)
 for x,mat in [(-.153,red),(.153,nylon)]:
  bar('Responder',(x,-.35,.203),(x,-.35,.21),.09,mat,cell)
  arc=[(x+.052*cos(a*pi/12),-.35+.022*sin(a*pi/12),.217) for a in range(13)]
  for a,b in zip(arc,arc[1:]):bar('Teléfono',a,b,.009,paper,cell,10)
  for a in (arc[0],arc[-1]):sphere('Terminal',a,.017,paper,cell)
 lamp('Luz de pantalla',(-.15,.42,1.47),(.01,.06,0),32,(.33,.68,1),.85)
 # First burst dislodges it, second carries it up against the lever.
 for f in range(1,29):
  progress=min(1,max(0,(f-5)/18))
  jog=(1 if f%2 else -1) if 6<=f<=12 or 16<=f<=23 else 0
  freq(cell,f,(-.195+.482*progress+.033*jog,.145-.32*progress+.024*jog,abs(jog)*.009))
  rot(cell,f,(0,.022*jog,-.18+.235*progress+.065*jog))
elif kind=="key":
 frame_room('wood')
 # The key drops onto a chipped enamel plate in the workshop.
 bpy.ops.mesh.primitive_torus_add(major_radius=.47,minor_radius=.047,major_segments=40,minor_segments=10,location=(.0,-.2,.033))
 plate=bpy.context.object;plate.data.materials.append(white)
 bar('Plato bajo',(0,-.2,.007),(0,-.2,.038),.468,white)
 key=empty('Llave que cae al plato')
 bpy.ops.mesh.primitive_torus_add(major_radius=.139,minor_radius=.037,major_segments=25,minor_segments=8,location=(-.18,0,.045))
 o=bpy.context.object;o.parent=key;o.data.materials.append(iron)
 bar('Tija de llave',(-.065,0,.045),(.41,0,.045),.039,iron,key)
 cube('Dientes viejos',(.31,.09,.047),(.22,.15,.075),iron,.019,key)
 for f,y,z,a in [(1,.54,.42,.49),(8,.37,.31,.29),(13,-.19,.08,0),(17,-.24,.15,-.13),
                    (23,-.29,.047,.045),(30,-.31,.04,.05)]:
  freq(key,f,(0,y,z));rot(key,f,(a,.15*a,a))
elif kind=="moon":
 frame_room(black)
 cube('Retrovisor gastado',(0,1.06,.04),(1.42,.39,.2),iron,.075)
 cube('Espejo azulado',(0,1.062,.153),(1.29,.317,.032),steel,.055)
 pivot=empty('Colgante de madera en su cordón');pivot.location=(0,.88,.17)
 bar('Cordón de cuero',(0,0,0),(0,-.61,.02),.019,wood[0],pivot)
 # Both arcs have common end points. No overlapping polygons across the hollow.
 outer=[(.29*cos(a*pi/180),.29*sin(a*pi/180)) for a in range(57,304,3)]
 inner=[(.158-.269*sin(a*pi/80),-.243*cos(a*pi/80)) for a in range(1,80)]
 moon=polygon('Media luna',[(x+.031,y-.89) for x,y in outer+inner],.043,wood[4],.084,pivot)
 mod=moon.modifiers.new('Canto pulido','BEVEL');mod.width=.013;mod.segments=3
 bar('Remache',(0,-.645,.035),(0,-.645,.102),.033,brass,pivot)
 lamp('Farola',(-.37,.1,1.31),(0,-.1,0),67,(1,.71,.44),.6)
 for f,a in [(1,-.53),(8,0),(14,.44),(21,0),(28,-.34)]:rot(pivot,f,(0,.32*sin(f/4),a))
elif kind=="curtain":
 frame_room(wall)
 cube('Puerta de probador',(0,.14,-.024),(1.84,4.8,.17),wood[0])
 paper_tag=empty('Etiqueta del probador')
 hanger=bar('Cordón de etiqueta',(0,.39,.09),(0,.09,.11),.014,black,paper_tag)
 cube('Etiqueta de papel',(0,-.04,.117),(.26,.39,.025),paper,.013,paper_tag)
 cube('Marca de talla',(.02,-.09,.135),(.095,.021,.005),cobalt,.004,paper_tag)
 cloth=empty('Cortina que se abre')
 for i in range(13):
  x=(i-6)*.102
  cube('Pliegue de cortina',(x,0,.29+.022*sin(i)),(.16,4.4,.21),red,.071,cloth)
 for f,x in [(1,-.04),(6,-.04),(11,-.22),(21,-.78),(30,-.99)]:freq(cloth,f,(x,0,0))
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
