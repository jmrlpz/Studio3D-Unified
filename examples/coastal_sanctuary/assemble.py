"""Build a fresh coastal sanctuary master and declared static runtime export in Blender.

Run with blender -b --disable-autoexec --python assemble.py -- --out DIR [--recipe PLAN] [--render].
Original fixture, no imports except explicit local modules declared in PLAN.
"""
import argparse, hashlib, json, math, random, sys
from pathlib import Path
import bpy
from mathutils import Vector
from mathutils import noise

parser = argparse.ArgumentParser()
parser.add_argument("--out", type=Path, required=True)
parser.add_argument("--recipe", type=Path)
parser.add_argument("--render", action="store_true")
parser.add_argument("--finish", action="store_true", help="add diagnostic independent photographic finishing pass")
parser.add_argument("--samples", type=int, default=12)
parser.add_argument("--width", type=int, default=800)
parser.add_argument("--device", choices=("CPU","OPTIX"), default="CPU")
args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
out = args.out.resolve()
out.mkdir(parents=True, exist_ok=False)
recipe = json.loads(args.recipe.read_text(encoding="utf-8-sig")) if args.recipe else {}
base = args.recipe.resolve().parent if args.recipe else out
if not (256 <= args.width <= 3840 and 1 <= args.samples <= 256):
    raise ValueError("unreasonable render settings")
if set(recipe) - {"imports","camera_rail"}:
    raise ValueError("unknown recipe field")
if (out/"Sanctuary.blend").exists():
    raise FileExistsError("choose a fresh output directory; no master overwritten")
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene["scene_id"] = "studio3d.coastal-sanctuary.01"
scene["benchmark_scope"] = "engineering development, not blind model benchmark"
scene.render.engine = "CYCLES"
scene.cycles.samples = args.samples
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 6
scene.render.threads_mode = "FIXED"
scene.render.threads = 4
if args.device == "OPTIX":
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    if not any(d.type == "OPTIX" for d in prefs.devices):
        raise RuntimeError("OptiX requested but not available")
    for d in prefs.devices:
        d.use = d.type == "OPTIX"
    scene.cycles.device = "GPU"
scene.render.resolution_x = args.width
scene.render.resolution_y = round(args.width * 9 / 16)
scene.render.resolution_percentage = 100
scene.render.fps = 24
scene.render.image_settings.file_format = "PNG"
scene.view_settings.view_transform = "AgX"
scene.frame_start, scene.frame_end = 1, 145
rng = random.Random(75219)
def collection(name):
    c = bpy.data.collections.new(name)
    scene.collection.children.link(c)
    return c
sets = {k:collection(k) for k in ("Masonry", "Approach", "Coastal geology", "Habitat", "Water", "Cameras and lights", "Validated imports")}

def mesh(name, vs, fs, material, group, smooth=False):
    m = bpy.data.meshes.new(name)
    m.from_pydata(vs, [], fs)
    m.update()
    ob = bpy.data.objects.new(name, m)
    sets[group].objects.link(ob)
    if material:
        m.materials.append(material)
    if smooth:
        m.polygons.foreach_set("use_smooth", [True]*len(m.polygons))
    return ob

