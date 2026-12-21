"""Matched editable forest floor authoring; run via Blender as shown in the lane report."""
import argparse, hashlib, json, math, random, sys, time
from pathlib import Path
from math import sin, cos, pi, tau, sqrt, exp
import bpy
from mathutils import Vector, Matrix

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from studio3d.tech_habitat_fields import Patch, habitat_weight

p=argparse.ArgumentParser()
p.add_argument('--out',type=Path,required=True)
p.add_argument('--arm',choices=['native','placed','coupled'],required=True)
p.add_argument('--transfer',action='store_true')
p.add_argument('--quick',action='store_true')
p.add_argument('--geometry-only',action='store_true',help='Save the exact scene without starting a render')
args=p.parse_args(sys.argv[sys.argv.index('--')+1:])
out=args.out.resolve()
out.mkdir(parents=True,exist_ok=False)
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
r=random.Random(2308+int(args.transfer))
rx,ry=(-.23,.13) if args.transfer else (.03,.19)
M=(Patch(rx-.36,ry+.04,.22,.083,1.15,.68),Patch(rx-.04,ry-.26,.29,.082,.21,.94),
   Patch(rx+.35,ry-.15,.19,.093,.82,.85),Patch(rx-.54,ry+.32,.12,.19,.01,.75))
L=(Patch(rx-.53,ry-.30,.29,.094,.73,.91),Patch(rx+.51,ry-.23,.33,.14,.62,.87),
   Patch(rx+.25,ry+.43,.26,.10,-.22,.68),Patch(rx-.18,ry-.62,.19,.09,.52,.84))
def nv(x,y,z):
    # Integer lattice noise keeps shape reproducible across independent headless Blender starts.
    i,j,k=math.floor(x),math.floor(y),math.floor(z)
    a,b,c=x-i,y-j,z-k
    a,b,c=(t*t*(3-2*t) for t in (a,b,c))
    v=0.
    for di,wi in ((0,1-a),(1,a)):
        for dj,wj in ((0,1-b),(1,b)):
            for dk,wk in ((0,1-c),(1,c)):
                h=((i+di)*73856093 ^ (j+dj)*19349663 ^ (k+dk)*83492791 ^ 946387) & 0xffffffff
                h=(h^(h>>16))*0x7feb352d & 0xffffffff
                h=(h^(h>>15))*0x846ca68b & 0xffffffff
                h=h^(h>>16)
                v+=(h/(2**31)-1.)*wi*wj*wk
    return v
def h(x,y):
    return (-.032 if args.transfer else .015)*x+.035*y+.031*nv(x*3,y*3,2)+.012*nv(x*9,y*8,4)-.024*exp(-17*((x-rx+.12)**2+(y-ry+.31)**2))
def breakup(x,y):
    return .49+.51*max(0,min(1,.58+.50*nv(10*x,9*y,12)+.22*nv(19*x,20*y,5)))
def moss_w(x,y):return habitat_weight(x,y,M,background=.035,breakup=breakup(x,y))
def litter_w(x,y):return habitat_weight(x,y,L,background=.06,breakup=.75+.25*breakup(y,x))

def mesh(name,v,f,mats,mi=None):
    m=bpy.data.meshes.new(name);m.from_pydata(v,[],f);m.update()
    for ma in mats:m.materials.append(ma)
    for i,poly in enumerate(m.polygons):
        poly.use_smooth=True
        if mi:poly.material_index=mi[i]
    ob=bpy.data.objects.new(name,m);s.collection.objects.link(ob);return ob
def group(name):
    c=bpy.data.collections.new(name);s.collection.children.link(c);return c

