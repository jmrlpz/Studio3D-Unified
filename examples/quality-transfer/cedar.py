"""A cedar lap mock-up: factory Blender only, local CPU, deterministic."""
from pathlib import Path
import sys, math, random, json, time, bpy
from mathutils import Vector, noise
from math import sin, exp, pi
T=Path(sys.argv[sys.argv.index('--')+1]);T.mkdir(exist_ok=False,parents=True)
sc=bpy.context.scene
def material(n,col,rough):
 m=bpy.data.materials.new(n);m.use_nodes=True;t=m.node_tree;b=t.nodes.get('Principled BSDF')
 b.inputs['Base Color'].default_value=(*col,1);b.inputs['Roughness'].default_value=rough;return m,t,b
def put(t,v,s):
 if isinstance(v,bpy.types.NodeSocket):t.links.new(v,s)
 else:s.default_value=v
m,t,b=material('Cedar | torn axial fibers, sheltered wood, damp open butt',(.19,.123,.065),.71)
def attr(n):q=t.nodes.new('ShaderNodeAttribute');q.attribute_name=n;return q
def op(o,a,z):
 n=t.nodes.new('ShaderNodeMath');n.operation=o;put(t,a,n.inputs[0]);put(t,z,n.inputs[1]);return n.outputs[0]
def vec(o,a,z):
 n=t.nodes.new('ShaderNodeVectorMath');n.operation=o;put(t,a,n.inputs[0]);put(t,z,n.inputs[1]);return n.outputs[0]
def tex(v,s,d,n):
 p=t.nodes.new('ShaderNodeTexNoise');p.label=n;put(t,v,p.inputs[0]);p.inputs['Scale'].default_value=s;p.inputs['Detail'].default_value=d;p.inputs['Roughness'].default_value=.67;return p.outputs['Fac']
def ramp(src,rows,n):
 q=t.nodes.new('ShaderNodeValToRGB');q.label=n;put(t,src,q.inputs[0])
 for i,(x,y) in enumerate(rows):
  a=q.color_ramp.elements[i] if i<2 else q.color_ramp.elements.new(x);a.position=x;a.color=(*(y if type(y)==tuple else (y,)*3),1)
 return q.outputs[0]
def mix(f,a,z,n):
 q=t.nodes.new('ShaderNodeMixRGB');q.label=n;put(t,f,q.inputs[0]);put(t,a,q.inputs[1]);put(t,z,q.inputs[2]);return q.outputs[0]
def bump(v,dist,s,norm=None):
 q=t.nodes.new('ShaderNodeBump');put(t,v,q.inputs['Height']);q.inputs['Distance'].default_value=dist;q.inputs['Strength'].default_value=s
 if norm:put(t,norm,q.inputs['Normal'])
 return q.outputs[0]
