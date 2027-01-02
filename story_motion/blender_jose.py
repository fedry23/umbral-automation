"""Original, reusable articulated José silhouette. No third-party meshes.
Blender 4.3: blender -b -t 6 --python-exit-code 1 -P story_motion/blender_jose.py -- wedge /tmp/jose-wedge full
Side/back and low shots only until a face-scanned/approved character mesh exists.
"""
import bpy, math, sys
from pathlib import Path
from mathutils import Vector

mode, out, quality = sys.argv[sys.argv.index("--")+1:]
assert mode in ("wedge", "vent") and quality in ("preview", "full")
out=Path(out);out.mkdir(parents=True,exist_ok=True)
bpy.ops.object.select_all(action="SELECT");bpy.ops.object.delete(use_global=False)
scene=bpy.context.scene
scene.render.engine="CYCLES"
scene.cycles.samples=12 if quality=="full" else 16
scene.cycles.use_denoising=False
scene.render.resolution_x=360
scene.render.resolution_y=640
scene.render.resolution_percentage=100
scene.render.fps=12
scene.render.image_settings.file_format="PNG"
scene.render.threads_mode="FIXED";scene.render.threads=6
scene.world.color=(0.012,0.012,0.012)
scene.view_settings.view_transform="AgX"

def mat(name, color, rough=.78, metal=0, grain=0):
    m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);m.use_nodes=True
    n=m.node_tree.nodes; p=n.get("Principled BSDF")
    p.inputs["Base Color"].default_value=(*color,1)
    p.inputs["Roughness"].default_value=rough;p.inputs["Metallic"].default_value=metal
    if grain:
        tex=n.new("ShaderNodeTexNoise");tex.inputs["Scale"].default_value=grain
        b=n.new("ShaderNodeBump");b.inputs["Strength"].default_value=.22;b.inputs["Distance"].default_value=.045
        m.node_tree.links.new(tex.outputs["Fac"],b.inputs["Height"]);m.node_tree.links.new(b.outputs["Normal"],p.inputs["Normal"])
        ramp=n.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position=.16;ramp.color_ramp.elements[0].color=(*[v*.35 for v in color],1)
        ramp.color_ramp.elements[1].position=.84;ramp.color_ramp.elements[1].color=(*[v*1.35 for v in color],1)
        m.node_tree.links.new(tex.outputs["Fac"],ramp.inputs["Fac"]);m.node_tree.links.new(ramp.outputs["Color"],p.inputs["Base Color"])
    return m
fabric=mat("charcoal canvas",(.075,.070,.062),grain=125)
orange=mat("rust shoulder patch",(.24,.072,.028),grain=100)
trousers=mat("dark blue cotton",(.035,.044,.061),grain=130)
bootmat=mat("worn brown work leather",(.09,.052,.026),grain=85)
solemat=mat("rubber tread",(.012,.012,.014),grain=120)
skin=mat("olive skin",(.36,.20,.12),grain=170)
hair=mat("short dark brown hair",(.024,.014,.009),grain=70)
concrete=mat("pitted concrete",(.18,.17,.155),grain=85)
wall=mat("aged cement",(.13,.135,.13),grain=35)
wood=mat("aged oak",(.22,.105,.038),grain=25)
steel=mat("ribbed iron",(.18,.19,.19),.46,.75,85)
recess=mat("unlit recess",(.006,.007,.008))

def meshmat(o,m):
    o.data.materials.append(m);return o
def cube(name,loc,dimensions,m,bevel=.015):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=bpy.context.object;o.name=name
    o.dimensions=dimensions;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    if bevel:
        b=o.modifiers.new("edge wear","BEVEL");b.width=bevel;b.segments=3
        o.modifiers.new("normals","WEIGHTED_NORMAL")
    return meshmat(o,m)
def ellipsoid(name,loc,scale,m):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=14,location=loc);o=bpy.context.object;o.name=name;o.scale=scale
    for p in o.data.polygons:p.use_smooth=True
    return meshmat(o,m)