def material(name,a,b,rough,scale,relief,soil=False,rock=False,leaf=False):
    m=bpy.data.materials.new(name);m.use_nodes=True;n=m.node_tree.nodes;k=m.node_tree.links.new
    bs=n.get('Principled BSDF');bs.inputs['Roughness'].default_value=rough
    geo=n.new('ShaderNodeNewGeometry')
    def tex(sc,coord=None):
        z=n.new('ShaderNodeTexNoise');z.inputs['Scale'].default_value=sc;z.inputs['Detail'].default_value=4
        k(geo.outputs['Position'] if coord is None else coord,z.inputs['Vector']);return z.outputs['Fac']
    def mix(c1,c2,t):
        z=n.new('ShaderNodeMixRGB')
        for i,v in enumerate((t,c1,c2)):
            if isinstance(v,(float,int,tuple)):z.inputs[i].default_value=v
            else:k(v,z.inputs[i])
        return z.outputs[0]
    q=None
    if rock:
        v=n.new('ShaderNodeVectorMath');v.operation='MULTIPLY'
        k(geo.outputs['Position'],v.inputs[0]);v.inputs[1].default_value=(2.5,2.5,21)
        q=v.outputs[0]
    col=mix((*a,1),(*b,1),tex(scale,q))
    if rock:
        wave=n.new('ShaderNodeTexWave');wave.wave_type='BANDS';wave.bands_direction='Z'
        wave.inputs['Scale'].default_value=1.04;wave.inputs['Distortion'].default_value=1.07
        wave.inputs['Detail'].default_value=5;wave.inputs['Detail Scale'].default_value=1.5
        k(q,wave.inputs['Vector'])
        ramp=n.new('ShaderNodeValToRGB')
        ramp.color_ramp.elements[0].position=.72
        ramp.color_ramp.elements[1].position=.97
        ramp.color_ramp.elements[0].color=(0,0,0,1)
        ramp.color_ramp.elements[1].color=(.29,.29,.29,1)
        k(wave.outputs['Fac'],ramp.inputs[0])
        col=mix(col,(.25,.23,.174,1),ramp.outputs[0])
    if soil:
        attr=n.new('ShaderNodeAttribute');attr.attribute_name='habitat_moisture'
        d=mix((.025,.041,.014,1),(.115,.119,.065,1),tex(31))
        col=mix(col,d,attr.outputs['Fac'])
        mn=n.new('ShaderNodeMapRange');mn.inputs['To Min'].default_value=rough;mn.inputs['To Max'].default_value=.49
        k(attr.outputs['Fac'],mn.inputs['Value']);k(mn.outputs[0],bs.inputs['Roughness'])
    if leaf:
        bs.inputs['Coat Weight'].default_value=.12;bs.inputs['Subsurface Weight'].default_value=.06
    k(col,bs.inputs['Base Color'])
    b=n.new('ShaderNodeBump');b.inputs['Distance'].default_value=relief;b.inputs['Strength'].default_value=.40
    k(tex(scale*7),b.inputs['Height']);k(b.outputs[0],bs.inputs['Normal']);return m

soil=material('Ferric earth / point moisture',(.044,.025,.013),(.18,.123,.067),.86,42,.008,soil=True)
rockmat=material('Split stone / mineral lamina',(.038,.042,.041),(.24,.224,.190),.77,5.8,.009,rock=True)
small=material('Darker silt stones',(.04,.031,.02),(.11,.09,.07),.86,31,.004)
mossmat=material('Star moss / healthy olive',(.019,.045,.008),(.149,.225,.045),.80,91,.001,leaf=True)
darkm=material('Star moss / shaded stems',(.017,.030,.009),(.087,.117,.019),.82,99,.001,leaf=True)
pal=[material('Ochre beech',(.071,.022,.008),(.342,.158,.039),.64,98,.001,leaf=True),
     material('Copper beech',(.058,.014,.005),(.238,.086,.022),.67,85,.001,leaf=True),
     material('Gold birch',(.117,.055,.01),(.403,.222,.053),.64,84,.001,leaf=True),
     material('Faded olive',(.045,.047,.014),(.186,.159,.057),.73,109,.001,leaf=True),
     material('Central veins',(.057,.027,.010),(.219,.126,.036),.71,110,.001,leaf=True)]
