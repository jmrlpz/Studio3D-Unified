"""Optional Blender-native construction helpers. Units are metres. All results stay editable."""
import bpy, bmesh, math, random
from math import sin, cos, tau, exp
from mathutils import Vector, noise

def mesh(name, verts, faces, smooth=True):
    data=bpy.data.meshes.new(name)
    data.from_pydata(verts,[],faces)
    if data.validate():
        raise ValueError("invalid faces in "+name)
    data.update()
    obj=bpy.data.objects.new(name,data)
    bpy.context.collection.objects.link(obj)
    for poly in data.polygons: poly.use_smooth=smooth
    return obj

def form(name, profile, segments=96, lobes=0, asymmetry=0.0, seed=1, subdiv=2, relief=0):
    """Closed surface of revolution. Ordered (radius,z) pairs, pole to pole, positive interior radii.
    Optional third number is local fluting amplitude as a fraction of radius. Relief in metres."""
    if len(profile)<3 or segments<8 or min(r[0] for r in profile[1:-1])<=0 or profile[0][0] or profile[-1][0]:
        raise ValueError("supply zero-radius ends and positive interior radii")
    phase=random.Random(seed).uniform(0,tau)
    verts=[(0,0,profile[0][1])]
    faces=[]
    scale=max(p[0] for p in profile)
    for i,row in enumerate(profile[1:-1]):
        r,z=row[:2]
        t=(i+1)/(len(profile)-1)
        for j in range(segments):
            a=tau*j/segments
            fold=(row[2] if len(row)>2 else .025)*cos(lobes*a+phase+t*.6) if lobes else 0
            shape=asymmetry*(.55*sin(2*a+phase+t*2)+.32*cos(3*a-t)+.13*sin(7*a+phase))
            d=r*(1+fold+shape)
            if relief:
                d+=min(1,r/scale*4)*relief*noise.noise(Vector((r*cos(a),r*sin(a),z))*6/scale+Vector((phase,0,0)))
            verts.append((d*cos(a)+scale*asymmetry*sin(t*math.pi)*sin(t*5),d*sin(a),z+r*asymmetry*.3*cos(a+phase)))
            k=1+i*segments+j
            n=1+i*segments+(j+1)%segments
            faces.append((0,n,k) if not i else (k-segments,n-segments,n,k))
    end=len(verts)
    verts.append((0,0,profile[-1][1]))
    for j in range(segments):
        faces.append((end-segments+j,end-segments+(j+1)%segments,end))
    obj=mesh(name,verts,faces)
    if subdiv:
        m=obj.modifiers.new("Fair profile","SUBSURF")
        m.levels=m.render_levels=subdiv
    return obj

def settle(obj, height=0.0):
    bpy.context.view_layer.update()
    ev=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    data=ev.to_mesh()
    try: dz=height-min((ev.matrix_world@v.co).z for v in data.vertices)
    finally: ev.to_mesh_clear()
    world=obj.matrix_world.copy()
    world.translation.z+=dz
    obj.matrix_world=world
    bpy.context.view_layer.update()
    return dz

def aim(obj,target):
    obj.rotation_euler=(Vector(target)-obj.location).to_track_quat("-Z","Y").to_euler()

def camera(eye,target,lens=52,fstop=None,sensor=36):
    data=bpy.data.cameras.new("Lens")
    data.lens=lens
    data.sensor_width=sensor
    data.sensor_fit="HORIZONTAL"
    data.clip_start=.001
    cam=bpy.data.objects.new("Camera",data)
    bpy.context.collection.objects.link(cam)
    cam.location=eye
    aim(cam,target)
    if fstop:
        data.dof.use_dof=True
        data.dof.focus_distance=(Vector(target)-cam.location).length
        data.dof.aperture_fstop=fstop
    bpy.context.scene.camera=cam
    return cam

def area(name,eye,target,watts,size,color=(1,1,1),height=None):
    light=bpy.data.lights.new(name,"AREA")
    light.energy=watts
    light.color=color
    light.size=size
    if height:
        light.shape="RECTANGLE"
        light.size_y=height
    obj=bpy.data.objects.new(name,light)
    bpy.context.collection.objects.link(obj)
    obj.location=eye
    aim(obj,target)
    return obj

# Linear starting colors, perceptual roughness, IOR, characteristic feature spacing and relief in metres.
SURFACES={
    "stone":((.17,.155,.14),.68,1.52,.014,.00028),
    "wood":((.23,.099,.038),.42,1.48,.005,.000085),
    "metal":((.65,.59,.47),.27,1.5,.0008,.000003),
    "glass":((.99,.995,1),.025,1.51,.004,0),
    "liquid":((.97,.99,1),.045,1.333,.023,0),
    "skin":((.48,.207,.14),.48,1.4,.0006,.000018),
    "vegetation":((.064,.19,.021),.46,1.43,.003,.000027),
    "organic":((.34,.17,.031),.36,1.43,.003,.000035),
    "ceramic":((.55,.61,.65),.24,1.5,.002,.000009)
}

