"""Compact controlled bank, direct Blender arm, and independent native audit/render."""
from __future__ import annotations
import argparse
from itertools import combinations
import json
import math
from pathlib import Path
import random
import sys
import time

import bpy
from mathutils import Vector, Matrix

p=argparse.ArgumentParser()
p.add_argument('task',choices=('source','native','check','legacy'))
p.add_argument('--out',type=Path,required=True)
p.add_argument('--transfer',action='store_true')
p.add_argument('--without-render',action='store_true')
p.add_argument('--legacy-dir',type=Path)
args=p.parse_args(sys.argv[sys.argv.index('--')+1:])
eve=args.out
t0=time.perf_counter()
COUNT=47
SEED=95366
B=(-2.68,-1.78,2.68,1.78)
GROUND='Cutbank substrate'
WATER='Surveyed non-emergent water domain'
PROTO='Rooted sedge prototype'
COLL='Bench sedges'
SETBACK=.07


def record(path,obj):
    with path.open('x',encoding='utf-8',newline='\n') as f:
        json.dump(obj,f,indent=2,allow_nan=False);f.write('\n')


def mesh(name,vs,fs,mat=None):
    m=bpy.data.meshes.new(name); m.from_pydata(vs,[],fs); m.update()
    o=bpy.data.objects.new(name,m); bpy.context.scene.collection.objects.link(o)
    if mat: m.materials.append(mat)
    return o


def material(name,c,rough,*,noise=None):
    m=bpy.data.materials.new(name);m.diffuse_color=(*c,1)
    m.use_nodes=True; nt=m.node_tree; bs=nt.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=(*c,1);bs.inputs['Roughness'].default_value=rough
    if noise:
        scl,amp=noise
        tex=nt.nodes.new('ShaderNodeTexNoise');tex.inputs['Scale'].default_value=scl;tex.inputs['Detail'].default_value=3.5
        coord=nt.nodes.new('ShaderNodeTexCoord');nt.links.new(coord.outputs['Generated'],tex.inputs['Vector'])
        ramp=nt.nodes.new('ShaderNodeValToRGB')
        ramp.color_ramp.elements[0].position=.21;ramp.color_ramp.elements[1].position=.8
        ramp.color_ramp.elements[0].color=(*(v*.56 for v in c),1)
        ramp.color_ramp.elements[1].color=(*(v*1.28 for v in c),1)
        nt.links.new(tex.outputs['Fac'],ramp.inputs['Fac']); nt.links.new(ramp.outputs['Color'],bs.inputs['Base Color'])
        bump=nt.nodes.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.33
        bump.inputs['Distance'].default_value=amp;nt.links.new(tex.outputs['Fac'],bump.inputs['Height'])
        nt.links.new(bump.outputs['Normal'],bs.inputs['Normal'])
    return m


def watermat():
    m=material('Cold stream transmission',(.265,.43,.46),.13)
    nt=m.node_tree;bs=nt.nodes.get('Principled BSDF')
    bs.inputs['Transmission Weight'].default_value=.86;bs.inputs['IOR'].default_value=1.333
    n=nt.nodes.new('ShaderNodeTexNoise');n.inputs['Scale'].default_value=34;n.inputs['Detail'].default_value=2.
    coord=nt.nodes.new('ShaderNodeTexCoord');nt.links.new(coord.outputs['Generated'],n.inputs['Vector'])
    b=nt.nodes.new('ShaderNodeBump');b.inputs['Distance'].default_value=.007;b.inputs['Strength'].default_value=.19
    nt.links.new(n.outputs['Fac'],b.inputs['Height']);nt.links.new(b.outputs['Normal'],bs.inputs['Normal'])
    return m


def profile(y):
    if args.transfer:
        return -.24 + .51*math.sin(2.1*y-.77)+.09*math.cos(4*y), .45+.11*math.sin(2.3*y-.4)
    return .44*math.sin(1.52*y)+.09*math.sin(3.8*y), .46+.075*math.cos(2.2*y)


def gz(x,y):
    c,w=profile(y);d=(x-c)/w
    # A broad submerged shelf gives an intentional water-domain guard probe.
    return -.095+.40*(1-math.exp(-(d**4)*.43))+.018*math.sin(5.2*x+1.1*y)*math.cos(4.6*y)+.013*math.sin(9*x-7*y)


def aim(ob,point):
    ob.rotation_euler=(Vector(point)-ob.location).to_track_quat('-Z','Y').to_euler()