N=109;J=87
pts=[(x,y,h(x,y)) for j in range(J) for i in range(N)
     for x,y in [(-1.31+2.62*i/(N-1),-1.07+2.14*j/(J-1))]]
terrain=mesh('Damp forest hollow / terrain',pts,[(i,i+1,i+1+N,i+N) for j in range(J-1)
             for a in range(N-1) for i in (j*N+a,)],[soil])
moist=terrain.data.attributes.new('habitat_moisture','FLOAT','POINT')
for cell,(x,y,z) in zip(moist.data,pts):
    cell.value=.095 if args.arm!='coupled' else .085+.83*moss_w(x,y)

def stone(name,x,y,sizes,ang,mat,seed):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4 if sizes[0]>.20 else 2,radius=1,location=(x,y,h(x,y)+.28*sizes[2]))
    o=bpy.context.object;o.name=name;o.rotation_euler.z=ang;o.data.materials.append(mat)
    for v in o.data.vertices:
        a,b,c=v.co
        d=1+.15*nv(a*3,b*3,c+seed)+.055*nv(a*9,b*9,c*8+seed)
        f=min(c,.58+.32*a-.12*b,.78-.41*a+.07*b)
        v.co=(a*sizes[0]*d,b*sizes[1]*d,sizes[2]*(f*d+.046*sin(a*11+b*2)))
    for f in o.data.polygons:f.use_smooth=sizes[0]>.038
    return o

q0=.33 if args.transfer else -.30
rock_specs=[(rx,ry,.42,.23,.29,q0),(rx+.30,ry+.10,.22,.16,.19,q0-.38),(rx-.27,ry+.13,.19,.145,.14,q0+.45)]
for i,(x,y,a,b,c,q) in enumerate(rock_specs):
    stone(f'Delaminated stone {i+1}',x,y,(a,b,c),q,rockmat,i*.39+2.)
for i in range(172):
    x,y=r.uniform(-1.25,1.25),r.uniform(-1,1)
    l=r.uniform(.004,.025)*(1.57 if i<35 else 1.)
    if i<50:x=rx+x*.55;y=ry+y*.63
    stone(f'Shard {i:03}',x,y,(l,l*r.uniform(.57,.94),l*r.uniform(.4,.79)),r.random()*tau,
          small if i%4 else rockmat,i*.17)

def duff():
    # Sediment-size bark, broken veins and soil crumbs, separate from the study's placement variables.
    rg=random.Random(10688)
    v=[]; faces=[];ids=[]
    for i in range(1480):
        X,Y=rg.uniform(-1.2,1.2),rg.uniform(-1.0,.98)
        leave=rg.random()
        if leave>.71+.17*nv(7*X,7*Y,2):continue
        Z=h(X,Y)
        a=rg.random()*tau
        l=.003+(rg.random()**2.5)*.032
        w=l*rg.uniform(.2,.61)
        j=len(v)
        for u,t,z in [(-l,-w,0),(.48*l,-w,.0005),(l,.55*w,.001),
                      (-.40*l,w,.00075),(.15*l,.17*w,.0028+rg.random()*.0022)]:
            v.append((X+cos(a)*u-sin(a)*t,Y+sin(a)*u+cos(a)*t,Z+z))
        for e in range(4):
            faces.append((j+e,j+(e+1)%4,j+4));ids.append(rg.choice((0,0,0,1,2)))
    return mesh('Mineral grains and curled decomposed duff',v,faces,[small,pal[1],pal[3]],ids)
duff()