def material(kind,color=None,roughness=None,spacing=None,relief=None,weather=0,name=None):
    if kind not in SURFACES: raise ValueError("choose from "+str(list(SURFACES)))
    base,rough,ior,period,depth=SURFACES[kind]
    base=base if color is None else color
    rough=rough if roughness is None else roughness
    period=period if spacing is None else spacing
    depth=depth if relief is None else relief
    if not (0<=rough<=1 and period>0 and depth>=0 and 0<=weather<=1): raise ValueError("invalid surface parameters")
    mat=bpy.data.materials.new(name or kind.title())
    mat.use_nodes=True
    tree=mat.node_tree
    nodes=tree.nodes
    link=tree.links.new
    bs=nodes.get("Principled BSDF")
    bs.location=(530,180)
    nodes.get("Material Output").location=(880,180)
    def node(t,x,y,label):
        n=nodes.new("ShaderNode"+t)
        n.location=(x,y)
        n.label=label
        return n
    def put(s,v):
        if isinstance(v,bpy.types.NodeSocket): link(v,s)
        else: s.default_value=v
    def mathop(op,a,b,x,y):
        n=node("Math",x,y,op.title())
        n.operation=op
        put(n.inputs[0],a)
        put(n.inputs[1],b)
        return n.outputs[0]
    def ramp(source,stops,x,y,label):
        n=node("ValToRGB",x,y,label)
        link(source,n.inputs[0])
        for i,(pos,rgb) in enumerate(stops):
            item=n.color_ramp.elements[i] if i<2 else n.color_ramp.elements.new(pos)
            item.position=pos
            item.color=(*rgb,1)
        return n.outputs[0]
    def texture(vec,scale,x,y,label):
        n=node("TexNoise",x,y,label)
        link(vec,n.inputs["Vector"])
        n.inputs["Scale"].default_value=scale
        n.inputs["Detail"].default_value=3
        n.inputs["Roughness"].default_value=.55
        return n.outputs["Fac"]
    def tone(k): return tuple(min(1,max(0,c*k)) for c in base)
    b=bs.inputs
    put(b["Base Color"],(*base,1))
    put(b["Roughness"],rough)
    put(b["IOR"],ior)
    put(b["Metallic"],float(kind=="metal"))
    if kind in ("liquid","glass"): put(b["Transmission Weight"],1)
    if kind in ("skin","organic","vegetation"):
        put(b["Subsurface Weight"],{"skin":.24,"organic":.095,"vegetation":.16}[kind])
        put(b["Subsurface Scale"],{"skin":.0016,"organic":.001,"vegetation":.00025}[kind])
        put(b["Subsurface Radius"],(.6,1,.32) if kind=="vegetation" else (1,.48,.26))
    if kind=="ceramic": put(b["Coat Weight"],.32)
    if kind=="metal" and b.get("Anisotropic IOR Level"): put(b["Anisotropic IOR Level"],.35)
    mat["feature_m"]=period
    if not depth and not weather: return mat
    coord=node("TexCoord",-1440,180,"Local metres · apply object scale").outputs["Object"]
    vec=coord
    if kind in ("wood","metal","vegetation"):
        n=node("VectorMath",-1190,40,"Along local X")
        n.operation="MULTIPLY"
        link(coord,n.inputs[0])
        n.inputs[1].default_value=(.06,1,1) if kind!="vegetation" else (.3,1,1)
        vec=n.outputs[0]
    if kind in ("wood","stone"):
        warp=node("TexNoise",-1440,730,"Slow growth deflection")
        link(coord,warp.inputs["Vector"])
        warp.inputs["Scale"].default_value=.035/period
        warp.inputs["Detail"].default_value=2
        scale=node("VectorMath",-1240,735,"Irregular curvature")
        scale.operation="SCALE"
        link(warp.outputs["Color"],scale.inputs[0])
        scale.inputs["Scale"].default_value=period*(5 if kind=="wood" else 1.8)
        plus=node("VectorMath",-1150,415,"Local distortion")
        plus.operation="ADD"
        link(vec,plus.inputs[0])
        link(scale.outputs[0],plus.inputs[1])
        vec=plus.outputs[0]
    micro=texture(vec,3/period,-930,-360,"Surface breakup")
    pattern=texture(vec,1/period,-920,60,"Directional structure")
    if kind=="wood":
        wave=node("TexWave",-925,520,"Growth around longitudinal axis")
        wave.wave_type="RINGS"
        wave.rings_direction="X"
        wave.inputs["Scale"].default_value=.45/period
        wave.inputs["Distortion"].default_value=3.2
        wave.inputs["Detail Scale"].default_value=.045/period
        link(vec,wave.inputs["Vector"])
        pattern=mathop("ADD",mathop("MULTIPLY",wave.outputs[0],.26,-660,420),
                       mathop("MULTIPLY",pattern,.74,-660,200),-465,280)
    elif kind in ("stone","organic","skin"):
        cells=node("TexVoronoi",-930,510,"Mineral interfaces" if kind=="stone" else "Pores")
        cells.feature="DISTANCE_TO_EDGE" if kind=="stone" else "F1"
        cells.inputs["Scale"].default_value=1.8/period
        link(vec,cells.inputs[0])
        mask=mathop("LESS_THAN",cells.outputs[0],.035 if kind=="stone" else .093,-690,490)
        pattern=mathop("ADD",pattern,mathop("MULTIPLY",mask,-.085 if kind!="organic" else .29,-490,500),-310,355)
    if kind!="metal":
        amplitude={"stone":.45,"wood":.48,"ceramic":.035,"skin":.08,"vegetation":.4}.get(kind,.23)
        pigment=ramp(pattern,[(.22,tone(1-amplitude)),(.78,tone(1+amplitude))],-80,410,"Pigment")
        if weather:
            geo=node("NewGeometry",-670,880,"World exposure")
            sep=node("SeparateXYZ",-455,820,"Up-facing deposition")
            link(geo.outputs["Normal"],sep.inputs[0])
            dust=node("MixRGB",205,710,"Settled dust")
            put(dust.inputs[0],mathop("MULTIPLY",mathop("MAXIMUM",sep.outputs["Z"],0,-245,850),weather,-48,810))
            put(dust.inputs[1],pigment)
            put(dust.inputs[2],(.35,.29,.23,1))
            pigment=dust.outputs[0]
        put(b["Base Color"],pigment)
    rng=node("MapRange",-75,35,"Microsurface spread")
    put(rng.inputs[0],micro)
    put(rng.inputs["To Min"],max(0,rough-.095))
    put(rng.inputs["To Max"],min(1,rough+.095))
    put(b["Roughness"],rng.outputs[0])
    if depth:
        bump=node("Bump",200,-270,"Height in metres")
        put(bump.inputs["Distance"],depth)
        put(bump.inputs["Strength"],.55)
        put(bump.inputs["Height"],mathop("ADD",pattern,mathop("MULTIPLY",micro,.34,-480,-310),-260,-240))
        put(b["Normal"],bump.outputs[0])
    return mat

