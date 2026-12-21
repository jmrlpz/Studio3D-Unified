"""Original editable small scenes and direct/numerical comparison for the scoped MCP drill."""
import math
from pathlib import Path
import sys
from time import perf_counter

import bpy
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from studio3d.base import digest,read,require,write

SCENES={'quartz':('Witness shoe','Quartz deck',.0045),'saddle':('Cobalt saddle head','Slotted saddle',.0035)}
SIZE=(256,192)


def save(path):
    require(not path.exists(),'Use a new trusted .blend')
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)


def open_(path):
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
    return bpy.context.scene


def surface(name,base,metal=0.,rough=.48,granule=0.):
    m=bpy.data.materials.new(name);m.diffuse_color=(*base,1);m.use_nodes=True
    tree=m.node_tree;pri=tree.nodes.get('Principled BSDF')
    for k,v in [('Base Color',(*base,1.)),('Metallic',metal),('Roughness',rough)]:
        pri.inputs[k].default_value=v
    if granule:
        t=tree.nodes.new('ShaderNodeTexNoise')
        t.inputs['Scale'].default_value=93
        bump=tree.nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value=.37;bump.inputs['Distance'].default_value=granule
        tree.links.new(t.outputs['Fac'],bump.inputs['Height']);tree.links.new(bump.outputs['Normal'],pri.inputs['Normal'])
    return m


class Mesh:
    def __init__(self):
        self.v=[];self.f=[];self.mi=[]

    def shape(self,verts,faces,mat):
        i=len(self.v);self.v.extend(verts)
        self.f.extend(tuple(i+k for k in f) for f in faces);self.mi.extend([mat]*len(faces))

    def box(self,x0,x1,y0,y1,z0,z1,mat):
        xy=[(x0,y0),(x1,y0),(x1,y1),(x0,y1)]
        self.shape([(x,y,z) for z in (z0,z1) for x,y in xy],
                   [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],mat)

    def cylinders(self,x,y,rings,mat,n=40):
        self.shape([(x+r*math.cos(2*math.pi*i/n),y+r*math.sin(2*math.pi*i/n),z)
                    for z,r in rings for i in range(n)],
                   [tuple(reversed(range(n))),tuple(range(n*(len(rings)-1),n*len(rings)))]+
                   [(a*n+i,a*n+(i+1)%n,(a+1)*n+(i+1)%n,(a+1)*n+i)
                    for a in range(len(rings)-1) for i in range(n)],mat)

    def link(self,name,*materials):
        data=bpy.data.meshes.new(name);data.from_pydata(self.v,[],self.f);data.update()
        for m in materials:data.materials.append(m)
        ob=bpy.data.objects.new(name,data);bpy.context.scene.collection.objects.link(ob)
        for f,i in zip(data.polygons,self.mi,strict=True):f.material_index=i
        return ob


def aim(o,where):
    o.rotation_euler=(Vector(where)-o.location).to_track_quat('-Z','Y').to_euler()


def camera(name,xyz,where,lens):
    data=bpy.data.cameras.new(name);data.lens=lens
    o=bpy.data.objects.new(name,data);bpy.context.scene.collection.objects.link(o)
    o.location=xyz;aim(o,where);return o


def lamp(name,xyz,where,watt,size,rgb):
    d=bpy.data.lights.new(name,'AREA');d.energy=watt;d.size=size;d.color=rgb
    o=bpy.data.objects.new(name,d);bpy.context.scene.collection.objects.link(o);o.location=xyz;aim(o,where)


