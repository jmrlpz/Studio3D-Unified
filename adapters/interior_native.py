"""Build once, evaluate sightlines, then render only immutable derivatives."""
import bpy
import sys,json,math,hashlib,time
from mathutils import Vector
from pathlib import Path
from bpy_extras.object_utils import world_to_camera_view
sys.path.insert(0,str(Path(__file__).parent))
import interior_parts as parts

out=Path(sys.argv[-2])
mode=sys.argv[-1]
doc=json.loads((out/'plan.json').read_text())
items=doc['items']
focus=next(x for x in items if x['name']==doc['focus'])
times={}


def save(name,data):
    (out/name).write_text(json.dumps(data,indent=2),encoding='utf8')


def draw(name,w,samples):
    s.render.resolution_x=w
    s.render.resolution_y=w*5//8
    s.cycles.samples=samples
    s.render.filepath=str(out/(name+'.png'))
    if name.endswith(('-hero','-alternate')):
        save(name+'-rig.json',dict(camera=list(map(list,s.camera.matrix_world)),lens=s.camera.data.lens,
            engine=s.render.engine,exposure=s.view_settings.exposure,transform=s.view_settings.view_transform,
            look=s.view_settings.look,seed=s.cycles.seed,samples=samples,width=w,lights={
                o.name:[list(o.location),list(o.rotation_euler),list(o.data.color),o.data.energy,o.data.size]
                for o in s.objects if o.type=='LIGHT'}))
    start=time.perf_counter()
    bpy.ops.render.render(write_still=True)
    times[name]=time.perf_counter()-start
    save(mode+'-times.json',times)


def aim(o,target):
    o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()


def light(name,pos,color,power,size,target):
    bpy.ops.object.light_add(type='AREA',location=pos)
    o=bpy.context.object
    o.name=name
    o.data.energy=power
    o.data.size=size
    o.data.color=color
    aim(o,target)
    return o


def accent(watts):
    # Narrow gridded strip aimed across the upper body, relative to the subject,
    # never attached to the camera. Restrict direct spill by area-light spread.
    w,d,h=focus['size']
    span=max(w,d,h,.09)
    target=Vector(focus['base'])+Vector((0,0,h*.59))
    direction=Vector((1.18,-.14,.35))
    lamp=light('Grazing softbox',target+span*direction,(1,.93,.82),watts,span*.19,target)
    lamp.data.shape='RECTANGLE'
    lamp.data.size_y=span*.71
    lamp.data.spread=math.radians(24)
    return lamp


def corners(item):
    x,y,z=item['base']
    w,d,h=item['box']
    return [Vector((x+a*w/2,y+b*d/2,z+c*h)) for a in (-1,1) for b in (-1,1) for c in (0,1)]


def bounds(item):
    pts=[world_to_camera_view(s,s.camera,v) for v in corners(item)]
    return [min(p.x for p in pts),1-max(p.y for p in pts),max(p.x for p in pts),1-min(p.y for p in pts)]