def leaf(k):
    rng=random.Random(681+k)
    ell=rng.uniform(.06,.116);w=rng.uniform(.014,.028);cu=rng.uniform(.012,.024)
    twist=rng.uniform(-.024,.025);edge=.20 if k%3==0 else .09
    v=[];f=[];idx=[]
    def srf(t,q):
        u=sin(pi*t)**(.74 if k%3==0 else 1.1)
        return (ell*(t-.42),twist*sin(t*pi)+q*w*u*(1+edge*sin(t*69+q)),
                .002*sin(9*t+k)+(t-.46)**2*cu*3.1+.013*q*q*u*(.62+.54*sin(4*t+.35*q)))
    for i in range(25):
        for j in range(9):v.append(srf(i/24,(j-4)/4))
    for i in range(24):
        for j in range(8):
            a=i*9+j;f.append((a,a+9,a+10,a+1));idx.append(k%4)
    def vein(samples,ww):
        for i,(t,q) in enumerate(samples):
            a,b,c=srf(t,q);w=ww*(1-.70*i/(len(samples)-1))*((-1 if q<0 else 1))
            z=len(v);v.extend([(a-w*.71,b+w,c+.00028),(a+w*.71,b-w,c+.00028)])
            if i:f.append((z-2,z-1,z+1,z));idx.append(4)
    vein([(i/19,0) for i in range(20)],.00080)
    for t in (.14,.25,.37,.49,.61,.72,.83):
        for sign in [-1,1]:vein([(t,0),(t+.052,.45*sign),(t+.11,.88*sign)],.00030)
    low=min(z for _,_,z in v)
    return mesh(f'Leaf {k+1:02}',[(x,y,z-low) for x,y,z in v],f,pal,idx)

def moss(k):
    rng=random.Random(163+k)
    v=[];f=[];idx=[]
    for j in range(31):
        az=rng.random()*tau;rr=sqrt(rng.random())*rng.uniform(.014,.044)
        x,y=rr*cos(az),rr*sin(az)
        hh=rng.uniform(.007,.024)*(1-.28*rr/.044)
        for m in range(3):
            d=az+m*2.41;dx,dy=cos(d),sin(d);q=len(v)
            w=rng.uniform(.0012,.0027);lean=rng.uniform(.003,.011)
            for t in (0,.30,.60,1):
                v.extend([(x+lean*t*t*dx+dy*w*(1-t)*a,y+lean*t*t*dy-dx*w*(1-t)*a,hh*t-.0025) for a in (-1,1)])
            for z in (q,q+2,q+4):f.append((z,z+1,z+3,z+2));idx.append(int(j%5==0))
    return mesh(f'Moss pad {k+1}',v,f,[mossmat,darkm],idx)

LF=[leaf(i) for i in range(12)];MF=[moss(i) for i in range(5)]
cat=group('Editable species library / ground sole data')
for i,o in enumerate(LF+MF):
    s.collection.objects.unlink(o);cat.objects.link(o);o.location=(14,i*.24,0)
bpy.context.view_layer.update()
ev=terrain.evaluated_get(bpy.context.evaluated_depsgraph_get())
def hit(x,y):
    ok,p,n,k=ev.ray_cast(Vector((x,y,1)),Vector((0,0,-1)))
    return (p.z,n) if ok else None
def rock_mask(x,y,r):
    for X,Y,A,B,Z,a in rock_specs:
        c,s=cos(a),sin(a);u=x-X;v=y-Y
        if ((c*u+s*v)/(.91*A+r))**2+((-s*u+c*v)/(.91*B+r))**2<1:return True
    return False
