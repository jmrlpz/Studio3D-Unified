"""Blender factory script. Case: damaged hand-thrown glazed stoneware."""
from pathlib import Path
import bpy, sys, math, json, random, time, os, bmesh
from math import sin,cos,pi,tau,exp,sqrt
from mathutils import Vector,Euler,noise
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from studio3d.shellcraft import angular_shell

args=sys.argv[sys.argv.index('--')+1:]
out=Path(args[0]); mode=args[1]; quality=args[2]; final=quality in ('final','optix'); version=args[3] if len(args)>3 else 'v1'
views=args[4:] or ['Matched','Close','Opposite']
advanced = mode=='after'
out.mkdir(parents=True,exist_ok=True);bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene;scene.unit_settings.system='METRIC'
def clip(x):return max(0,min(1,x))
def smooth(x):x=clip(x);return x*x*(3-2*x)
def N(x,y,z):return noise.noise(Vector((x,y,z)),noise_basis='PERLIN_ORIGINAL')
def lerp(a,b,t):return (1-t)*a+t*b
def cat(s,u):
 t=clip(u)*(len(s)-1);i=min(int(t),len(s)-2);t-=i
 a,b,c,d=s[max(0,i-1)],s[i],s[i+1],s[min(len(s)-1,i+2)]
 return b+(.5*t)*(c-a+t*(2*a-5*b+4*c-d+t*(3*(b-c)+d-a)))