def segment(name,a,b,width,m):
    a,b=Vector(a),Vector(b)
    o=ellipsoid(name,(a+b)/2,(width,width*.82,(b-a).length/2+width*.43),m)
    o.rotation_euler=(b-a).to_track_quat("Z","Y").to_euler()
    return o
def link_pose(o,a,b,width):
    a,b=Vector(a),Vector(b)
    o.location=(a+b)/2;o.scale=(width,width*.82,(b-a).length/2+width*.43)
    o.rotation_euler=(b-a).to_track_quat("Z","Y").to_euler()
def lamp(name,loc,energy,color,size,target):
    d=bpy.data.lights.new(name,"AREA");o=bpy.data.objects.new(name,d);scene.collection.objects.link(o);o.location=loc
    d.energy=energy;d.color=color;d.shape="DISK";d.size=size;o.rotation_euler=(Vector(target)-o.location).to_track_quat("-Z","Y").to_euler()
def cam(loc,target,lens):
    bpy.ops.object.camera_add(location=loc);o=bpy.context.object;o.rotation_euler=(Vector(target)-o.location).to_track_quat("-Z","Y").to_euler()
    o.data.lens=lens;scene.camera=o

def pants(name):
    N,M=22,28
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata([(0,0,0)]*(N*M),[],[(i*M+j,i*M+(j+1)%M,(i+1)*M+(j+1)%M,(i+1)*M+j) for i in range(N-1) for j in range(M)])
    obj=bpy.data.objects.new(name,mesh);scene.collection.objects.link(obj);meshmat(obj,trousers)
    for p in mesh.polygons:p.use_smooth=True
    return obj

def pant_pose(obj,hip,knee,ankle):
    N,M=22,28;hip,knee,ankle=map(Vector,(hip,knee,ankle))
    verts=[]
    for i in range(N):
        t=i/(N-1)
        if t<.52:c=hip.lerp(knee,t/.52)
        else:c=knee.lerp(ankle,(t-.52)/.48)
        rad=.108-.028*t
        # Irregular textile creases across the knee and cuff, not joint gaps.
        wave=(.006+(.010 if t>.79 else 0))*math.sin(t*56)+.005*math.sin(t*81)
        for k in range(M):
            a=2*math.pi*k/M;r=rad+wave*(.4+.6*math.cos(3*a+t*18))+.004*math.sin(a*7+t*23)
            verts.append((c.x+r*math.cos(a),c.y+r*.86*math.sin(a),c.z+(.0015*math.sin(a*4+t*19))))
    for v,co in zip(obj.data.vertices,verts):v.co=co
    obj.data.update()

def boot_upper(group):
    # Continuous leather shell from toe to heel; a broad sole, rounded toe,
    # narrow instep and tall ankle give an ordinary work-boot silhouette.
    profiles=[(-.18,.025,-.04,.015),(-.165,.060,-.042,.035),(-.115,.071,-.042,.060),(-.055,.066,-.042,.100),(.0,.060,-.04,.127),(.06,.064,-.04,.117),(.085,.044,-.035,.10),(.096,.008,-.02,.06)]
    M=24;verts=[]
    for y,r,lo,hi in profiles:
        for i in range(M):
            a=2*math.pi*i/M
            verts.append((r*math.cos(a),y,lo+(hi-lo)*max(0,math.sin(a))))
    faces=[(i*M+j,i*M+(j+1)%M,(i+1)*M+(j+1)%M,(i+1)*M+j) for i in range(len(profiles)-1) for j in range(M)]
    faces += [tuple(reversed(range(M))),tuple(range((len(profiles)-1)*M,len(profiles)*M))]
    mesh=bpy.data.meshes.new("work boot leather");mesh.from_pydata(verts,[],faces);mesh.update()
    o=bpy.data.objects.new("leather upper",mesh);scene.collection.objects.link(o);meshmat(o,bootmat);o.parent=group
    for p in mesh.polygons:p.use_smooth=True
    mod=o.modifiers.new("smooth stitched upper","SUBSURF");mod.levels=2
    return o