g=attr('FiberCoordinates_m').outputs['Vector'];weather=attr('Wetting').outputs['Fac'];end=attr('Endgrain').outputs['Fac'];stock=attr('StockTone').outputs['Fac']
ax=vec('MULTIPLY',g,(87.,37.,4.8));wa=tex(vec('MULTIPLY',g,(16.,12.,2.2)),1.5,4,'Fiber bow')
fiber=tex(vec('ADD',ax,vec('MULTIPLY',wa,(0.42,0.21,0.15))),1.7,5,'Split fibers')
fine=tex(vec('MULTIPLY',g,(760.,270.,25.)),1.0,3,'Torn fibrils')
wood=op('ADD',op('MULTIPLY',fiber,.75),op('MULTIPLY',fine,.25))
tone=op('ADD',wood,op('MULTIPLY',stock,.31))
aged=ramp(tone,[(.23,(.049,.035,.019)),(.41,(.093,.065,.040)),(.56,(.184,.142,.098)),(.68,(.275,.239,.184)),(.83,(.408,.367,.304))],'Sun silvered earlywood')
shelter=ramp(tone,[(.27,(.043,.024,.011)),(.58,(.163,.081,.037)),(.81,(.327,.193,.101))],'Retained color near lap')
wetted=ramp(tone,[(.24,(.029,.024,.013)),(.55,(.093,.067,.039)),(.8,(.21,.159,.089))],'Dark open pathways')
base=mix(op('MULTIPLY',weather,.59),aged,shelter,'Weather follows coverage')
base=mix(op('MULTIPLY',weather,.50),base,wetted,'Darker compressed end and contact runoff')
cross=tex(vec('MULTIPLY',g,(135.,320.,12.)),1,4,'Broken end-grain cells')
# Dark checks are placed along the same bowed grain domain, concentrated
# where the butt/weather mask already provides a plausible open path.
cv=t.nodes.new('ShaderNodeTexVoronoi');cv.feature='DISTANCE_TO_EDGE';cv.label='Narrow longitudinal checks'
put(t,vec('MULTIPLY',g,(220.,145.,4.3)),cv.inputs[0]);cv.inputs['Scale'].default_value=1.
check=ramp(cv.outputs[0],[(.009,1),(.043,0)],'Check width')
check=op('MULTIPLY',check,op('MULTIPLY',op('ADD',.17,weather),ramp(fiber,[(.29,.8),(.57,.12)],'Weathered springwood')))
base=mix(check,base,(.029,.016,.008,1),'Open checks in selected fibers')
base=mix(op('MULTIPLY',end,.58),base,ramp(cross,[(.24,(.047,.027,.014)),(.52,(.147,.092,.048)),(.79,(.285,.192,.11))],'Exposed butts'), 'Through-thickness faces')
put(t,base,b.inputs['Base Color']);put(t,ramp(wood,[(.32,.81),(.67,.52)],'Unfinished split cedar'),b.inputs['Roughness'])
put(t,bump(fine,.00031,.44,bump(fiber,.0016,.58)),b.inputs['Normal'])
under,_,_=material('Dark felt behind assembly',(.038,.031,.022),.92)
def mesh(n,v,f):
 d=bpy.data.meshes.new(n);d.from_pydata(v,[],f);assert not d.validate();d.update()
 o=bpy.data.objects.new(n,d);bpy.context.collection.objects.link(o);return o
def clamp(x,a=0,b=1):return min(b,max(a,x))
def near(x,a,b):return math.isclose(x,a,abs_tol=b) # only diagnostic
def N(x,y,z):return noise.noise(Vector((x,y,z)),noise_basis='PERLIN_ORIGINAL')
def box(n,loc,sz,mat):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=bpy.context.object;o.name=n;o.dimensions=sz;o.data.materials.append(mat)
 return o
def aim(o,p):o.rotation_euler=(Vector(p)-o.location).to_track_quat('-Z','Y').to_euler()
def camera(n,p,t,lens):
 d=bpy.data.cameras.new(n);d.lens=lens;o=bpy.data.objects.new(n,d);bpy.context.collection.objects.link(o);o.location=p;aim(o,t);return o
def light(n,p,z,w,s,col):
 d=bpy.data.lights.new(n,'AREA');d.energy=w;d.shape='DISK';d.size=s;d.color=col;o=bpy.data.objects.new(n,d);bpy.context.collection.objects.link(o);o.location=p;aim(o,z)
def cuts(k,changed,prior=()):
 if not changed:return [-.97+.155*i+(.039 if k%2 else 0.) for i in range(15)]
 rng=random.Random(94+k);edges=[-1.02]
 while edges[-1]<1.09:
  choices=[edges[-1]+rng.uniform(.106,.223) for _ in range(12)]
  eligible=[x for x in choices if all(abs(x-j)>.028 for j in prior)]
  edges.append(eligible[0] if eligible else max(choices,key=lambda x:min((abs(x-j) for j in prior),default=1)))
 return edges