def mat(name,c,rough,variance=0,scale=2,bump=0,strata=False,trans=0):
    m=bpy.data.materials.new(name);m.diffuse_color=(*c,1);m.use_nodes=True
    n=m.node_tree.nodes;l=m.node_tree.links
    bs=n.get("Principled BSDF")
    bs.inputs["Base Color"].default_value=(*c,1)
    bs.inputs["Roughness"].default_value=rough
    bs.inputs["Transmission Weight"].default_value=trans
    if variance or bump:
        tc=n.new("ShaderNodeTexCoord");v=tc.outputs["Object"]
        if strata:
            mul=n.new("ShaderNodeVectorMath");mul.operation="MULTIPLY";mul.inputs[1].default_value=(.69,.72,3.3);l.new(v,mul.inputs[0]);v=mul.outputs[0]
        tex=n.new("ShaderNodeTexNoise");tex.inputs["Scale"].default_value=scale;tex.inputs["Detail"].default_value=5.;l.new(v,tex.inputs["Vector"])
        ramp=n.new("ShaderNodeValToRGB");ramp.color_ramp.elements[0].position=.25;ramp.color_ramp.elements[1].position=.78
        for el, s in zip(ramp.color_ramp.elements,(1-variance,1+variance)):
            el.color=(*(min(1,t*s) for t in c),1)
        l.new(tex.outputs["Fac"],ramp.inputs["Fac"]);l.new(ramp.outputs["Color"],bs.inputs["Base Color"])
        if bump:
            micro=n.new("ShaderNodeTexNoise");micro.inputs["Scale"].default_value=scale*13.;l.new(v,micro.inputs["Vector"])
            bn=n.new("ShaderNodeBump");bn.inputs["Strength"].default_value=.34;bn.inputs["Distance"].default_value=bump
            l.new(micro.outputs["Fac"],bn.inputs["Height"]);l.new(bn.outputs["Normal"],bs.inputs["Normal"])
    return m

stones=[mat("Iron bearing sandstone %02d"%i,(.25*f,.193*f,.126*f),.78,.28,3.4,.021) for i,f in enumerate((.82,.95,1.,1.10,1.23))]
rock=mat("Cliff beds",(.144,.117,.084),.86,.42,1.35,.048,True)
shingle=mat("Spray wet shingle",(.072,.079,.072),.72,.39,5,.027)
ground=mat("Coastal peat and oxidized grit",(.119,.097,.061),.94,.46,5,.018)
grass=mat("Wind exposed marram leaves",(.107,.124,.043),.77,.36,11,.007)
moss=mat("Pocket fern and lichen green",(.071,.10,.041),.89,.40,12,.01)
water=mat("Sea · Cycles dielectric",(.035,.133,.147),.13,.14,4,.082,trans=.63)
water.node_tree.nodes.get("Principled BSDF").inputs["IOR"].default_value=1.333
foam=mat("Broken whitewash",(.64,.69,.58),.48,.24,18,.018)
route=mat("Worn footpath grit",(.217,.176,.114),.86,.29,5,.023)

# Convex bevel-profile stone batches. Cells use actual geometry and open joints;
# wall bands are bounded areas, never occupiable collision volumes.
class Stones:
    def __init__(self, name, group, mats):
        self.name, self.group, self.mats = name, group, mats
        self.v, self.f, self.mi = [], [], []
    def prism(self, x,y,z, dx,dy,dz, theta=0., irregular=.16, tilt=0.):
        if min(dx,dy,dz)<.028: return
        u=dx*.5;v=dy*.5
        b=min(.095,dx*.20,dy*.20)
        outline=[(-u+b,-v),(u-b,-v),(u,-v+b),(u,v-b),(u-b,v),(-u+b,v),(-u,v-b),(-u,-v+b)]
        outline=[(a+rng.uniform(-b,b)*irregular,c+rng.uniform(-b,b)*irregular) for a,c in outline]
        start=len(self.v)
        angle=theta+rng.uniform(-.05,.05)*irregular
        co,si=math.cos(angle),math.sin(angle)
        for scale,h in ((.89,0.),(1.,.14),(.98,.80),(.88,1.)):
            self.v.extend((x+(a*co-c*si)*scale, y+(a*si+c*co)*scale, z+dz*h+a*tilt) for a,c in outline)
        faces=[tuple(start+i for i in range(7,-1,-1))]
        k=8
        for j in range(3):
            faces.extend((start+j*k+i,start+j*k+(i+1)%k,start+(j+1)*k+(i+1)%k,start+(j+1)*k+i) for i in range(k))
        faces.append(tuple(start+3*k+i for i in range(k)))
        mi=rng.randrange(len(self.mats))
        self.f.extend(faces);self.mi.extend([mi]*len(faces))
    def close(self):
        ob=mesh(self.name,self.v,self.f,None,self.group)
        for m in self.mats: ob.data.materials.append(m)
        ob.data.polygons.foreach_set("material_index",self.mi)
        return ob