def landscape(width=8,steps=48,seed=8,plants=55,water_level=0,erosion=5,wind=.12):
    """Editable demonstration terrain with thermal relaxation, pooled water and slope-selected growth."""
    rng=random.Random(seed)
    if not (4<=steps<=256 and 0<=plants<=5000 and width>0 and 0<=erosion<=50): raise ValueError("landscape budget")
    inc=width/steps
    pts=[]
    for j in range(steps+1):
        for i in range(steps+1):
            x,y=i*inc-width/2,j*inc-width/2
            f=noise.fractal(Vector((x,y,seed))*2.6/width,.98,2,5)
            valley=exp(-((x/width-.15*sin(y*5/width))/.14)**2)
            pts.append([x,y,width*(.081*f+.047-.105*valley)])
    n=steps+1
    # Conservative, simultaneous talus transfer.
    for _ in range(erosion):
        delta=[0.]*len(pts)
        for j in range(1,steps):
            for i in range(1,steps):
                k=j*n+i
                other=min((k-1,k+1,k-n,k+n),key=lambda l:pts[l][2])
                moved=max(0,pts[k][2]-pts[other][2]-.55*inc)*.24
                delta[k]-=moved
                delta[other]+=moved
        for row,d in zip(pts,delta): row[2]+=d
    faces=[(k,k+1,k+n+1,k+n) for k in range(len(pts)-n) if k%n<steps]
    ground=mesh("Watershed",pts,faces)
    soil=material("stone",(.093,.079,.049),spacing=.13,weather=.04)
    grass=material("stone",(.053,.082,.014),spacing=.055,weather=.01)
    ground.data.materials.append(soil)
    ground.data.materials.append(grass)
    for poly in ground.data.polygons:
        if poly.center.z>water_level+width*.009 and poly.normal.z>.85: poly.material_index=1
    wet=mesh("Current",[(x,y,water_level) for x,y,z in pts],faces)
    water=material("liquid",roughness=.054,relief=.00005)
    nodes=water.node_tree.nodes
    absorption=nodes.new("ShaderNodeVolumeAbsorption")
    absorption.location=(505,-500)
    absorption.inputs["Color"].default_value=(.035,.57,.63,1)
    absorption.inputs["Density"].default_value=2.8
    water.node_tree.links.new(absorption.outputs[0],nodes.get("Material Output").inputs["Volume"])
    wet.data.materials.append(water)
    wet.shape_key_add(name="Calm")
    for k in range(2):
        key=wet.shape_key_add(name="Ripple"+str(k))
        for v in key.data:
            x,y,z=v.co
            v.co.z+=inc*.03*(sin(3*x+7*y+k*tau/4)+.5*sin(8*y-x+k*tau/4))
        for frame in range(1,98,6):
            key.value=.5+.5*cos((frame-1)*tau/96+k*tau/4)
            key.keyframe_insert(data_path="value",frame=frame)
    thick=wet.modifiers.new("Submerged depth","SOLIDIFY")
    thick.thickness=width*.2
    sites=[v for v in ground.data.vertices if v.co.z>water_level+inc*.04 and v.normal.z>.8]
    rng.shuffle(sites)
    blades=[]
    palette=[material("vegetation",(.027,.058+k*.028,.008),spacing=.012) for k in range(6)]
    for v in sites:
        if len(blades)>=plants: break
        if rng.random()>.15+.75*exp(-(v.co.z-water_level)/(.024*width)): continue
        verts,fs=[],[]
        h=width*rng.uniform(.017,.046)
        for j in range(rng.randint(5,9)):
            a=j*2.4
            dx,dy=h*cos(a),h*sin(a)
            base=len(verts)
            f=rng.uniform(.48,1)
            for layer in range(5):
                t=layer/4
                for side in (-1,1):
                    w=side*(1-t*.98)*.035
                    verts.append((dx*t*t*.38-dy*w,dy*t*t*.38+dx*w,h*(f*t-.19*t*t-.025)))
                i=base+2*layer
                if layer: fs.append((i-2,i-1,i+1,i))
        leaf=mesh("Sedge",verts,fs)
        leaf.location=v.co
        leaf.data.materials.append(rng.choice(palette))
        leaf.shape_key_add(name="Still")
        gust=leaf.shape_key_add(name="Wind")
        for pt in gust.data: pt.co.x+=wind*max(pt.co.z,0)**2/h
        for frame in range(1,98,12):
            gust.value=.5+.46*sin(v.co.x*2+v.co.y+(frame-1)*tau/48)
            gust.keyframe_insert(data_path="value",frame=frame)
        blades.append(leaf)
    return ground,wet,blades

