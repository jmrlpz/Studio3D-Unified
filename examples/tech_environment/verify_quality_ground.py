"""Reopen saved trusted arms and independently verify the controlled changes."""
import argparse, hashlib, json, sys
from pathlib import Path
import bpy

p=argparse.ArgumentParser()
p.add_argument('--case',type=Path,required=True)
p.add_argument('--out',type=Path,required=True)
args=p.parse_args(sys.argv[sys.argv.index('--')+1:])

def fp(payload):
    return hashlib.sha256(json.dumps(payload,separators=(',',':')).encode()).hexdigest()
def mm(o):
    return [list(r) for r in o.matrix_world]
def sig(ob):
    return {'name':ob.name,'transform':mm(ob), 'vertex_signature':fp(tuple(tuple(v.co) for v in ob.data.vertices)),
            'polygons':fp(tuple(tuple(f.vertices) for f in ob.data.polygons))}
def measure(file):
    bpy.ops.wm.open_mainfile(filepath=str(file),use_scripts=False)
    s=bpy.context.scene
    terrain=next(o for o in s.objects if 'Damp forest hollow' in o.name)
    zone=terrain.data.attributes['habitat_moisture']
    bg=sorted([o for o in s.objects if o.type=='MESH' and o.name.startswith(
        ('Damp forest hollow','Delaminated stone','Shard ','Mineral grains'))],key=lambda o:o.name)
    authored=[sig(o) for o in bg]
    fixed={
        'background_geometry':fp(authored),
        'cameras':fp({o.name:(mm(o),o.data.lens,o.data.clip_start) for o in s.objects if o.type=='CAMERA'}),
        'lights':fp({o.name:(mm(o),o.data.energy,o.data.size,tuple(o.data.color)) for o in s.objects if o.type=='LIGHT'}),
        'quality':(s.render.resolution_x,s.render.resolution_y,s.cycles.samples,s.cycles.device,
                   s.render.threads,s.view_settings.exposure,s.view_settings.view_transform),
    }
    layout={}
    for n in ('leaf','moss'):
        coll=s.collection.children[f'Grounded {n}']
        layout[n]={'count':len(coll.objects),'pose_sha256':fp([(o.name,mm(o),o.data.name)
              for o in sorted(coll.objects,key=lambda o:o.name)]),
              'shared_datablocks':len({o.data.as_pointer() for o in coll.objects})}
    mn=min(v.value for v in zone.data);mx=max(v.value for v in zone.data)
    return {'fixed':fixed,'instances':layout,'moisture_field':[mn,mx],
            'scene_sha256':hashlib.sha256(file.read_bytes()).hexdigest()}

names=[name for name in ('native','placed','coupled') if (args.case/name/'scene.blend').is_file()]
assert 'native' in names and 'coupled' in names
parts={n:measure((args.case/n/'scene.blend').resolve()) for n in names}
assert len({fp(row['fixed']) for row in parts.values()})==1, 'Uncontrolled camera/scene difference: '+repr({k:v['fixed'] for k,v in parts.items()})
for row in parts.values():
    assert row['instances']['leaf']['count']==144 and row['instances']['moss']['count']==160
if 'placed' in parts:
    assert parts['placed']['instances']==parts['coupled']['instances'], 'Material stage moved assets'
assert parts['native']['instances']!=parts['coupled']['instances']
assert max(parts['native']['moisture_field'])-min(parts['native']['moisture_field']) < .000001
assert max(parts['coupled']['moisture_field'])-min(parts['coupled']['moisture_field']) > .40
with args.out.open('x',encoding='utf8',newline='\n') as f:
    json.dump({'status':'pass','arms':parts},f,indent=2)
    f.write('\n')
print('Verified reopened scene, camera, lights, count, and mutually controlled edits.')
