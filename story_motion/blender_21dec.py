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

if kind=="tile":
 # The contiguous row moves down while neighboring tiles are physically fixed.
 cube('Base oscura',(0,0,-.67),(7,12,.2),dark,0)
 row=bpy.data.objects.new('Fila que desaparece',None);s.collection.objects.link(row)
 for j in range(-5,7):
  for i in range(-4,5):
   tile=cube('Damero',(i*.76,j*.76,-.04),(.737,.737,.09),white if (i+j)%2==0 else black,.012,
              parent=row if j==0 else None)
 for i in (-1,1):
  cube('Pared de entrada',(i*2.35,.8,1.20),(.29,8,2.50),wall)
  cube('Rodapié',(i*2.17,.8,.084),(.082,8,.16),black,.014)
 cube('Pared del fondo',(0,3.8,1.15),(4.5,.20,2.37),wall)
 cube('Puerta al fondo',(.1,3.66,1.08),(1.54,.11,2.10),wood[1])
 cube('Mostrador',(-1.32,2.42,.49),(1.55,.62,.97),wood[2],.03)
 for i,z in [(1,0),(6,0),(8,-.028),(12,-.22),(18,-.77),(30,-.90)]:freq(row,i,(0,0,z))
 cam((.27,-3.18,2.16),(0,.48,.26),36)
 lamp('Luz de tubo',(.0,-1.7,2.88),(0,.6,0),205,(.79,.88,1),2.75)
 lamp('Retorno de salida',(.2,2.78,2.14),(0,.41,0),50,(1,.69,.48),1.25)
elif kind=="button":
 # Drum dimples, blue cotton and a chipped 4-hole button. The button travels
 # in X/Y and bounces in Z; it is not an animated camera over a photograph.
 cube('Tambor metal',(0,0,-.082),(7,9,.16),steel,.018)
 for j in range(-14,15):
  for i in range(-9,10):
   x=i*.29+(.10 if j%2 else 0);y=j*.31
   bar('Perforación hundida',(x,y,-.002),(x,y,.005),.043,dark,verts=12)
 for x in (-1.6,1.68):
  bar('Nervio del tambor',(x,-3,.03),(x,3,.03),.095,steel)
 for n in range(5):
  o=cube('Pliegue azul',(-1.36+n*.15,1.40-n*.10,.11+n*.007),(.28,1.84,.13),blue,.049)
  o.rotation_euler.z=.30
 pivot=bpy.data.objects.new('Botón de nácar',None);s.collection.objects.link(pivot)
 ring=bar('Disco de nácar',(0,0,-.047),(0,0,.053),.294,pearl,pivot,64)
 # Four small recessed holes and a notch selected by its visible position.
 for x in (-.072,.072):
  for y in (-.072,.072):
   bar('Ojal',(x,y,.050),(x,y,.057),.026,dark,pivot,18)
 bpy.ops.mesh.primitive_torus_add(major_radius=.247,minor_radius=.017,major_segments=36,minor_segments=8,location=(0,0,.052))
 o=bpy.context.object;o.name='Reborde nacarado';o.parent=pivot;o.data.materials.append(pearl)
 nick=cube('Muesca oscura',(.234,-.107,.046),(.145,.065,.028),iron,.006,pivot)
 nick.rotation_euler.z=.62
 for f,loc,ang in [(1,(-.57,.79,.19),(.52,.72,.10)),(5,(-.38,.49,.32),(.34,1.28,.6)),
                    (8,(-.22,.25,.23),(.44,1.78,1.0)),(10,(-.096,.07,.07),(.18,.2,1.2)),
                    (14,(.08,-.18,.27),(.40,-.66,1.49)),(17,(.218,-.35,.06),(.02,.08,1.78)),
                    (24,(.42,-.57,.056),(0.,0.,2.8)),(30,(.45,-.60,.056),(0.,0.,3.12))]:
  freq(pivot,f,loc);rot(pivot,f,ang)
 cam((.28,-1.32,3.95),(.04,.04,.05),54)
 lamp('Ventana fría',(1.0,-.8,2.55),(0,0,0),112,(.52,.71,1),1.85)
 lamp('Luz de lavandería',(-1.55,1.27,1.78),(0,0,0),137,(1,.70,.40),1.5)
else:
 raise ValueError(f'Escena no registrada: {kind}')
os.makedirs(folder,exist_ok=True)
s.render.filepath=os.path.join(folder,kind+"_");s.frame_start=1;s.frame_end=30
if mode=='test':
 s.frame_set(12);s.render.filepath=os.path.join(folder,kind+'_test.png');bpy.ops.render.render(write_still=True)
elif mode=='full':
 bpy.ops.render.render(animation=True)