def makeboard(row,idx,l,r,z0,length,adv,lower):
 rng=random.Random(row*391+idx+8114);u=rng.uniform;seed=u(0,25);tone=u(-.44,.34);w=r-l;rel=[]
 splits=[(u(.12,.91),u(.003,.017),u(.010,.035)) for _ in range(2+(row+idx)%3)] if adv else []
 basal=u(.0001,.0036) if adv else 0;cup=u(-.0035,.0032) if adv else 0
 yseat=[];v=[];attrs=[];f=[]
 # Capture previous board's actual outer skin near the next course's butt.
 # Use its sampled minimum across this board, then a modest taper to the top.
 for j in range(19):
  xx=l+w*j/18
  peers=[o for o in lower if o[0]-.001<=xx<=o[1]+.001]
  th=[o[2](clamp((xx-o[0])/(o[1]-o[0])),clamp((z0-o[3])/o[4])) for o in peers]
  yseat.append(min(th) if th else None)
 found=[a for a in yseat if a is not None]
 seat=min(found)-.0008 if (adv and found) else (-.022 if lower else -.005)
 # Limit seating relief to ±3 mm; visual isolation of the lap still uses real depth.
 seat=max(-.030,min(-.010,seat)) if lower else -.006
 def tip(s):
  return sum(d*max(0,1-abs(s-center)/width)**1.3 for center,d,width in splits)+(.0046*N(s*4,seed,1) if adv else 0)
 def coords(s,j,k):
  grow=(1-j)
  x=l+w*s+(basal*.18*sin(2.3*j+idx)*grow if adv else 0)
  z=z0+j*length+grow**7*tip(s)+(basal*(s-.5) if adv else 0)
  back=seat*(1-j)-.001*j+cup*(2*s-1)**2*grow**2
  if adv:back+=.0007*N(s*7.3,j*.59,seed)
  thick=(.0125-.0107*j)*(1+(0.16*N(s*5.1,j*3.2,seed) if adv else 0))
  if adv:thick-=sum(d*.073*exp(-((s-center)/(width+.011))**2)*grow**7 for center,d,width in splits)
  return x,back-thick*k,z
 def outside(s,j):return coords(s,j,1)[1]
 # Each board is one connected editable volume. Separate endgrain data marks true caps.
 ns=25 if adv else 13;nt=10
 def vtx(k,i,j):
  s=i/(ns-1);u0=j/(nt-1);p=coords(s,u0,k);v.append(p)
  proximity=exp(-27*u0)*(0.19+sum(.9*exp(-((s-x)/(b+.034))**2) for x,d,b in splits)) if adv else .08
  local_lap=exp(-((u0-.51)/.104)**2)*(.34+.25*N(s*2,seed,3)) if adv else .08
  seam=exp(-8*min(s,1-s))*exp(-4*u0)*.37 if adv else 0
  wth=clamp(proximity+local_lap+seam)
  attrs.append(((w*s+(N(s*2,seed,u0*.65)*.0035 if adv else 0),seed*.05,u0*length),wth,clamp(tone+.68)))
 for k in (0,1):
  for j in range(nt):
   for i in range(ns):vtx(k,i,j)
 h=ns*nt
 for j in range(nt-1):
  for i in range(ns-1):
   k=j*ns+i;face=(k,k+1,k+1+ns,k+ns)
   f.extend((face[::-1],tuple(h+i for i in face)))
 for j in range(nt-1):
  k=j*ns;n=k+ns-1
  f.extend(((k,h+k,h+k+ns,k+ns),(n,n+ns,h+n+ns,h+n)))
 for i in range(ns-1):
  k=(nt-1)*ns+i
  f.extend(((i,i+1,h+i+1,h+i),(k,h+k,h+k+1,k+1)))
 o=mesh('Course %02d | shingle %02d'%(row+1,idx+1),v,f);o.data.materials.append(m)
 # Smooth the faces, not the lap edges: assign flat shading to caps.
 for p in o.data.polygons:p.use_smooth=p.index<(nt-1)*(ns-1)*2
 field=o.data.attributes.new('FiberCoordinates_m','FLOAT_VECTOR','POINT');field.data.foreach_set('vector',[q for tup,_,_ in attrs for q in tup])
 for name,col in [('Wetting',1),('StockTone',2)]:
  field=o.data.attributes.new(name,'FLOAT','POINT');field.data.foreach_set('value',[a[col] for a in attrs])
 endfield=o.data.attributes.new('Endgrain','FLOAT','CORNER')
 for pp in list(o.data.polygons)[-2*(ns-1)::2]:
  for k in pp.loop_indices:endfield.data[k].value=1.
 if adv and found:rel.append(seat-min(found))
 return (l,r,outside,z0,length),rel,tip(.66)