def fb(x,y,z=0):
    return noise.fractal(Vector((x,y,z)), .85, 2.1, 3)
def ridge(x,y):
    s=math.exp(-((x-1.3)/7.5)**4)
    edge=-8.4 + 1.22*math.sin(x*.34)+.82*math.sin(x*.74+.55) - .65*fb(x*.41,1.5)
    k=max(0.,min(1.,(y-edge)/4.2))
    return -3.38 + (3.75 + .55*fb(x*.25,y*.2)+.9*max(0.,y-4)/16)*(k*k*(3-2*k))*s + .12*fb(x*1.8,y*1.1)

# Base diagnostic only; replace with an external validated terrain collection
# when supplied by the environment lane.
def terrain():
    n,m=118,90
    vs=[]
    for j in range(m+1):
        for i in range(n+1):
            x=-28+56*i/n;y=-17+40*j/m
            z=ridge(x,y)
            if abs(x)<2.85 and -7.9<y<7.8:z=min(z,-.07)
            vs.append((x,y,z))
    fs=[(j*(n+1)+i,j*(n+1)+i+1,(j+1)*(n+1)+i+1,(j+1)*(n+1)+i) for j in range(m) for i in range(n)]
    ob=mesh("Eroded mainland shelf",vs,fs,rock,"Coastal geology",True)
    ob.data.materials.append(shingle);ob.data.materials.append(ground)
    for q in ob.data.polygons:
        z=q.center.z
        q.material_index=1 if z<-1.74 else 2 if abs(q.normal.z)>.79 and z>-.5 else 0
    b=Stones("Sea-bite fractured shoulders","Coastal geology",[rock,shingle])
    for j in range(115):
        x=rng.uniform(-12,13); y=rng.uniform(-9,-3.65)
        if abs(x)<2.9 and y>-7.6: continue
        h=ridge(x,y); w=rng.uniform(.42,2.7)
        b.prism(x,y,h-.44,w,rng.uniform(.4,1.8),rng.uniform(.21,.73),rng.uniform(-.5,.5),.5,rng.uniform(-.23,.12))
    b.close()