class G:
 def __init__(self,name):
  self.m=bpy.data.materials.new(name);self.m.use_nodes=True;self.t=self.m.node_tree;self.b=self.t.nodes.get('Principled BSDF');self.i=0
 def nn(self,ty,n):
  q=self.t.nodes.new(ty);q.label=n;q.location=(-(8-self.i//6)*213,700-self.i%6*210);self.i+=1;return q
 def put(self,x,s):
  if isinstance(x,bpy.types.NodeSocket):self.t.links.new(x,s)
  else:s.default_value=x
 def bs(self,n,x):self.put(x,self.b.inputs[n])
 def geo(self):return self.nn('ShaderNodeNewGeometry','World surfaces').outputs['Position']
 def orig(self):n=self.nn('ShaderNodeAttribute','Original vessel before shard transform');n.attribute_name='Original_m';return n.outputs['Vector']
 def vert(self,n):a=self.nn('ShaderNodeAttribute',n);a.attribute_name=n;return a.outputs['Fac']
 def op(self,op,a,b=0):
  n=self.nn('ShaderNodeMath',op);n.operation=op;self.put(a,n.inputs[0]);self.put(b,n.inputs[1]);return n.outputs[0]
 def v(self,op,a,b):
  n=self.nn('ShaderNodeVectorMath',op);n.operation=op;self.put(a,n.inputs[0]);self.put(b,n.inputs[1]);return n.outputs[0]
 def sep(self,v,k):n=self.nn('ShaderNodeSeparateXYZ','axis');self.put(v,n.inputs[0]);return n.outputs[k]
 def vor(self,p,s):
  n=self.nn('ShaderNodeTexVoronoi','Tension cells');n.feature='DISTANCE_TO_EDGE';self.put(p,n.inputs[0]);n.inputs['Scale'].default_value=s;return n.outputs[0]
 def nz(self,v,s,d=4,dist=0,n='Noise'):
  a=self.nn('ShaderNodeTexNoise',n);self.put(v,a.inputs[0]);a.inputs['Scale'].default_value=s;a.inputs['Detail'].default_value=d;a.inputs['Roughness'].default_value=.65;a.inputs['Distortion'].default_value=dist;return a.outputs[0]
 def ramp(self,a,rows,name):
  n=self.nn('ShaderNodeValToRGB',name);c=n.color_ramp
  for i,(p,v) in enumerate(rows):
   t=c.elements[i] if i<2 else c.elements.new(p);t.position=p;t.color=(*(v if isinstance(v,tuple) else (v,v,v)),1)
  self.put(a,n.inputs[0]);return n.outputs[0]
 def mix(self,t,a,b,name):
  n=self.nn('ShaderNodeMixRGB',name);self.put(t,n.inputs[0]);self.put(a,n.inputs[1]);self.put(b,n.inputs[2]);return n.outputs[0]
 def bump(self,h,dist,strength,normal=None):
  n=self.nn('ShaderNodeBump','Relief in metres');self.put(h,n.inputs['Height']);n.inputs['Distance'].default_value=dist;n.inputs['Strength'].default_value=strength
  if normal:self.put(normal,n.inputs['Normal'])
  return n.outputs[0]
gl=G('01 | Reduction glaze over manganese slip')
p=gl.orig();z=gl.sep(p,'Z');drag=gl.nz(gl.v('MULTIPLY',p,(1.8,1.8,.68)),27,5,.82,'Rivulets down the ceramic')
pro=gl.nz(p,27,6,.73,'Kiln atmosphere');slag=gl.nz(p,250,4,.23,'Iron pinholes');dust=gl.nz(p,1200,3,.52,'Milled inclusion grains')
col=gl.op('ADD',gl.op('MULTIPLY',drag,.39),gl.op('ADD',gl.op('MULTIPLY',pro,.48),gl.op('MULTIPLY',z,1.22)))
base=gl.ramp(col,[(.19,(.012,.015,.014)),(.31,(.024,.032,.028)),(.41,(.049,.079,.062)),(.53,(.114,.163,.109)),(.62,(.189,.176,.083)),(.69,(.347,.202,.082)),(.79,(.40,.281,.117))],'Ash glaze: gunmetal to honey')
pt=gl.v('MULTIPLY',p,(2.3,2.3,1.6))
ce=gl.vor(pt,186)
hair=gl.ramp(ce,[(.006,1),(.031,0)],'Hairline craze')
thin=gl.op('MULTIPLY',hair,gl.ramp(pro,[(.41,0),(.67,.52)],'Crazing concentrated in glaze pools'))
ash=gl.ramp(slag,[(.62,0),(.704,.7)],'Scattered iron')
base=gl.mix(gl.op('MINIMUM',1,gl.op('ADD',thin,ash)),base,(.024,.017,.012,1),'Slippered pits in iron-rich glaze')
base=gl.mix(gl.ramp(dust,[(.67,0),(.79,.42)],'Ash particles'),base,(.38,.24,.14,1),'Glaze flecks')
transition=gl.op('ADD',z,gl.op('MULTIPLY',drag,.018))
f=gl.ramp(transition,[(.022,0),(.030,.08),(.038,.98),(.049,1)],'Wiped bottom edge')
body=gl.ramp(dust,[(.23,(.057,.025,.012)),(.54,(.171,.086,.046)),(.75,(.248,.144,.086))],'Unglazed clay')
gl.bs('Base Color',gl.mix(gl.op('MAXIMUM',f,gl.vert('Inside')),body,base,'Dip line, uneven'))
gl.bs('Roughness',gl.mix(gl.op('MAXIMUM',f,gl.vert('Inside')),(.77,.77,.77,1),gl.ramp(col,[(.30,.54),(.54,.29),(.68,.17),(.82,.37)],'Heterogeneous cooling'),'Unfired foot and glazed surface'))
gl.bs('Coat Weight',gl.op('MULTIPLY',gl.op('MAXIMUM',f,gl.vert('Inside')),.16));gl.bs('Coat Roughness',.135);gl.bs('IOR',1.48)
throw=gl.op('SINE',gl.op('MULTIPLY',gl.op('ADD',z,gl.op('MULTIPLY',pro,.0018)),2240))
gl.bs('Normal',gl.bump(gl.op('ADD',gl.op('SUBTRACT',slag,thin),gl.op('MULTIPLY',dust,.17)),.00024,.30,gl.bump(throw,.000071,.14)))
cg=G('02 | Raw fractured grog and exposed clay')
p=cg.orig();local=cg.nz(p,258,6,.42,'Broken fibers');fine=cg.nz(p,1650,3,.2,'Fired clay inclusions');grain=cg.op('ADD',local,cg.op('MULTIPLY',fine,.42))
cg.bs('Base Color',cg.ramp(grain,[(.29,(.041,.015,.005)),(.51,(.104,.055,.031)),(.72,(.265,.132,.066)),(.88,(.403,.275,.164))],'Warm fireclay cross-section'))
cg.bs('Roughness',.87);cg.bs('Normal',cg.bump(grain,.00068,.58))
edge=G('03 | Thinned metallic glaze at fractured lip')
p=edge.orig();mid=edge.nz(p,380,4,.22,'Exposed chamfer')
edge.bs('Base Color',edge.ramp(mid,[(.32,(.031,.015,.008)),(.57,(.133,.065,.025)),(.74,(.29,.125,.050))],'Thin glaze edge'))
edge.bs('Roughness',.44);edge.bs('Normal',edge.bump(mid,.00036,.35))
floor=G('04 | Fine gauged charcoal slate')
p=floor.geo();n=floor.nz(p,17,5,.54,'Tonal bands');n2=floor.nz(floor.v('MULTIPLY',p,(.48,1.2,1.)),102,5,.39,'Chiseled texture');tiny=floor.nz(p,480,3,.75,'Slate particulate')
cl=floor.op('ADD',n,floor.op('MULTIPLY',n2,.23))
floor.bs('Base Color',floor.ramp(cl,[(.29,(.022,.027,.022)),(.51,(.024,.025,.023)),(.70,(.039,.039,.035)),(.86,(.055,.054,.048))],'Low-saturation slate'))
floor.bs('Roughness',.75);floor.bs('Normal',floor.bump(tiny,.0005,.34,floor.bump(n2,.0017,.33)))
OR=[.008,.036,.042,.047,.052,.052,.061,.077,.090,.100,.101,.098,.095]
OZ=[.006,.006,.0055,.0011,.0013,.008,.014,.024,.039,.057,.077,.096,.107]
IR=[.008,.035,.041,.049,.054,.056,.063,.072,.084,.092,.095,.092,.0899]
IZ=[.0134,.0136,.0141,.0162,.020,.023,.027,.036,.049,.062,.079,.096,.107]
def surface(inner,a,u):
 r=cat(IR if inner else OR,u);z=cat(IZ if inner else OZ,u);base=(r,z)
 if advanced:
  a1=a+u*.32;ix=cos(a1);iy=sin(a1)
  growth=clip((u-.29)*2.5)
  r+=growth*(.0025*cos(2*a1+.5)+.00145*sin(3*a1)*u+.00083*cos(7*a1+.41)*(.4+u))
  r+=growth*(.00019*sin(2640*z+2*sin(2*a1)+N(ix*1.3,iy*1.3,u*11))+.00019*N(ix*8.,iy*8.,u*31))
  z+=.0027*growth*growth*sin(1.9*a1+.71)+.0011*growth*sin(6*a1+.9)*u
  # Dry rim rounding, fractures and weathering are localized to real geometry.
  r-= (1 if not inner else -1)*.00055*smooth((u-.983)*59)
  win=smooth((u-.91)*13)*exp(-((a-3.19)/.049)**2)
  z-=win*.0025
  dx=.0015*u*sin(u*2.5);dy=.0022*u*u
 else:dx=dy=0
 return (r*cos(a)+dx,r*sin(a)+dy,z)
# Shared 1D fracture line, not independently created shards.
# Values are authored on the angular domain for visible asymmetric directions and line topology.
lo=4.03; hi=5.47
curve=[(0,1),(.038,.937),(.065,.932),(.125,.882),(.173,.85),(.25,.815),(.3,.76),(.31,.745),(.37,.737),(.44,.709),(.49,.680),(.546,.682),(.61,.71),(.66,.697),(.71,.754),(.8,.784),(.84,.823),(.865,.878),(.90,.888),(.943,.945),(.978,.972),(1,1)]
def failure(a):
 q=(a-lo)/(hi-lo)
 if q<=0 or q>=1:return 1.
 if not advanced:return 1.-.315*sin(pi*q)**.88
 for (x,u),(y,v) in zip(curve,curve[1:]):
  if q<=y:
   f=(q-x)/(y-x);s=lerp(u,v,.82*f+.18*smooth(f))
   return min(.9997,s+min(1,q*55,(1-q)*55)*(.0021*sin(127*q+.4)+.0017*sin(347*q+2)+.0009*cos(511*q)))
def bottom(t):return 0.
def full(t):return 1.
def loc(outside):return lambda a,u:surface(not outside,a,u)
def make(name,verts,fs,ids):
 m=bpy.data.meshes.new(name);m.from_pydata(verts,[],fs);bad=m.validate();assert not bad
 m.update();o=bpy.data.objects.new(name,m);bpy.context.collection.objects.link(o)
 for x in (gl.m,cg.m,edge.m,gl.m):m.materials.append(x)
 inner=m.attributes.new('Inside','FLOAT','CORNER')
 for p,c in zip(m.polygons,ids):
  p.material_index=c;p.use_smooth=c in (0,3)
  if c==3:
   for index in p.loop_indices:inner.data[index].value=1.
 coords=m.attributes.new('Original_m','FLOAT_VECTOR','POINT')
 coords.data.foreach_set('vector',[c for xyz in verts for c in xyz])
 return o
NPHI=720 if advanced else 288
angles=sorted(set([tau*i/NPHI for i in range(NPHI)]+[lo,hi]))
def section(a,u,q,top,pt):
 x,y,z=pt;crest=sin(pi*q)
 if advanced:
  if u>.995:
   z+=.00112*crest**.66
  else:
   # Sub-millimetre conchoidal relief curves across the cut, not roundness
   # painted onto the visible rim. Original outside/inside coordinates stay locked.
   sample=N(a*35,q*3.1,4)+.43*N(a*148+q*.74,q*14,7)
   z+=.00122*crest*(sample+.20*cos(11*q+22*a))
   x+=.00032*cos(a)*crest*sin(30*a+6*q)
   y+=.00032*sin(a)*crest*sin(30*a+6*q)
 return x,y,z
def bowl_finish(side,a,b):
 if side=='top' and (lo<(a+b)*.5<hi):return 1
 return 3 if side=='inside' else 0
def shard_finish(side,a,b):return 1 if side in ('bottom','end') else (3 if side=='inside' else 0)
v,f,m=angular_shell(angles,118 if advanced else 76,loc(True),loc(False),bottom,failure,periodic=True,
                    finish=bowl_finish,rim_round=.17,rim_steps=8,section=section,axis_floor=[(0,0,.006),(0,0,.0134)])
b=make('Bowl | closed, varying wall with recessed foot',v,f,m)
ds=[lo+(hi-lo)*f/265 for f in range(1,265)] if advanced else [lo+(hi-lo)*f/105 for f in range(1,105)]
def shard_base(a):return min(.99995,failure(a)+(.0024 if advanced else .0018))
vs,fs,ids=angular_shell(ds,42 if advanced else 28,loc(True),loc(False),shard_base,full,finish=shard_finish,rim_round=.08,rim_steps=8,section=section)
s=make('Rim shard | same fracture domain and glaze coordinates',vs,fs,ids)
# Rotate fragment independently, grounding its actual lowest evaluated point.
focus=(sum(x for x,y,z in vs)/len(vs),sum(y for x,y,z in vs)/len(vs),sum(z for x,y,z in vs)/len(vs))
rx=Euler((math.radians(93),math.radians(-17),math.radians(28))).to_matrix()
def stable_contact(o,rot,pivot):
 # Search the real convex support facets, not the axis-aligned bounding box.
 # Reuse the nearest physically stable pose to the art-directed orientation.
 coords=[rot@(Vector(v.co)-Vector(pivot)) for v in o.data.vertices]
 bm=bmesh.new()
 for q in coords:bm.verts.new(q)
 bmesh.ops.convex_hull(bm,input=list(bm.verts),use_existing_faces=False)
 fs=list(bm.faces)
 bmesh.ops.triangulate(bm,faces=fs);bm.normal_update()
 def mass_center():
  o.data.calc_loop_triangles()
  tot=0.;c=Vector()
  for tri in o.data.loop_triangles:
   a,b,c1=(coords[v] for v in tri.vertices)
   w=a.dot(b.cross(c1))/6;tot+=w;c+=(a+b+c1)*(w/4)
  return c/tot
 cm=mass_center();down=Vector((0,0,-1));sel=None;best=-2
 for face in bm.faces:
  n=face.normal
  if n.dot(down)<.42:continue
  a,b,c=(v.co for v in face.verts);ab=b-a;ac=c-a
  g=cm-n*(cm-a).dot(n)-a
  aa=ab.length_squared;cc=ac.length_squared;dc=ab.dot(ac);det=aa*cc-dc*dc
  if det<1e-18:continue
  u=(cc*g.dot(ab)-dc*g.dot(ac))/det;v=(aa*g.dot(ac)-dc*g.dot(ab))/det
  score=n.dot(down)
  if min(u,v,1.-u-v)>=-.001 and score>best:sel=n.copy();best=score
 bm.free()
 if sel is None:return rot,None
 return sel.rotation_difference(down).to_matrix()@rot,math.degrees(down.angle(sel))
def sit(o,rot,pivot,xy,gap=.0):
 coords=[rot@(Vector(v.co)-Vector(pivot)) for v in o.data.vertices]
 z=min(v.z for v in coords)
 for vv,q in zip(o.data.vertices,coords):vv.co=q+Vector((xy[0],xy[1],gap-z))
# Sliver lies in front, rotated to reveal the glazed side and fresh break.
rx,rock=stable_contact(s,rx,focus);print('Contact pose adjustment degrees',rock)
s['Contact adjustment degrees']=rock if rock is not None else -1.
sit(s,rx,focus,(.073,-.123),.00006)
b.location.z=-min(v.co.z for v in b.data.vertices)+.00013
def scene_box(name,loc,scale,mat):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=bpy.context.object;o.name=name;o.dimensions=scale;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.data.materials.append(mat)
 return o
table=scene_box('Rough charcoal display stone', (0,0,-.032),(1.8,1.6,.064),floor.m)
bv=table.modifiers.new('Rounded quarry edge','BEVEL');bv.segments=4;bv.width=.007
# A few actual long, low conchoidal pieces supply scale; unchanged between variants.
rng=random.Random(24)
for j in range(14):
 x=.086+rng.uniform(-.048,.048);y=-.101+rng.uniform(-.056,.027)
 if abs(x-.069)<.031 and abs(y+.117)<.019:continue
 size=rng.uniform(.00075,.0035);p0=(x,y,size*.38)
 sep=[(0,0,-.45),(.82,.12,-.30),(-.56,.59,-.20),(-.7,-.6,-.16),(.36,-.97,-.17),(.37,.23,.54),(-.47,-.2,.63)]
 ang=rng.uniform(0,tau);pts=[(p0[0]+size*(u*cos(ang)-v*sin(ang)),p0[1]+size*(u*sin(ang)+v*cos(ang)),p0[2]+size*w) for u,v,w in sep]
 f=[(0,1,2),(0,2,3),(0,3,4),(0,4,1),(5,2,1),(6,3,2),(6,4,3),(5,1,4),(2,5,6),(4,6,5)]
 make('Loose fracture crumb %02d'%j,pts,f,[1,1,1,1,0,1,1,0,1,1])
def light(name,loc,target,power,size,shape='DISK',color=(1.,1.,1.),height=None):
 l=bpy.data.lights.new(name,'AREA');o=bpy.data.objects.new(name,l);bpy.context.collection.objects.link(o);l.energy=power;l.shape=shape;l.size=size;l.color=color
 if height:l.size_y=height
 o.location=loc;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
light('Daylight through window, large side source',(-.38,-.21,.46),(0,0,.035),26,.41,'RECTANGLE',(1.,.93,.81),.59)
light('Ceiling bounce',(.31,.06,.57),(0,0,0),8.2,.29,'RECTANGLE',(.78,.86,1.),.36)
light('Edge strip, reflected light',(0,.28,.34),(0,0,.034),8.4,.28,'RECTANGLE',(1.,.88,.66),.08)
world=bpy.data.worlds.new('Low reflected daylight');world.use_nodes=True
bg=world.node_tree.nodes.get('Background');bg.inputs[0].default_value=(.20,.23,.26,1);bg.inputs[1].default_value=.20;scene.world=world
def cam(n,p,t,f):
 d=bpy.data.cameras.new(n);d.lens=f;d.clip_start=.003;d.clip_end=8
 o=bpy.data.objects.new(n,d);bpy.context.collection.objects.link(o);o.location=p;o.rotation_euler=(Vector(t)-o.location).to_track_quat('-Z','Y').to_euler()
 return o
cams=[cam('Matched',(.31,-.52,.337),(.018,-.038,.041),68),cam('Close',(.137,-.242,.148),(.019,-.067,.076),67),
      cam('Opposite',(-.371,.38,.319),(0,-.03,.055),73)]
scene.camera=cams[0];scene.render.engine='CYCLES';scene.cycles.device='CPU'
if quality=='optix':
 p=bpy.context.preferences.addons['cycles'].preferences;p.compute_device_type='OPTIX';p.refresh_devices()
 for d in p.devices:d.use=(d.type=='OPTIX')
 print('OPTIX devices',[(d.name,d.type) for d in p.devices if d.use],flush=True)
 assert any(d.use and d.type=='OPTIX' for d in p.devices)
 scene.cycles.device='GPU'
scene.cycles.samples=64 if final else 12;scene.cycles.use_denoising=True
scene.cycles.seed=129;scene.cycles.adaptive_threshold=.025 if final else .07
scene.render.resolution_x=1180 if final else 620;scene.render.resolution_y=810 if final else 426;scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGB'
scene.render.film_transparent=False;scene.view_settings.view_transform='AgX';scene.view_settings.exposure=-.28
scene.render.filepath='//matched.png';bpy.context.preferences.filepaths.save_version=0
scene['Study']='Shellcraft ceramic fracture; same lighting/cameras/materials per arm. No external inputs.'
scene['Mode']=mode
bpy.ops.wm.save_as_mainfile(filepath=str(out/(mode+'.blend')),compress=True)
for view in views:
 scene.camera=bpy.data.objects[view]
 scene.render.filepath=str(out/(mode+'-'+view.lower()+'.png'))
 st=time.perf_counter();bpy.ops.render.render(write_still=True)
 print('DONE',view,round(time.perf_counter()-st,2),scene.cycles.device,scene.cycles.samples,flush=True)