def author(path,case):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=bpy.context.scene;sc.name='Quartz gauge' if case=='quartz' else 'Split saddle calibrator'
    sc.unit_settings.system='METRIC';sc.unit_settings.scale_length=1
    sc.render.resolution_x,sc.render.resolution_y=SIZE;sc.render.resolution_percentage=100
    sc.render.engine='CYCLES';sc.cycles.device='CPU';sc.cycles.samples=24
    sc.cycles.seed=31;sc.cycles.use_denoising=False;sc.render.image_settings.color_mode='RGB'
    sc.render.threads_mode='FIXED';sc.render.threads=2;sc.view_settings.view_transform='AgX'
    w=bpy.data.worlds.new('Dark cool test bench');w.use_nodes=True
    w.node_tree.nodes.get('Background').inputs[0].default_value=(.17,.21,.24,1)
    w.node_tree.nodes.get('Background').inputs[1].default_value=.18;sc.world=w
    subject,support,gap=SCENES[case]
    metal=surface('Brushed warm nickel' if case=='quartz' else 'Cobalt oxide blue',(.41,.30,.17) if case=='quartz' else (.034,.145,.23),.84,.34,.00014)
    dark=surface('Charcoal anodized',(.055,.067,.074),.71,.44,.00012)
    brass=surface('Amber needle inlay',(.45,.23,.04),.70,.29)
    dial=surface('Ceramic phosphor dial',(.48,.52,.43),0.,.38)
    stone=surface('Rough violet quartz' if case=='quartz' else 'Forged dark saddle',(.125,.139,.164),.19,.64,.00030)
    backdrop=surface('Dark olive field cloth',(.049,.056,.049),.02,.79,.00055)
    base=Mesh();base.box(-2,2,-2,2,-.045,-.044,0);base.link('Worktop',backdrop)
    deck=Mesh()
    if case=='quartz':
        deck.box(-.17,.17,-.116,.116,-.018,0,0)
    else:  # both end pads have vertex witnesses, but a slot crosses the WHOLE base.
        deck.box(-.17,-.011,-.116,.116,-.018,0,0)
        deck.box(.011,.17,-.116,.116,-.018,0,0)
    deck.link(support,stone)
    for i in range(12):
        ob=Mesh();x=-.157+i*.027
        ob.box(x,x+.006,.083,.099,.0002,.0007,0);ob.link(f'Reference tick {i+1:02}',brass)
    s=Mesh();s.box(-.071,.071,-.059,.059,0,.008,0)
    s.box(-.062,.062,-.049,.049,.008,.013,1)
    s.cylinders(0,0,[(.013,.044),(.018,.051),(.038,.051),(.044,.048),(.045,.043)],0)
    s.cylinders(0,0,[(.044,.043),(.047,.041)],3)
    for j in range(36):
        theta=j*math.tau/36
        inside=.030 if j%3==0 else .035
        xy=[(r*math.cos(a),r*math.sin(a),.0473) for r,a in [(inside,theta-.016),(.038,theta-.016),(.038,theta+.016),(inside,theta+.016)]]
        s.shape(xy,[(0,1,2,3)],1)
    s.shape([(0,-.002,.048),(.028,.017,.048),(-.004,.003,.048)],[(0,1,2)],2)
    for x in (-.057,.057):
        for y in (-.046,.046):s.cylinders(x,y,[(.008,.004),(.014,.0038)],1,12)
    ob=s.link(subject,metal,dark,brass,dial);ob.location.z=gap
    lamp('Cream softbox',(-.16,-.13,.27),(0,0,.03),11,.18,(1,.82,.58))
    lamp('Blue window',(.08,.106,.22),(0,0,.03),12,.12,(.61,.76,1))
    lamp('Raking gap strip',(-.19,.12,.039),(0,0,.014),1.45,.035,(.65,.79,1))
    sc.camera=camera('Hero',(.213,-.286,.191),(0,0,.011),59)
    camera('Contact witness',(.151,-.270,.042),(0,0,.009),72)
    save(path)


def inventory(sc,queries,n):
    result=[]
    for query in queries:
        timings=[]
        for _ in range(n):
            t=perf_counter()
            rows=[{'name':o.name,'type':o.type} for o in sc.objects if query.casefold() in o.name.casefold()]
            timings.append(perf_counter()-t)
        result.append(dict(query=query,objects=rows,seconds=timings))
    return result