def walls():
    b=Stones("Original chapel side walls and apse remnants","Masonry",stones)
    for x,ya,yb,height,thick in ((-2.58,.42,7.1,3.6,.76),(2.58,.48,5.99,2.45,.63)):
        for course in range(12):
            z=course*.307
            if z>height: break
            y=ya-.16*(course%2)
            while y<yb-.045:
                length=min(rng.uniform(.31,.78),yb-y)
                gap=2.55<y+length/2<3.59 and 1.36<z<2.68
                missing= (yb-y<.95 and z>height-.7-rng.random()*.62) or (x>0 and y>3.4 and z>1.30+1.0*rng.random())
                if args.finish:
                    # Freeze the break profile per position across courses.
                    limit=height-.21-.94*(.5+.5*math.sin(y*1.83+x))**2
                    missing=z>limit
                    if z>2.62 and x<0 and 2.1<y<3.93:missing=True
                if not (gap or missing):
                    b.prism(x+rng.uniform(-.022,.022),y+length*.5,z,thick,length-.020,.291,0,.32)
                y+=length
    if args.finish:
        b.close()
        return
    for course in range(7):
        rr=2.45; z=course*.295
        for i in range(10-course//2):
            a=-.20+i*math.pi/10
            b.prism(rr*math.cos(a),6.25+rr*math.sin(a),z,.67,.73,.277,a,.4)
    b.close()

def temporary_arch():
    b=Stones("Baseline pointed threshold · replaceable control","Masonry",stones)
    for sign in (-1,1):
        for row in range(9):
            z=.288*row
            for i in range(3):
                d=.51+sign*.06*(row%2)
                b.prism(sign*(1.45+d*i),.13,z,d-.03,.86,.275,0,.33)
        for row in range(8):
            t=(row+.5)/8
            # Pointed profile, intentionally documented as a diagnostic control
            b.prism(sign*(1.13*(1-t)),.13,2.45+1.67*t,.55,.83,.29,0,.40)
    b.prism(0,.13,4.03,.42,.82,.29,0,.3)
    b.close()

def paving():
    b=Stones("Individually jointed paved route","Approach",stones)
    for i in range(27):
        y=-5.02+i*.465
        for j in range(12):
            x=-2.52+(j+.5*(i%2))*.43
            if abs(x)>2.55: continue
            b.prism(x,y,-.143+rng.uniform(-.009,.009),.41,.447,.119,0,.45,rng.uniform(-.022,.022))
    b.close()
    mesh("Continuous walkable substrate", [(-2.67,-5.25,-.035),(2.67,-5.25,-.035),(2.67,7.34,-.035),(-2.67,7.34,-.035)], [(0,1,2,3)],route,"Approach")


    # Compact, battered masonry apron and inboard footing, not a hanging decorative slab.
    b2=Stones("Stone apron courses keyed to site datum","Approach",stones)
    for y in [-4.93,-4.72,-3.99,-3.25,-2.51,-1.77,-1.03,-.29,.45,1.19,1.93,2.67,3.41,4.15,4.89,5.63,6.37]:
        for x in (-2.52,2.52):
            for course in range(3 if y<-4 else 2):
                height=-.57+course*.15 if y<-4 else -.41+course*.15
                b2.prism(x*(1.+.026*(2-course)),y+rng.uniform(-.046,.046),height,.42,.78,.145,.03,.34)
    for sign in (-1,1):
        b2.prism(sign*2.028,.135,-.355,1.74,.95,.353,0,.015)
    b2.close()
    low=-1.18
    vs=[]
    for i in range(39):
        y=-5.25+i*.33
        width=2.57+.17*math.sin(1.7*y)
        vs.extend([(-width,y,-.185),(width,y,-.185),(-width-.44,y,low),(width+.46,y,low)])
    faces=[]
    for i in range(38):
        j=4*i
        faces.extend([(j,j+1,j+5,j+4),(j+2,j,j+4,j+6),(j+1,j+3,j+7,j+5),(j+3,j+2,j+6,j+7)])
    faces.extend([(0,2,3,1),(152,153,155,154)])
    mesh("Continuous coastal foundation under paving",vs,faces,rock,"Approach")


def flora():
    points=[];faces=[];classes=[]
    for k in range(500):
        x=rng.uniform(-13,12);y=rng.uniform(-7.5,12)
        z=ridge(x,y)
        if (abs(x)<2.92 and y<8.5) or z<-1.89 or rng.random()>.46+.4*fb(x*.39,y*.25):
            continue
        for i in range(rng.randrange(4,12)):
            a=rng.random()*math.tau; height=rng.uniform(.09,.45); w=rng.uniform(.012,.030)
            dx=.13+math.sin(a)*height*.48; dy=math.cos(a)*height*.64
            x1=x+rng.uniform(-.12,.12);y1=y+rng.uniform(-.12,.12);z1=ridge(x1,y1)
            if abs(x1)<2.77:continue
            st=len(points)
            points.extend([(x1-w,y1,z1-.02),(x1+w,y1,z1-.02),(x1+dx*.45+w*.38,y1+dy*.42,z1+height*.61),(x1+dx,y1+dy,z1+height),(x1+dx*.45-w*.38,y1+dy*.42,z1+height*.61)])
            faces.extend([(st,st+1,st+2,st+4),(st+4,st+2,st+3)])
            classes.extend([int(i%3==0)]*2)
    o=mesh("Native dune-grass colonization",points,faces,grass,"Habitat")
    o.data.materials.append(moss);o.data.polygons.foreach_set("material_index",classes)

def ocean():
    vs=[]; n=120
    for j in range(n+1):
        for i in range(n+1):
            x=-48+96*i/n;y=-70+83*j/n
            z=-2.55+.053*math.sin(.66*x+.97*y)+.021*math.cos(2.5*x-1.3*y)+.026*math.sin(.42*x+3.2*y)
            vs.append((x,y,z))
    fs=[(j*(n+1)+i,j*(n+1)+i+1,(j+1)*(n+1)+i+1,(j+1)*(n+1)+i) for j in range(n) for i in range(n)]
    m=mesh("Tide surface",vs,fs,water,"Water",True)
    m.shape_key_add(name="Basis")
    w=m.shape_key_add(name="Swell · cycling tide")
    for i,(x,y,z) in enumerate(vs): w.data[i].co.z=z+.052*math.sin(1.1*x+1.38*y)
    for frame in range(1,386,48):
        val=.9 if ((frame-1)//48)%2 else 0.
        w.value=val;w.keyframe_insert(data_path="value",frame=frame)
    m["runtime_animated_in_player"] = True

def shades():
    scene.world=bpy.data.worlds.new("North coast overcast")
    scene.world.use_nodes=True
    nodes=scene.world.node_tree.nodes
    sky=nodes.new("ShaderNodeTexSky");sky.sky_type="MULTIPLE_SCATTERING";sky.sun_elevation=math.radians(13);sky.sun_rotation=math.radians(216);sky.sun_disc=False
    sky.altitude=.045;sky.air_density=1.08
    links=scene.world.node_tree.links
    # Cycles sky is dark below its analytic horizon. Extend the camera-only
    # horizon color with an elevation gradient; illumination still comes from
    # the physical sky and the sun, not a camera trick in material shading.
    bg=nodes.get("Background"); bg.inputs["Strength"].default_value=.30
    links.new(sky.outputs["Color"],bg.inputs["Color"])
    tc=nodes.new("ShaderNodeTexCoord"); sep=nodes.new("ShaderNodeSeparateXYZ")
    links.new(tc.outputs["Normal"],sep.inputs[0])
    grad=nodes.new("ShaderNodeValToRGB")
    grad.color_ramp.elements.remove(grad.color_ramp.elements[1])
    k=grad.color_ramp.elements[0];k.position=0.;k.color=(.312,.338,.366,1)
    k=grad.color_ramp.elements.new(.065);k.color=(.35,.43,.54,1)
    k=grad.color_ramp.elements.new(.22);k.color=(.16,.238,.36,1)
    k=grad.color_ramp.elements.new(1.);k.color=(.07,.118,.215,1)
    links.new(sep.outputs["Z"],grad.inputs[0])
    sk=nodes.new("ShaderNodeBackground");sk.inputs["Strength"].default_value=.83;links.new(grad.outputs[0],sk.inputs["Color"])
    IsCam=nodes.new("ShaderNodeLightPath")
    ray=nodes.new("ShaderNodeMixShader");links.new(IsCam.outputs["Is Camera Ray"],ray.inputs[0]);links.new(bg.outputs[0],ray.inputs[1]);links.new(sk.outputs[0],ray.inputs[2])
    links.new(ray.outputs[0],nodes.get("World Output").inputs["Surface"])
    light=bpy.data.lights.new("Late sun through breaks","SUN"); light.energy=1.56; light.color=(1,.826,.63); light.angle=math.radians(4.2)
    o=bpy.data.objects.new("Late sun",light);sets["Cameras and lights"].objects.link(o);o.rotation_euler=Vector((.73,.39,-.47)).to_track_quat("-Z","Y").to_euler()
    # A large node-based fill balances the shaded jamb without using a screen effect.
    l=bpy.data.lights.new("Sea-sky bounce","AREA");l.energy=750;l.shape="DISK";l.size=8;l.color=(.65,.79,1)
    o=bpy.data.objects.new("Sea-sky bounce",l);sets["Cameras and lights"].objects.link(o);o.location=(-3,-6,5);o.rotation_euler=(Vector((0,0,1))-o.location).to_track_quat("-Z","Y").to_euler()



def set_pose(o, eye, target):
    o.location=eye;o.rotation_euler=(Vector(target)-o.location).to_track_quat("-Z","Y").to_euler()

def cam(name,eye,target,lens):
    d=bpy.data.cameras.new(name);d.lens=lens;d.clip_end=350
    ob=bpy.data.objects.new(name,d);sets["Cameras and lights"].objects.link(ob)
    set_pose(ob,eye,target);return ob

def imported():
    roles=set(); receipt=[]
    for row in recipe.get("imports",[]):
        if set(row)-{"path","kind","sha256","role","translate","collection","source","license","runtime_path","runtime_sha256","runtime_material"}:
            raise ValueError("unknown asset row field")
        p=Path(row["path"])
        p=(base/p).resolve()
        if p.is_symlink() or not p.is_file() or p.stat().st_size>220_000_000:
            raise ValueError(f"unusable module path: {p}")
        with p.open("rb") as f: h=hashlib.file_digest(f,"sha256").hexdigest()
        if h!=row["sha256"].lower():raise ValueError(f"asset digest mismatch: {p.name}")
        role=row["role"]
        if role in roles or role not in {"arch","terrain","habitat","stone_material"}:
            raise ValueError(f"unsupported or duplicate module role: {role}")
        delta=row.get("translate",[0,0,0])
        if len(delta)!=3 or any(not math.isfinite(float(v)) or abs(float(v))>80 for v in delta):
            raise ValueError("invalid import transform")
        objs=[]
        if row["kind"]=="blend_collection" and p.suffix.lower()==".blend":
            name=row["collection"]
            with bpy.data.libraries.load(str(p),link=False) as (src,dst):
                if name not in src.collections: raise ValueError(f"module is missing collection {name}")
                dst.collections=[name]
            c=dst.collections[0]
            sets["Validated imports"].children.link(c)
            objs=list(c.all_objects)
        elif row["kind"]=="glb" and p.suffix.lower()==".glb":
            before=set(bpy.data.objects)
            bpy.ops.import_scene.gltf(filepath=str(p))
            objs=list(set(bpy.data.objects)-before)
            for ob in objs:
                for col in tuple(ob.users_collection):col.objects.unlink(ob)
                sets["Validated imports"].objects.link(ob)
        elif row["kind"]=="blend_material" and p.suffix.lower()==".blend" and role=="stone_material":
            name=row["collection"]
            with bpy.data.libraries.load(str(p),link=False) as (src,dst):
                if name not in src.materials: raise ValueError(f"module is missing material {name}")
                dst.materials=[name]
            if dst.materials[0] is None:raise ValueError("null material")
            # The calibrated shader remains a native asset, not an unmarked guess applied to all stone.
            stones[2]=dst.materials[0]
            if row.get("runtime_material"):
                with bpy.data.libraries.load(str(p),link=False) as (src,dst):
                    n=row["runtime_material"]
                    if n not in src.materials: raise ValueError("missing paired runtime material")
                    dst.materials=[n]
                mat_runtime=dst.materials[0]
                mat_runtime.use_fake_user=True
        else: raise ValueError("bad import kind/extension")
        os=set(objs)
        for ob in objs:
            if ob.type not in {"MESH","EMPTY","CURVE"}:raise ValueError(f"unexpected object type: {ob.type}")
            if ob.parent not in os:ob.location+=Vector(delta)
            ob["assembly_role"]=role
            if role=="arch" and "stone_material" in roles and ob.type=="MESH":
                for i in range(len(ob.data.materials)):ob.data.materials[i]=stones[2]
        roles.add(role)
        receipt.append({"role":role,"sha256":h,"asset":p.name,"objects":len(objs),"translate":delta,"source":row.get("source"),"license":row.get("license")})
    return roles,receipt

def runtime_overlay():
    """Replace optional master-only groups with separately validated runtime GLBs.
    Runs after save, in this disposable Blender process only.
    """
    permitted={"arch","terrain","habitat"}
    rows={row["role"]:row for row in recipe.get("imports",[]) if row.get("runtime_path")}
    for role,row in rows.items():
        if role not in permitted:
            raise ValueError("runtime alternate is a geometry route")
        path=(base/row["runtime_path"]).resolve()
        if path.suffix.lower()!=".glb" or not path.is_file() or path.stat().st_size>220_000_000:
            raise ValueError("invalid runtime module")
        with path.open("rb") as f: digest=hashlib.file_digest(f,"sha256").hexdigest()
        if digest!=row["runtime_sha256"].lower():
            raise ValueError("runtime digest mismatch "+role)
        for ob in bpy.data.objects:
            if ob.get("assembly_role")==role:
                ob.hide_render=True
                ob.hide_set(True)
        before=set(bpy.data.objects);bpy.ops.import_scene.gltf(filepath=str(path))
        objs=set(bpy.data.objects)-before;offset=Vector(row.get("translate",[0,0,0]))
        if not any(o.type=="MESH" for o in objs):raise RuntimeError("runtime GLB has no geometry")
        for ob in objs:
            ob["assembly_role"]=role
            if ob.parent not in objs:ob.location+=offset
            if role=="arch" and "stone_material" in roles and ob.type=="MESH":
                from plate_runtime import make_runtime_plate_derivative
                material_row=next((row for row in recipe.get("imports",[]) if row["role"]=="stone_material"),{})
                runtime_mat=bpy.data.materials.get(material_row.get("runtime_material","")) or stones[2]
                if runtime_mat != stones[2]:
                    ob.data=make_runtime_plate_derivative(ob.data,[.9375,.9375])
                for i in range(len(ob.data.materials)):ob.data.materials[i]=runtime_mat
        for rec in imports:
            if rec["role"]==role:
                rec["runtime"]={"file":path.name,"sha256":digest,"objects":len(objs)}
    bpy.ops.object.select_all(action="DESELECT")
    for ob in bpy.context.view_layer.objects:
        if not ob.hide_render and not ob.hide_get() and ob.type in {"MESH","CURVE","EMPTY"}:ob.select_set(True)


roles, imports = imported()
if "terrain" not in roles: terrain()
if "arch" not in roles: temporary_arch()
walls();paving()
# Fallback vegetation samples our baseline surface only; never root it into an unrelated imported mesh.
if not ({"terrain","habitat"} & roles): flora()
ocean();shades()
if args.finish:
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"adapters"))
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from finish import detail
    evidence=detail(bpy,scene,mesh,mat,Stones,stones,rock,ground,foam,rng,sets)
    scene['site_report']=json.dumps(evidence)
    (out/'site.json').write_text(json.dumps(evidence,indent=2))
    # Match reference exposure and lighting for the improvement check.