def light(name,xyz,target,power,size,color):
    d=bpy.data.lights.new(name,'AREA');d.energy=power;d.shape='DISK';d.size=size;d.color=color
    o=bpy.data.objects.new(name,d);bpy.context.scene.collection.objects.link(o);o.location=xyz;aim(o,target)


def cameras():
    s=bpy.context.scene
    for name,xyz,at,focal in (('Wide', (3.9,-5.05,3.05),(-.02,.04,.04),51),
                              ('Alternate',(-3.9,4.73,2.88),(-.02,.11,.07),53),
                              ('Bank detail',(1.22,-2.06,1.24),(.06,-.08,.12),60)):
        d=bpy.data.cameras.new(name);d.lens=focal
        o=bpy.data.objects.new(name,d);s.collection.objects.link(o);o.location=xyz;aim(o,at)
        if name=='Wide':s.camera=o
    light('Soft silver sky',(0,-1,6),(0,0,0),580,5,(.78,.88,1))
    light('Cloud edge from west',(-4,1,3),(.2,.2,0),430,3,(1,.85,.65))
    s.world=bpy.data.worlds.new('Even overcast world');s.world.use_nodes=True
    s.world.node_tree.nodes['Background'].inputs[0].default_value=(.39,.48,.55,1)
    s.world.node_tree.nodes['Background'].inputs[1].default_value=.37
    s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=6
    s.cycles.use_denoising=True;s.cycles.max_bounces=5;s.cycles.transmission_bounces=3
    s.render.threads_mode='FIXED';s.render.threads=2;s.render.resolution_x=464;s.render.resolution_y=308
    s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG'
    s.view_settings.view_transform='AgX'


def scene_source():
    soil=material('Gritty silt and decomposed shale',(.14,.104,.068),.82,noise=(26,.036))
    dry=material('Olive groundcover and sandy loam',(.155,.163,.091),.91,noise=(55,.025))
    dark=material('Dark wet bank sediment',(.073,.073,.045),.68,noise=(48,.018))
    rock=material('Mottled layered stream shale',(.20,.20,.172),.85,noise=(13,.08))
    step_x,step_y=72,52
    pts=[(x,y,gz(x,y)) for j in range(step_y+1) for i in range(step_x+1)
         for x,y in [(-2.8+5.6*i/step_x,-2.1+4.2*j/step_y)]]
    a=step_x+1
    faces=[(s,s+1,s+a+1,s+a) for j in range(step_y) for i in range(step_x) for s in (j*a+i,)]
    ground=mesh(GROUND,pts,faces,soil);ground.data.materials.append(dry);ground.data.materials.append(dark)
    for f in ground.data.polygons:
        x,y,z=f.center
        f.material_index=2 if z<.116 else int(math.sin(2*x+5*y)+.68*math.sin(7*x-1.8*y)<.44)
        f.use_smooth=True
    water=[]; wf=[]
    for j in range(96):
        y=-2.1+4.2*j/95.;x,w=profile(y)
        for sign in (-1,1):
            water.append((x+sign*.99*w,y,.056))
        if j:
            q=2*(j-1);wf.append((q,q+1,q+3,q+2))
    mesh(WATER,water,wf,watermat())
    r=random.Random(566+args.transfer)
    for i in range(40):
        x,y=r.uniform(-2.41,2.41),r.uniform(-1.88,1.88)
        if i<13:
            c,w=profile(y);x=c+r.choice((-1,1))*w*r.uniform(.82,1.42)
        sz=r.uniform(.028,.147)*(1.25 if i<14 else 1)
        z=gz(x,y)+.19*sz
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2,radius=1,location=(x,y,z))
        o=bpy.context.object;o.name=f'Weathered shale.{i:02}'; o.data.materials.append(rock)
        for v in o.data.vertices:
            perturb=1.+.15*math.sin(v.co.x*5+v.co.z*3+i)
            v.co*=perturb
        o.scale=(sz,sz*r.uniform(.55,.93),sz*r.uniform(.43,.67))
        o.rotation_euler=(r.uniform(-.28,.28),r.uniform(-.34,.34),r.random()*6.28)
        for f in o.data.polygons:f.use_smooth=True

    vars=[material('Sedge blade / light',(.156,.229,.054),.62),
          material('Sedge blade / muted',(.090,.147,.029),.64),
          material('Sedge blade / tired gold',(.228,.22,.087),.71),
          material('Root tuft',(.102,.078,.042),.88)]
    for v in vars[:3]:
        bs=v.node_tree.nodes.get('Principled BSDF')
        bs.inputs['Coat Weight'].default_value=.13; bs.inputs['Subsurface Weight'].default_value=.075
    s=.044
    v=[(-s,-s,0),(s,-s,0),(s,s,0),(-s,s,0)];f=[(0,1,2,3)]; colors=[3]
    for j in range(17):
        az=(j*2.399)+(r.random()-.5)*.38; dx,dy=math.cos(az),math.sin(az)
        H=r.uniform(.13,.31); lean=r.uniform(.05,.16); width=r.uniform(.007,.015)
        start=len(v)
        for k in range(8):
            t=k/7;w=width*(1-t**1.38)
            x=(.012+lean*t**1.6)*dx;y=(.012+lean*t**1.6)*dy
            z=H*(1.30*t-.34*t**2)
            v.extend(((x-dy*w,y+dx*w,z),(x,y,z+.004*(1-t)),(x+dy*w,y-dx*w,z)))
            if k:
                a=start+3*k
                f.extend(((a-3,a-2,a+1,a),(a-2,a-1,a+2,a+1)))
                colors.extend([int(j%4==1)+int(j%4==3)*2]*2)
    prototype=mesh(PROTO,v,f)
    for m in vars:prototype.data.materials.append(m)
    for face,i in zip(prototype.data.polygons,colors):face.material_index=i
    prototype.location=(7,0,0)
    cameras()