def audit():
    bpy.context.view_layer.update()
    deps=bpy.context.evaluated_depsgraph_get()
    facts={}
    for row in items:
        g=s.objects[row['name']]
        low=1e6
        parts_list=[]
        feet=[]
        for part in sorted(g.children,key=lambda x:x.name):
            o=part.evaluated_get(deps)
            m=o.to_mesh()
            if not m.vertices:
                raise ValueError('Empty editable part '+o.name)
            coords_world=[o.matrix_world@v.co for v in m.vertices]
            low=min(low,min(v.z for v in coords_world))
            feet.extend(v for v in coords_world if abs(v.z-row['base'][2])<.00008)
            coords=tuple(tuple(round(x,6) for x in v.co) for v in m.vertices)
            parts_list.append([o.name,o.type,len(m.polygons),o.data.materials[0].name,
                hashlib.sha256(repr(coords).encode()).hexdigest(),
                [round(x,5) for r in o.matrix_world for x in r]])
            o.to_mesh_clear()
        gap=low-row['base'][2]
        if abs(gap)>.0002:
            raise ValueError('Support gap '+row['name']+' '+str(gap))
        support=row['parent'] if row['relation'] in ('on','in') else 'Room'
        contacts=[]
        for v in feet[::max(1,len(feet)//16)]:
            for obj in s.objects[support].children:
                if obj.type!='MESH':
                    continue
                obj=obj.evaluated_get(deps)
                inv=obj.matrix_world.inverted()
                ok,pt,_,_=obj.ray_cast(inv@(v+Vector((0,0,.0005))),inv.to_3x3()@Vector((0,0,-1)))
                if ok and abs((obj.matrix_world@pt).z-v.z)<.00021:
                    contacts.append(obj.name)
                    break
        if not contacts:
            raise ValueError('No evaluated support under '+row['name'])
        facts[g.name]=dict(support=support,hits=len(contacts),gap_mm=round(gap*1000,3),parts=len(parts_list),
            signature=hashlib.sha256(json.dumps(parts_list).encode()).hexdigest())
    return facts


def pose(angle):
    a=math.radians(angle)
    tilt=math.radians({'low':21,'high':42,'overhead':69}[doc['view']])
    eye=Vector((math.sin(a)*math.cos(tilt),-math.cos(a)*math.cos(tilt),math.sin(tilt)))
    camera=s.camera
    camera.location=center+eye*distance
    aim(camera,center)
    bpy.context.view_layer.update()


def framing():
    boxes=[bounds(x) for x in items]
    margin=min(min(a,b,1-c,1-d) for a,b,c,d in boxes)
    x,y,u,v=bounds(focus)
    dg=bpy.context.evaluated_depsgraph_get()
    visible=blocked=0
    samples=[]
    for i in range(11):
        for j in range(11):
            a=x+(i+.5)*(u-x)/11
            b=y+(j+.5)*(v-y)/11
            ray=s.camera.matrix_world.to_quaternion()@Vector(((a-.5)*36,(.5-b)*22.5,-s.camera.data.lens))
            hit,loc,normal,idx,obj,matrix=s.ray_cast(dg,s.camera.location,ray.normalized())
            if hit and obj.parent and obj.parent.name==focus['name']:
                visible+=1
                samples.append((a,b))
            elif hit and obj.parent and obj.parent.name!='Room' and (loc-s.camera.location).length<(Vector(focus['base'])-s.camera.location).length:
                blocked+=1
    depths=[world_to_camera_view(s,s.camera,Vector(t['base'])).z for t in items]
    depth=(max(depths)-min(depths))/distance
    guards={}
    # Sample actual visible surfaces, not object boxes, for the spill veto.
    for i in range(40 if mode=='build' or s.frame_current==1 else 0):
        for j in range(25):
            a,b=(i+.5)/40,(j+.5)/25
            ray=s.camera.matrix_world.to_quaternion()@Vector(((a-.5)*36,(.5-b)*22.5,-s.camera.data.lens))
            hit,_,_,_,obj,_=s.ray_cast(dg,s.camera.location,ray.normalized())
            if hit and obj.parent and obj.parent.name!=focus['name']:
                guards.setdefault(obj.parent.name,[]).append([a,b])
    return dict(guards=guards,margin=margin,visible=visible,blocked=blocked,depth=depth,roi=[x,y,u,v],samples=samples)


def setup():
    global s,center,distance
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    s.unit_settings.system='METRIC'
    s.render.engine='CYCLES'
    s.cycles.seed=doc['seed']
    s.cycles.use_denoising=True
    s.cycles.max_bounces=5
    s.render.resolution_percentage=100
    s.render.resolution_x=640
    s.render.resolution_y=400
    s.render.fps=12
    s.frame_end=doc['frames']
    s.view_settings.view_transform='AgX'
    s.view_settings.look='AgX - Medium High Contrast'
    s.world=bpy.data.worlds.new('Air')
    s.world.color=(.05,.065,.095)
    parts.setting(doc)
    for t in items:
        parts.build(t,doc['seed'])
    save('built.json',audit())
    pts=[p for t in items for p in corners(t)]
    center=Vector([(max(p[j] for p in pts)+min(p[j] for p in pts))/2 for j in range(3)])
    center.z*=.79
    bpy.ops.object.camera_add()
    camera=s.camera=bpy.context.object
    camera.name='Arc'
    camera.data.lens=53
    camera.data.clip_start=.01
    # Keep scale fixed across candidate azimuths, expand only for safe framing.
    distance=max(.34,max((p-center).length for p in pts)*2.74)
    candidates=[]
    for a in (-23,8,29):
        pose(a)
        for _ in range(16):
            if min(min(x,y,1-u,1-v) for x,y,u,v in map(bounds,items))>=.05:
                break
            distance*=1.045
            pose(a)
    for a in (-23,8,29):
        pose(a)
        f=framing()
        score=f['visible']-.65*f['blocked']+15*f['depth']-abs(a-8)*.13+min(f['margin'],0)*500
        candidates.append(dict(angle=a,score=score,**f))
    chosen=max(candidates,key=lambda c:c['score'])
    if chosen['visible']<3 or chosen['margin']<0:
        raise ValueError('Focal object hidden or cropped. Move it forward or raise view.')
    # Reclaim dead space while keeping both ends of the move inside frame.
    for _ in range(6):
        distance*=.97
        safe=True
        for offset in (0,11.16):
            pose(chosen['angle']+offset)
            safe &= min(min(x,y,1-u,1-v) for x,y,u,v in map(bounds,items))>.039
        if not safe:
            distance/=.97
            break
    pose(chosen['angle'])
    chosen=chosen|framing()
    for i in range(1,doc['frames']+1):
        pose(chosen['angle']+11.16*(i-1)/(doc['frames']-1))
        for k in ('location','rotation_euler'):
            camera.keyframe_insert(data_path=k,frame=i)
    s.frame_set(1)
    alt=camera.copy()
    alt.animation_data_clear()
    alt.name='Witness'
    s.collection.objects.link(alt)
    s.camera=alt
    pose(-31 if chosen['angle']>=0 else 38)
    alt.location=center+(alt.location-center)*1.09+Vector((0,0,distance*.23))
    aim(alt,center)
    s.camera=camera
    mood=doc['mood']
    dusk=mood=='dusk'
    light('Window',(-.73,.35,.79),(.45,.67,1) if dusk else (1,.78,.5) if mood=='morning' else (.83,.92,1),
          13 if dusk else 55,.45 if mood=='morning' else .87,center)
    light('Bounce',(.45,-.59,.48),(.76,.87,1) if dusk else (1,.89,.73),1.1 if dusk else 5,.76,center)
    for t in items:
        if t['kind']=='lamp':
            p=Vector(t['base'])
            k=t['scale']
            light('Reading pool',p+Vector((0,-.024,.208))*k,(1,.445,.147),5*k*k,.147*k,p+Vector((.05,-.04,0)))
    save('composition.json',dict(options=candidates,chosen=chosen,distance=distance,
        reason='Visible focal rays and depth, penalizing foreground blockers and cropping. Prefer a mild diagonal within similar options.'))
    s.frame_set(1)
    s.cycles.samples=16
    s.render.filepath='//frame-'
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'initial.blend'))
    draw('base',384,6)