cams = {
    "shore":cam("Shore · matched",(7.15,-12.75,2.15),(-.44,.62,1.33),36),
    "threshold":cam("Threshold · player",(0.38,-6.30,1.68),(0,.18,2.29),30),
    "rear":cam("Rear · held out",(-10.25,11.55,4.75),(0,1.38,1.72),37),
    "masonry":cam("Stone craft · diagnostic",(1.46,-3.9,1.79),(.92,.16,1.72),54),
    "promontory":cam("Promontory · diagnostic",(12.3,-15.7,3.1),(0.7,-1.15,.30),37),
    "surf":cam("Waterline · diagnostic",(5.1,-11.8,-1.84),(1.1,-3.0,-.55),31),
    "survey":cam("Above · diagnostic",(-4,-2,14),(0,1.5,.4),28),
    "player":cam("Walking · diagnostic",(.25,1.35,1.67),(0,6,2.53),19),
}
tour=cam("Editable cinematic camera",(7.15,-12.75,2.15),(-.44,.62,1.33),36)
for frame,eye,target in [(1,(7.15,-12.75,2.15),(-.44,.62,1.33)),(49,(3.1,-9,2.1),(0,.2,1.85)),(97,(.18,-4.1,1.81),(0,1.28,1.92)),(145,(-.18,1.6,1.74),(-.50,6.30,1.82))]:
    set_pose(tour,eye,target)
    for field in ("location","rotation_euler"):tour.keyframe_insert(data_path=field,frame=frame)