def shoe(side):
    # Local boot geometry under an articulated ankle pivot.
    group=bpy.data.objects.new("Jose boot pivot "+str(side),None);scene.collection.objects.link(group)
    parts=[cube("treaded outsole",(0,-.048,-.061),(.145,.28,.052),solemat,.022),boot_upper(group)]
    for i in range(5):
        bar=cube("lace line",(0,-.073+i*.013,.072+i*.012),(.08,.009,.009),solemat,.003);bar.rotation_euler.z=(-1)**i*.14;parts.append(bar)
    for i in range(5):
        parts.append(cube("sole tread",(0,-.146+i*.045,-.096),(.14,.021,.01),solemat,.003))
    for p in parts:p.parent=group
    return group

class Jose:
    """Named articulation controls for reusable blocking of a recurring character."""
    def __init__(self):
        self.body=ellipsoid("Jose | canvas jacket",(0,0,1.30),(.245,.14,.33),fabric)
        self.hips=ellipsoid("Jose | trousers hips",(0,0,1),(.19,.13,.16),trousers)
        self.head=ellipsoid("Jose | head",(0,0,1.70),(.106,.098,.145),skin)
        self.hair=ellipsoid("Jose | hair",(0,.013,1.76),(.111,.105,.095),hair)
        self.neck=ellipsoid("Jose | neck",(0,0,1.55),(.072,.070,.09),skin)
        self.patch=ellipsoid("Jose | left shoulder rust canvas",(-.20,0,1.49),(.085,.116,.075),orange)
        self.limbs={}
        for side in (-1,1):
            self.limbs[side]={
            "thigh":segment("Jose thigh",(0,0,.8),(0,0,.5),.09,trousers),
            "shin":segment("Jose shin",(0,0,.5),(0,0,.17),.077,trousers),
            "upper":segment("Jose sleeve",(0,0,1.4),(0,0,1.1),.072,fabric),
            "fore":segment("Jose forearm",(0,0,1.1),(0,0,.9),.062,fabric),
            "hand":ellipsoid("Jose hand",(0,0,.9),(.048,.031,.083),skin),
            "boot":shoe(side), "pants":pants("Jose cloth trouser leg "+str(side))}
            self.limbs[side]["thigh"].hide_render=True;self.limbs[side]["shin"].hide_render=True
    def pose(self, y, step, lean, lift, frame=None):
        root=Vector((.12,y,0))
        self.body.location=root+Vector((0,lean,1.285))
        self.body.rotation_euler.x=-lean*.5
        self.hips.location=root+Vector((0,0,.99))
        self.neck.location=root+Vector((0,lean*1.6,1.56))
        self.head.location=root+Vector((0,lean*1.9,1.70))
        self.head.rotation_euler.x=.20+lean*.3
        self.hair.location=self.head.location+Vector((0,.018,.062))
        self.patch.location=root+Vector((-.20,lean,1.49))
        for side,L in self.limbs.items():
            f=root+Vector((side*.12,-.05+(step if side==1 else 0),.10+(lift if side==1 else 0)))
            hip=root+Vector((side*.092,0,.97))
            knee=(hip+f)/2+Vector((0,-.045,.01))
            link_pose(L["thigh"],hip,knee,.094);link_pose(L["shin"],knee,f,.077);pant_pose(L["pants"],hip,knee,f)
            L["boot"].location=f;L["boot"].rotation_euler.x=-lift*2.5
            shoulder=root+Vector((side*.23,lean,1.47))
            elbow=root+Vector((side*.30,-.04,1.18))
            wrist=root+Vector((side*.33,-.18-(lean*.5),.99))
            link_pose(L["upper"],shoulder,elbow,.078);link_pose(L["fore"],elbow,wrist,.067);L["hand"].location=wrist
            L["hand"].rotation_euler.x=-.35
        if frame is not None:
            for o in [self.body,self.hips,self.head,self.hair,self.neck,self.patch,*[o for L in self.limbs.values() for o in L.values() if o.type!="MESH" or not o.name.startswith("Jose cloth")]]:
                for prop in ("location","rotation_euler","scale"):o.keyframe_insert(data_path=prop,frame=frame)