def native_contact(sc,roles):
    support,subject=[sc.objects[roles[k]] for k in ('support','subject')]
    deps=bpy.context.evaluated_depsgraph_get();ev=support.evaluated_get(deps);inv=ev.matrix_world.inverted()
    world=[subject.matrix_world@subject.data.vertices[i].co for i in range(4)]
    def probe(p):
        hit,pt,*_=ev.ray_cast(inv@Vector((p.x,p.y,p.z+.12)),inv.to_3x3()@Vector((0,0,-1)))
        return float(p.z-(ev.matrix_world@pt).z) if hit else None
    x0,y0,z=world[0];x1,y1,_=world[2]
    grid=[probe(Vector((x0+i*(x1-x0)/20,y0+j*(y1-y0)/20,z))) for i in range(21) for j in range(21)]
    known=[x for x in grid if x is not None]
    return dict(geometric_role=subject.name,support_role=support.name,local_origin_z_m=float(subject.location.z),
                corners_m=[probe(p) for p in world],grid_side=21,
                grid_probes=len(grid),grid_unsupported=sum(x is None for x in grid),
                supported_gap_min_m=min(known),supported_gap_max_m=max(known))


def evaluate(folder,case):
    from studio3d.tech_support import audit_planar_support,correct_planar_support
    path=folder/'Workshop.blend';binding=read(folder/'role-intake.json')
    subject,support,_=SCENES[case]
    roles=dict(subject=subject,support=support)
    spec=dict(base_vertices=[0,1,2,3],max_float_m=.0003,max_embed_m=.0001,max_translation_m=.015)
    t=perf_counter();sc=open_(path);direct_open=perf_counter()-t
    evidence=dict(direct_open_seconds=direct_open,direct_inventory=inventory(sc,[subject,support],25))
    require(binding['source_sha256']==digest(path) and binding['scene_name']==sc.name and
            binding['scene_object_count']==len(sc.objects) and binding['roles']==roles,
            'Live role intake failed direct identity check; no changes')
    evidence['before']=native_contact(sc,roles)
    evidence['full_guard_before']=audit_planar_support(sc.objects[support],sc.objects[subject],spec)
    # Fair lightweight direct recipe: four real basal rays, rather than guessed Z.
    # This is not a representation of everything native bpy can do.
    d=evidence['before']['corners_m']
    require(all(v is not None for v in d),'Direct example expected four valid corner hits')
    sc.objects[subject].location.z-=min(d);bpy.context.view_layer.update()
    save(folder/'Direct-four-corners.blend')
    evidence['direct_reopened']=native_contact(open_(folder/'Direct-four-corners.blend'),roles)
    sc=open_(path)
    try:
        corrected=correct_planar_support(sc.objects[support],sc.objects[subject],spec)
    except ValueError as exc:
        evidence['guard_decision']={'status':'held','reason':str(exc)}
        require(native_contact(sc,roles)==evidence['before'],'Held edit changed source pose')
    else:
        save(folder/'Hybrid-guarded.blend')
        evidence['guard_decision']={'status':'accepted','detail':corrected}
        evidence['guard_reopened']=native_contact(open_(folder/'Hybrid-guarded.blend'),roles)
    require(digest(path)==binding['source_sha256'],'Source hash changed')
    require((evidence['guard_decision']['status']=='accepted')==(case=='quartz'),'Physical hold expectation differs')
    if case=='quartz':
        left,right=evidence['direct_reopened'],evidence['guard_reopened']
        require(left['grid_unsupported']==right['grid_unsupported']==0 and all(
            abs(left[k]-right[k])<1e-6 for k in ('local_origin_z_m','supported_gap_min_m','supported_gap_max_m')),
            'Flat positive control differs by more than one micrometre')
    else:
        require(evidence['direct_reopened']['grid_unsupported']>0 and not (folder/'Hybrid-guarded.blend').exists(),
                'Transfer did not actually exercise the held failure')
    write(folder/'native-readback.json',evidence)


def capture(folder):
    for tag,n in [('before','Workshop.blend'),('direct','Direct-four-corners.blend'),('hybrid','Hybrid-guarded.blend')]:
        if not (folder/n).exists():continue
        sc=open_(folder/n)
        for cam in ('Hero','Contact witness'):
            sc.camera=sc.objects[cam];sc.render.filepath=str(folder/(tag+'-'+cam.split()[0].lower()+'.png'))
            bpy.ops.render.render(write_still=True)


if __name__=='__main__':
    stage,case,out=sys.argv[sys.argv.index('--')+1:]
    folder=Path(out).resolve()
    if stage=='author':author(folder/'Workshop.blend',case)
    elif stage=='native':evaluate(folder,case)
    elif stage=='capture':capture(folder)
    else:raise ValueError('Unknown fixed fixture stage')