rail = None
if "camera_rail" in recipe:
    railpath=(base/recipe["camera_rail"]).resolve()
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"adapters"))
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
    from production_camera_rail import create_rail
    request=json.loads(railpath.read_text(encoding="utf-8-sig"))
    camera, rail=create_rail(scene,request,name="Coastal sanctuary authored route",activate=True)
    scene.camera=camera
    (out/"camera-rail.json").write_text(json.dumps(rail,indent=2)+"\n",encoding="utf-8")
else:
    scene.camera=tour
scene.frame_set(1)
bpy.context.view_layer.update()
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(out/"Sanctuary.blend"))
bpy.ops.export_scene.gltf(filepath=str(out/"Sanctuary.glb"), export_format="GLB",
    export_cameras=False, export_lights=False, export_animations=False,
    export_morph=False)
# Delay swaps until after native stills; then export a separately authored optimized deliverable.
# The source blend was already saved and is not modified.
def sha(name):
    with (out/name).open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
receipt={"scene_id":scene["scene_id"],"units":"m","space":"Z_UP","frames":[scene.frame_start,scene.frame_end],"fps":scene.render.fps,"camera_rail":rail,"device":args.device,
         "imports":imports,"artifacts":{n:sha(n) for n in ("Sanctuary.blend","Sanctuary.glb")},
         "camera_controls": {n:{
              "camera_to_world":[float(x) for row in o.matrix_world for x in row],"horizontal_fov_deg":math.degrees(o.data.angle_x),
              "resolution":[scene.render.resolution_x,scene.render.resolution_y],"focal_length_mm":o.data.lens,
              "exposure":scene.view_settings.exposure,"lighting_id":"coastal-overcast-v1","renderer":"CYCLES",
              "samples":args.samples,"seed":scene.cycles.seed} for n,o in cams.items()},
         "runtime_coordinate_map":"(x,y,z) Blender → (x,z,-y) Three.js",
         "route":{"x":[-2.50,2.50],"y":[-5.18,6.03],"threshold_clear_x":[-0.78,.78],"headroom_m":2.4,"entrance_y":0}}