cube("concrete ground",(0,0,-.12),(7,8,.24),concrete,.0)
cube("wall",(0,2.1,1.6),(6,.3,3.2),wall)
j=Jose()
if mode=="wedge":
    for i in range(8):
        cube("door plank "+str(i),(-.78+i*.23,1.55,1.14),(.225,.18,2.25),wood,.008)
    for z in (.35,1.75):cube("door brace",(0,1.43,z),(1.86,.13,.135),wood)
    cube("deep groove",(0,-.05,.006),(.085,3.25,.012),recess,.01)
    verts=[(-.09,-.16,.009),(.09,-.16,.009),(.09,.16,.009),(-.09,.16,.009),
           (-.09,-.16,.035),(.09,-.16,.035),(.09,.16,.12),(-.09,.16,.12)]
    faces=[(0,1,2,3),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0),(4,7,6,5)]
    mesh=bpy.data.meshes.new("oak wedge mesh");mesh.from_pydata(verts,[],faces);mesh.update()
    w=bpy.data.objects.new("notched oak wedge",mesh);scene.collection.objects.link(w);meshmat(w,wood)
    b=w.modifiers.new("worn edges","BEVEL");b.width=.009;b.segments=3
    for f,y in ((1,-.72),(12,-.54),(28,.32)):w.location.y=y;w.keyframe_insert(data_path="location",frame=f)
    poses=((1,.83,0,-.04,0),(13,.83,0,-.08,0),(20,.93,.15,.035,.075),(28,1.02,.08,.08,0))
    cam((.25,-1.2,.13),(.035,.45,.16),73)
    lamp("amber practical",(-1.6,-.3,1.6),58,(1,.64,.34),.35,(0,.6,.7))
    lamp("cold rim",(1.4,1.4,2.3),24,(.42,.58,.82),.65,(0,.8,1))
else:
    # square closed ribbed steel vent encountered in the basement
    cube("shadow around closed vent",(0,-.38,.006),(.73,.65,.012),recess,.015)
    cube("flush steel vent",(0,-.38,.022),(.68,.60,.035),steel,.009)
    for i in range(10):cube("recessed rib",(0,-.66+i*.062,.043),(.59,.018,.014),steel,.006)
    for i in range(4):ellipsoid("dent",(-.17+i*.11,-.33,.047),(.035,.025,.012),recess)
    for i in range(4):cube("basement pier",(-1.9+i*1.25,1.78,1.4),(.17,.18,2.8),wall)
    poses=((1,.48,-.10,-.13,0),(8,.49,-.1,-.16,0),(17,.68,.22,.06,.10),(28,.82,.16,.13,0))
    cam((.42,-1.03,.15),(.10,.18,.15),65)
    lamp("cold fluorescent",(-1.2,-.4,1.9),55,(.30,.64,.78),.45,(0,.25,.6))
    lamp("distant rim",(1.6,1.5,2.2),26,(.75,.95,1),.55,(0,.6,1.1))

# This is a fixed-camera practical 3D insert. Omit visible face; wardrobe and
# silhouette are stable. Photo reference remains the authority for facial features.
scene.frame_start=1;scene.frame_end=28
for frame in ((1,14,28) if quality=="preview" else range(1,29)):
    scene.frame_set(frame)
    for a,b in zip(poses,poses[1:]):
        if a[0]<=frame<=b[0]:
            t=(frame-a[0])/(b[0]-a[0]);t=t*t*(3-2*t)
            j.pose(*(a[i]*(1-t)+b[i]*t for i in range(1,5)));break
    scene.render.filepath=str(out/f"{frame:04d}.png")
    bpy.ops.render.render(write_still=True)