def surface(obj):
    ev=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    inv=ev.matrix_world.inverted()
    def sample(x,y):
        p=inv@Vector((x,y,3.))
        ok,hit,n,_i=ev.ray_cast(p,inv.to_3x3()@Vector((0,0,-1)))
        return None if not ok else ((ev.matrix_world@hit).z,(inv.to_3x3().transposed()@n).normalized())
    return sample


def native_scatter():
    scene=bpy.context.scene
    q=surface(scene.objects[GROUND]);proto=scene.objects[PROTO]
    col=bpy.data.collections.new(COLL);scene.collection.children.link(col)
    r=random.Random(SEED);accepted=[];attempts=0
    for index in range(950):
        attempts+=1
        x,y=r.uniform(B[0],B[2]),r.uniform(B[1],B[3]); yaw,fac=r.uniform(-math.pi,math.pi),r.uniform(.74,1.21)
        base_r=.044*math.sqrt(2)*fac
        if x-base_r<B[0] or x+base_r>B[2] or y-base_r<B[1] or y+base_r>B[3]:
            continue
        if any(math.hypot(x-u,y-v)<max(.245,base_r+b) for u,v,b in accepted):continue
        sample=q(x,y)
        if sample is None or sample[1].z<math.cos(math.radians(50)): continue
        # Common direct workflow: ground the center, align local up to surface normal.
        z,normal=sample
        a=normal.to_track_quat('Z','Y').to_matrix().to_4x4()
        ob=bpy.data.objects.new(f'{COLL}.{len(accepted)+1:04}',proto.data);col.objects.link(ob)
        ob.matrix_world=Matrix.Translation((x,y,z))@a@Matrix.Rotation(yaw,4,'Z')@Matrix.Scale(fac,4)
        accepted.append((x,y,base_r))
        if len(accepted)==COUNT:break
    return {'placed':len(accepted),'attempts':attempts,'placement_wall_s':time.perf_counter()-t0}