def reopen(name):
    global s
    bpy.ops.wm.open_mainfile(filepath=str(out/name),use_scripts=False,load_ui=False)
    s=bpy.context.scene
    facts=audit()
    if facts!=json.loads((out/'built.json').read_text()):
        raise ValueError('Protected mesh or placement changed on reopen')
    return facts


if mode=='build':
    setup()
elif mode=='try':
    reopen('initial.blend')
    original=s.objects['Bounce'].data.energy
    for key,power in json.loads((out/'lights.json').read_text()).items():
        extra=accent(power) if key.startswith('strip') else None
        s.objects['Bounce'].data.energy=original if extra else power
        draw(key,384,6)
        if extra:
            bpy.data.objects.remove(extra,do_unlink=True)
elif mode=='deliver':
    distance=json.loads((out/'composition.json').read_text())['distance']
    selection=json.loads((out/'selection.json').read_text())
    reopen('initial.blend')
    s.objects['Bounce'].data.energy=selection['watts']
    if selection.get('strip'):
        accent(selection['strip'])
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'scene.blend'),relative_remap=False)
    for name in ('initial','scene'):
        facts=reopen(name+'.blend')
        if name=='scene':
            if (abs(s.objects['Bounce'].data.energy-selection['watts'])>.001
                    or (selection.get('strip') and abs(s.objects['Grazing softbox'].data.energy-selection['strip'])>1e-6)):
                raise ValueError('Reopened light energy mismatch')
            save('reopened.json',dict(version=bpy.app.version_string,objects=len(s.objects),protected=facts,
                 strip=s.objects['Grazing softbox'].data.energy if selection.get('strip') else 0,
                 camera=s.camera.data.lens,energy=s.objects['Bounce'].data.energy,seed=s.cycles.seed))
        arc=s.camera
        for which in ('hero','alternate'):
            s.camera=arc if which=='hero' else s.objects['Witness']
            info=framing()
            save(name+'-'+which+'.json',info)
            draw(name+'-'+which,512 if doc['quick'] else 768,9 if doc['quick'] else 16)
    s.camera=arc
    motion=[]
    for i in range(1,doc['frames']+1):
        s.frame_set(i)
        motion.append(framing())
        draw('move-'+str(i),416,7)
    save('path.json',motion)