def panel(adv):
 courses=[];seats=[];measurements=[];old=[];rr=random.Random(397)
 for k in range(8):
  z0=k*.145-.18 if not adv else k*.145-.18+rr.uniform(-.009,.009)
  c=cuts(k,adv,courses[-1]['joint_x_m'] if courses else ());new=[];ts=[]
  for i,(a,b) in enumerate(zip(c,c[1:])):
   rng=random.Random(23+31*k+i);length=.319 if not adv else rng.uniform(.301,.344)
   shrink=.0042 if not adv else rng.uniform(.0018,.0052)
   v,st,j=makeboard(k,i,a+shrink/2,b-shrink/2,z0,length,adv,old)
   new.append(v);seats.extend(st);ts.append(j)
  old=new;courses.append({'z0_m':z0,'joint_x_m':c[1:-1],'total':len(new)})
  measurements.extend(ts)
 return {'courses':courses,'adjacent_course_joint_distance_m':[min(abs(j-x) for x in up['joint_x_m']) for dn,up in zip(courses,courses[1:]) for j in dn['joint_x_m']],'seat_delta_from_previous_face_m':seats,'butt_break_sample_m':measurements}
sc.render.engine='CYCLES';sc.cycles.device='CPU';sc.cycles.samples=20;sc.cycles.use_denoising=True
sc.cycles.seed=271;sc.cycles.adaptive_threshold=.05
sc.render.resolution_x=790;sc.render.resolution_y=530;sc.render.resolution_percentage=100;sc.render.image_settings.file_format='PNG'
sc.view_settings.view_transform='AgX';sc.view_settings.exposure=-.24
for o in list(bpy.data.objects):
 if o.name in ['Cube','Camera','Light']:bpy.data.objects.remove(o,do_unlink=True)
sc.world.use_nodes=True;sc.world.node_tree.nodes['Background'].inputs[0].default_value=(.27,.32,.38,1);sc.world.node_tree.nodes['Background'].inputs[1].default_value=.23
bpy.context.preferences.filepaths.save_version=0
box('Continuous weather barrier',(0,.039,.5),(2.5,.081,1.64),under)
light('Side light along the boards',(-.77,-.41,1.18),(0,0,.41),38,1.08,(1,.89,.73))
light('Sky fill',(.72,-.95,.56),(0,0,.4),12,1.25,(.77,.86,1))
cams=[camera('Matched',(.26,-1.44,.73),(.02,0,.405),53),camera('Raking',(-.52,-.54,.55),(-.065,0,.412),68)]
sc.camera=cams[0]
for a in ('before','after'):
 st=time.perf_counter()
 m0=panel(a=='after')
 obs=[o for o in sc.objects if o.name.startswith('Course ')]
 # Validate shared-edge winding without mutating native topology.
 from collections import Counter
 for o in obs:
  d=Counter((v,k) for p in o.data.polygons for v,k in zip(tuple(p.vertices),tuple(p.vertices)[1:]+tuple(p.vertices)[:1]))
  assert all(c==1 and d[k,v]==1 for (v,k),c in d.items()),o.name
 m0['boards']=len(obs);m0['build_check_save_seconds']=round(time.perf_counter()-st,3)
 (T/(a+'.json')).write_text(json.dumps(m0,indent=2))
 sc.camera=cams[0];sc.render.filepath='//'+a+'-matched.png'
 bpy.ops.wm.save_as_mainfile(filepath=str(T/(a+'.blend')),compress=True)
 for cam in cams:
  sc.camera=cam;sc.render.filepath=str(T/(a+'-'+cam.name.lower()+'.png'));st=time.perf_counter()
  bpy.ops.render.render(write_still=True);print('CPU',a,cam.name,round(time.perf_counter()-st,3),flush=True)
 for o in obs:bpy.data.objects.remove(o,do_unlink=True)