def audit():
    scene=bpy.context.scene
    g=surface(scene.objects[GROUND])
    wet=surface(scene.objects[WATER])
    wobj=scene.objects[WATER]
    coast=[(wobj.matrix_world@v.co).xy for v in wobj.data.vertices]
    edges=[(coast[i],coast[i+2]) for i in range(len(coast)-2)]+[(coast[0],coast[1]),(coast[-2],coast[-1])]
    def shoreline_distance(p):
        q=Vector((p.x,p.y))
        return min((q-(a+(b-a)*min(1.,max(0.,(q-a).dot(b-a)/(b-a).length_squared)))).length
                   for a,b in edges)
    spans=[]
    touch=set();foot_wet=set();wet_centers=set();foot_margin=set();submerged=set()
    rows=[];slope_excess=0
    t=time.perf_counter()
    for o in scene.collection.children[COLL].objects:
        corners=[o.matrix_world@o.data.vertices[i].co for i in range(4)]
        ctr=sum(corners,Vector((0,0,0)))/4
        hit=g(ctr.x,ctr.y)
        if hit is None or hit[1].z<math.cos(math.radians(50)):slope_excess+=1
        if wet(ctr.x,ctr.y) is not None:wet_centers.add(o.name)
        values=[]
        for x,y in [(s/6,t/6) for s in range(7) for t in range(7)]:
            a,b,c,d=corners
            point=a*(1-x)*(1-y)+b*x*(1-y)+c*x*y+d*(1-x)*y
            soil=g(point.x,point.y)
            if soil is None:continue
            dz=point.z-soil[0]
            values.append(dz)
            wz=wet(point.x,point.y)
            if wz is not None:
                foot_wet.add(o.name)
                if point.z < wz[0]-.001:submerged.add(o.name)
            if wz is not None or shoreline_distance(point)<SETBACK-.00001:foot_margin.add(o.name)
        if not values:
            continue
        if min(map(abs,values))<.001:touch.add(o.name)
        spans.extend(values)
        rows.append({'name':o.name,'center':list(ctr),'gap_min_m':min(values),'gap_max_m':max(values),
                     'tests':len(values)})
    md={'placed':len(scene.collection.children[COLL].objects),'shared_mesh_count':len({
        o.data.as_pointer() for o in scene.collection.children[COLL].objects}),
        'sample_count':len(spans),'mean_abs_gap_m':sum(map(abs,spans))/len(spans),
        'max_penetration_m':max(0.,-min(spans)),'max_float_m':max(0.,max(spans)),
        'plants_with_no_1mm_contact':len(rows)-len(touch),
        'plants_exceeding_1mm_penetration':sum(r['gap_min_m']<-.001 for r in rows),
        'wet_center_count':len(wet_centers),'wet_sampled_footprint_count':len(foot_wet),
        'submerged_footprint_count':len(submerged),'setback_violation_count':len(foot_margin),
        'center_slope_violation_count':slope_excess,'audit_s':time.perf_counter()-t,'rows':rows}
    return md


def render(output, views):
    s=bpy.context.scene
    receipt={}
    for view in views:
        im=output/(view.lower().replace(' ','-')+'.png')
        s.camera=s.objects[view];s.render.filepath=str(im)
        start=time.perf_counter();bpy.ops.render.render(write_still=True)
        receipt[view]=time.perf_counter()-start
    return receipt


if args.task=='source':
    eve.mkdir(parents=True,exist_ok=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene_source()
    bpy.ops.wm.save_as_mainfile(filepath=str((eve/'source.blend').resolve()),compress=True)
    request={'schema_version':1,'source_blend':'source.blend','terrain':GROUND,'prototype':PROTO,
             'collection':COLL,'settings':{'seed':SEED,'count':COUNT,'attempt_budget':950,
                 'bounds_xy_m':B,'basal_vertices':[0,1,2,3],'max_slope_deg':50,'min_spacing_m':.245,
                 'max_gap_m':.010,'scale_range':[.74,1.21],'exclusions_xy_m':[],'baseline_z_m':0.}}
    record(eve/'unified.json',request)
    record(eve/'hybrid.json',{**request,'keepout':{'mesh':WATER,'setback_m':SETBACK}})
elif args.task=='native':
    eve.mkdir(parents=True,exist_ok=False)
    met=native_scatter()
    bpy.ops.wm.save_as_mainfile(filepath=str((eve/'scene.blend').resolve()),copy=True,compress=True)
    record(eve/'placement.json',met)
elif args.task=='legacy':
    eve.mkdir(parents=True,exist_ok=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sys.path.insert(0,str(args.legacy_dir.resolve()))
    from studio import landscape
    start=time.perf_counter()
    terrain,water,plants=landscape(width=5.6,steps=52,seed=SEED,plants=COUNT,water_level=.02,erosion=5,wind=.12)
    met={'seconds':time.perf_counter()-start,'placed':len(plants),'terrain_vertices':len(terrain.data.vertices),
         'water_modifiers':[e.type for e in water.modifiers],
         'plant_mesh_count':len({e.data.as_pointer() for e in plants}),'plant_with_animated_shape_keys':sum(
            bool(e.data.shape_keys and e.data.shape_keys.animation_data) for e in plants)}
    cameras();bpy.ops.wm.save_as_mainfile(filepath=str((eve/'scene.blend').resolve()),compress=True)
    if not args.without_render:met['render_seconds']=render(eve,['Wide'])
    record(eve/'metrics.json',met)
else:
    c=audit()
    if not args.without_render:
        views=['Wide','Bank detail'] if not args.transfer else ['Alternate']
        c['render_seconds']=render(eve,views)
    record(eve/'audit.json',c)