def scatter(label,src,count,weight):
    col=group('Grounded '+label);R=random.Random(5429 if label=='leaf' else 4536)
    rows=[];attempt=0;keepout=0;weights=[]
    while len(rows)<count and attempt<8000:
        attempt+=1
        x,y=R.uniform(-1.12,1.12),R.uniform(-.93,.91)
        f=R.uniform(.67,1.35);zaxis=R.uniform(0,tau);choose=R.random();asset=R.choice(src)
        rad=(.014 if label=='leaf' else .019)*f
        if rock_mask(x,y,rad):keepout+=1;continue
        if any((x-u)**2+(y-v)**2<(rad+w)**2 for u,v,w in rows):continue
        w=weight(x,y)
        if args.arm!='native' and choose>w:continue
        z,n=hit(x,y)
        M=n.to_track_quat('Z','Y').to_matrix().to_4x4()@Matrix.Rotation(zaxis,4,'Z')@Matrix.Scale(f,4)
        close=[]
        if label=='leaf':
            for i in range(25):
                for j in (0,2,4,6,8):
                    q=M@asset.data.vertices[i*9+j].co
                    ph=hit(x+q.x,y+q.y)
                    if ph:close.append(z+q.z-ph[0])
        ob=bpy.data.objects.new(f'{label} {len(rows)+1:03}',asset.data)
        col.objects.link(ob)
        ob.matrix_world=Matrix.Translation((x,y,z-(min(close)+.00029 if close else 0)))@M
        rows.append((x,y,rad));weights.append(w)
    return {'count':len(rows),'attempts':attempt,'rock_proxies_excluded':keepout,
            'mean_authored_influence':sum(weights)/len(weights)}

stats={'leaf':scatter('leaf',LF,144,litter_w),'moss':scatter('moss',MF,160,moss_w)}

def cam(name,loc,at,len_):
    d=bpy.data.cameras.new(name);d.lens=len_;d.clip_start=.015
    o=bpy.data.objects.new(name,d);s.collection.objects.link(o)
    o.location=(loc[0]+rx,loc[1]+ry,loc[2])
    o.rotation_euler=(Vector((at[0]+rx,at[1]+ry,at[2]))-o.location).to_track_quat('-Z','Y').to_euler()
    return o
def lamp(name,loc,power,size,color):
    d=bpy.data.lights.new(name,'AREA');d.energy=power;d.shape='DISK';d.size=size;d.color=color
    o=bpy.data.objects.new(name,d);s.collection.objects.link(o);o.location=loc
    o.rotation_euler=(Vector((rx,ry,0))-o.location).to_track_quat('-Z','Y').to_euler()

s.camera=cam('Wide',(.77,-1.62,.90),(0,-.14,.057),52)
cam('Contact close',(.53,-.91,.55),(-.13,-.22,.036),65)
cam('Alternate',(-.83,-.94,.78),(.04,-.13,.065),53)
lamp('Filtered warm daylight',(-.97,-.42,1.24),57,.99,(1,.86,.69))
lamp('Cool open sky',(.74,.84,1.91),37,1.89,(.70,.83,1.))
s.world=bpy.data.worlds.new('Damp canopy sky');s.world.use_nodes=True
n=s.world.node_tree.nodes['Background'];n.inputs[0].default_value=(.35,.39,.43,1);n.inputs[1].default_value=.24
s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=4 if args.quick else 8;s.cycles.use_denoising=True
s.cycles.max_bounces=5;s.render.threads_mode='FIXED';s.render.threads=2
s.render.resolution_x=480;s.render.resolution_y=320;s.render.resolution_percentage=56 if args.quick else 100
s.render.image_settings.file_format='PNG';s.view_settings.view_transform='AgX';s.view_settings.exposure=.35
bpy.context.view_layer.update()
dest=out/'scene.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=True)
sec={}
for name in (() if args.geometry_only else ('Contact close',) if args.quick else ('Wide','Contact close','Alternate')):
    s.camera=s.objects[name];s.render.filepath=str(out/(name.lower().replace(' ','-')+'.png'))
    t=time.perf_counter();bpy.ops.render.render(write_still=True);sec[name]=time.perf_counter()-t
with (out/'metrics.json').open('w',encoding='utf8') as f:
    json.dump({'arm':args.arm,'transfer':args.transfer,'placements':stats,'render_seconds':sec,
               'scene_sha256':hashlib.sha256(dest.read_bytes()).hexdigest(),'placement_fields':{'moss':[vars(q) for q in M],'leaf':[vars(q) for q in L]}},f,indent=2)
