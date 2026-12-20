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
 cube('Frente de fotomatón',(0,.8,-.012),(2.4,1.3,.14),dull,.06)
 cube('Boca negra',(0,.33,.079),(1.2,.19,.075),dark,.026)
 cube('Labio de metal',(0,.436,.139),(1.31,.10,.060),iron,.028)
 roll=empty('Tira de fotos que sale')
 cube('Papel',(0,0,.13),(.65,1.74,.026),paper,.012,roll)
 for i in range(3):
  y=.54-i*.5
  cube('Marco fotográfico',(0,y,.147),(.55,.41,.004),black,.01,roll)
  sphere('Silueta en el papel',(0,y+.024,.154),.105,paper,roll).scale.z=.028
  cube('Bufanda en el papel',(.045,y-.09,.154),(.25,.073,.004),red,.007,roll).rotation_euler.z=.22
 for f,y in [(1,.95),(3,.95),(11,.19),(15,.08),(22,-.32),(30,-.42)]:freq(roll,f,(0,y,0))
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
 # The art remains painted on the plane; no floating model, camera or photo motion.
 frame_room('tiles')
 dog=empty('Galgo pintado que cruza el azulejo')
 def ink(points):
  polygon('Motivo de pintura',points,.016,cobalt,.004,dog)
 ink([(-.52,.04),(-.39,.17),(-.10,.14),(.20,.18),(.37,.08),(.30,-.06),(.17,-.10),(-.08,-.06),(-.34,-.13),(-.52,-.05)])
 ink([(.16,.05),(.26,.32),(.39,.30),(.48,.24),(.64,.20),(.57,.13),(.36,.14),(.28,.03)])
 ink([(.25,.28),(.21,.44),(.38,.32)])
 ink([(-.47,.10),(-.72,.23),(-.84,.46),(-.78,.44),(-.65,.24),(-.46,.14)])
 for x in (-.40,.17):
  for shift in (-.048,.053):
   ink([(x+shift,.0),(x+shift+.08,-.19),(x+shift+.19,-.32),(x+shift+.13,-.37),
            (x+shift+.02,-.31),(x+shift-.08,-.14),(x+shift-.065,-.01)])
 for f,x in [(1,-.60),(5,-.60),(13,-.25),(22,.40),(30,.61)]:freq(dog,f,(x,.05,0))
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
 cube('Cristal empañado',(0,0,.014),(2.02,3.8,.028),steel)
 for x in (-1.045,1.04):cube('Marco viejo',(x,0,.058),(.12,4,.13),wood[1])
 rag=empty('Bayeta que seca sin mano')
 for j in range(8):
  y=(j-4)*.060
  w=cube('Pliegue húmedo',(0,y,.073+sin(j)*.007),(.60+.024*sin(j),.073,.04),yellow,.021,rag)
  w.rotation_euler.z=.026*sin(j*2.7)
 for f,x,y,theta in [(1,-.48,-.41,-.09),(6,-.48,-.41,-.09),(17,.32,-.12,.1),(23,.47,.02,.15),(30,.47,.02,.15)]:
  freq(rag,f,(x,y,0));rot(rag,f,(0,0,theta))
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
 for x in (-.59,.59):cube('Costura',(x,.12,.101),(.031,3.95,.016),steel,.003)
 cell=empty('Móvil que vibra en el asiento')
 cube('Móvil gastado',(0,0,.157),(.68,1.21,.09),iron,.052,cell)
 cube('Pantalla encendida',(0,0,.209),(.60,1.06,.02),cobalt,.047,cell)
 bar('Símbolo de llamada',(-.104,0,.232),(.11,0,.232),.031,yellow,cell)
 for f in range(1,31):
  grow=1. if 7<=f<=20 else 0
  freq(cell,f,(grow*.040*sin(2.0*f),grow*.029*cos(1.82*f),0))
  rot(cell,f,(0.,0.,grow*.083*sin(1.76*f)))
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
 pivot=empty('Colgante de madera en su cordón');pivot.location=(0,.82,.117)
 bar('Cordón de cuero',(0,0,0),(0,-.62,.02),.026,brass,pivot)
 crescent(pivot,(0,-.77,.05),wood[2])
 for f,a in [(1,-.44),(7,-.15),(14,.38),(20,.15),(26,-.24),(30,-.18)]:rot(pivot,f,(0,0,a))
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