def simulate(obj,kind="ACTIVE",mass=1,friction=.5,bounce=.1):
    """Create an actual Blender physics participant. Bake in a copy for arbitrary seeks."""
    if kind not in ("ACTIVE","PASSIVE","SOFT") or mass<=0 or not 0<=friction<=1 or not 0<=bounce<=1:
        raise ValueError("invalid simulation input")
    with bpy.context.temp_override(object=obj,active_object=obj,selected_objects=[obj]):
        if kind=="SOFT":
            mod=obj.modifiers.new("Compliant","SOFT_BODY")
            mod.settings.use_goal=False
            mod.settings.mass=mass
            mod.settings.use_edges=True
            return mod
        if not obj.rigid_body: bpy.ops.rigidbody.object_add()
        body=obj.rigid_body
        body.type=kind
        body.collision_shape="BOX" if kind=="PASSIVE" else "CONVEX_HULL"
        body.mass=mass
        body.friction=friction
        body.restitution=bounce
        body.use_margin=True
        body.collision_margin=.001
        if kind=="PASSIVE": obj.modifiers.new("Soft collision","COLLISION")
        return body

def haze(container,extinction=.035,anisotropy=.2):
    if extinction<0 or not -1<anisotropy<1: raise ValueError("invalid volume")
    mat=bpy.data.materials.new("Suspended particles")
    mat.use_nodes=True
    tree=mat.node_tree
    tree.nodes.remove(tree.nodes.get("Principled BSDF"))
    scatter=tree.nodes.new("ShaderNodeVolumeScatter")
    scatter.inputs["Density"].default_value=extinction
    scatter.inputs["Anisotropy"].default_value=anisotropy
    tree.links.new(scatter.outputs[0],tree.nodes.get("Material Output").inputs["Volume"])
    container.data.materials.append(mat)
    return mat