(out/"scene.json").write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf-8")
if args.render:
    for name in (tuple(cams) if args.finish else ("shore","threshold","rear")):
        scene.camera=cams[name];scene.render.filepath=str(out/(name+".png"))
        bpy.ops.render.render(write_still=True)

if any(row.get("runtime_path") for row in recipe.get("imports",[])):
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"adapters"))
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
    runtime_overlay()
    if args.finish:
        # Procedural sockets do not survive glTF. Use the authored linear base color.
        for ob in bpy.context.selected_objects:
            if ob.type!='MESH':continue
            if ob.get('assembly_role')=='terrain':
                for m in ob.data.materials:
                    if m and m.name.startswith('Bedrock_glTF') and ob.data.color_attributes:
                        m.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=(1,1,1,1)
            if ob.get('assembly_role'):continue
            for m in ob.data.materials:
                if not m or not m.node_tree:continue
                bs=m.node_tree.nodes.get('Principled BSDF')
                if not bs:continue
                for socket in ('Base Color','Normal'):
                    for link in list(bs.inputs[socket].links):m.node_tree.links.remove(link)
                bs.inputs['Base Color'].default_value=m.diffuse_color
    bpy.ops.export_scene.gltf(filepath=str(out/"Sanctuary.glb"), export_format="GLB", use_selection=True,
        export_cameras=False, export_lights=False, export_animations=False, export_morph=False)
    receipt["artifacts"]["Sanctuary.glb"]=sha("Sanctuary.glb")
    receipt["imports"]=imports
    if args.finish:
        receipt['route'].update(x=[-2.10,2.10],y=[-5.18,5.58],stairs=evidence['stairs'],objective=[0.,5.92])
        receipt['shore']=evidence['shore_segments']
    (out/"scene.json").write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf-8")
