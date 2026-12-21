"""Build an unseen instrument stand and bench slab controls, then independently reopen."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from studio3d.tech_contact_pads import correct_contact_pads

parser=argparse.ArgumentParser()
parser.add_argument('--out',type=Path,required=True)
parser.add_argument('--reopen',action='store_true')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
p=({'A left':(-.98,-.6,-.54,-.24),'B right':(.54,-.6,.98,-.24),
    'C rear':(-.22,.42,.22,.78)})
PADS={name:list(range(i*8,i*8+4)) for i,name in enumerate(p)}
POLICY={'max_air_m':.0025,'max_embed_m':.0005,'contact_band_m':.0015,'min_contact_fraction':.85}

def emit(path, value):
    with path.open('x',encoding='utf8',newline='\n') as f:
        json.dump(value,f,indent=2)
        f.write('\n')

def mesh(name,verts,faces):
    m=bpy.data.meshes.new(name)
    m.from_pydata(verts,[],faces)
    m.update()
    o=bpy.data.objects.new(name,m)
    bpy.context.scene.collection.objects.link(o)
    return o

def rectangle(rect):
    a,b,c,d=rect
    return [(a,b),(c,b),(c,d),(a,d)]

def slab(name,mode):
    verts,faces=[],[]
    for label,(l,d,r,u) in p.items():
        floor=.012 if mode!='step' or label!='C rear' else .003
        area=[(l-.06,d-.06,r+.06,u+.06)]
        if mode=='slot' and label=='C rear':
            area=[(l-.06,d-.06,-.022,u+.06),(.022,d-.06,r+.06,u+.06)]
        for rect in area:
            q=len(verts)
            verts.extend((x,y,floor+.0009*x-.0005*y) for x,y in rectangle(rect))
            faces.append(tuple(range(q,q+4)))
    return mesh(name,verts,faces)

def stand(name):
    verts,faces=[],[]
    for rect in p.values():
        start=len(verts)
        verts.extend((x,y,z) for z in (0.,.15) for x,y in rectangle(rect))
        faces.extend(tuple(start+i for i in f) for f in
                     ((3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)))
    ob=mesh(name,verts,faces)
    ob.location.z=.024
    ob.shape_key_add(name='Basis',from_mix=False)
    offsets=ob.shape_key_add(name='Evaluated sole insert +3 mm',from_mix=False)
    for v in offsets.data:
        v.co.z+=.003
    offsets.value=1.
    return ob

if args.reopen:
    # Native object-local raycasts independent of planning clipper, using exact
    # saved evaluators. Dense 9x9 quadrature per pad checks a second metric.
    stand=bpy.context.scene.objects['Survey instrument stand']
    slab=bpy.context.scene.objects['Sloped mounting slab']
    dg=bpy.context.evaluated_depsgraph_get()
    t=slab.evaluated_get(dg)
    o=stand.evaluated_get(dg)
    ms=o.to_mesh()
    inv=t.matrix_world.inverted()
    rows={}
    for name,ids in PADS.items():
        ps=[o.matrix_world@ms.vertices[i].co for i in ids]
        a,b,c,d=ps
        values=[]
        for j in range(9):
            for i in range(9):
                s,r=i/8,j/8
                v=a*(1-s)*(1-r)+b*s*(1-r)+c*s*r+d*(1-s)*r
                ray=inv@Vector((v.x,v.y,v.z+1.))
                hit,pt,_,_=t.ray_cast(ray,inv.to_3x3()@Vector((0.,0.,-1.)))
                assert hit
                values.append(v.z-(t.matrix_world@pt).z)
        assert min(values)>=-POLICY['max_embed_m']-.000002 and max(values)<=POLICY['contact_band_m']+.000002
        rows[name]={'probes':len(values),'min_gap_m':min(values),'max_gap_m':max(values),
                    'near_contact_fraction':sum(g<=POLICY['contact_band_m'] for g in values)/len(values)}
    o.to_mesh_clear()
    print(json.dumps(rows))
    emit(args.out/'reopen.json',{'native_reopened':True,'method':'separate object-local raycasts','pads':rows})
else:
    args.out.mkdir(parents=True,exist_ok=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    terrain=slab('Sloped mounting slab','solid')
    obj=stand('Survey instrument stand')
    bpy.context.view_layer.update()
    dg=bpy.context.evaluated_depsgraph_get()
    raw=min((obj.matrix_world@v.co).z for v in obj.data.vertices)
    ev=obj.evaluated_get(dg)
    me=ev.to_mesh()
    min_eval=min((ev.matrix_world@v.co).z for v in me.vertices)
    ev.to_mesh_clear()
    good=correct_contact_pads(terrain,obj,PADS,POLICY)
    assert good['correction']=='seated' and good['after']['all_pads_pass']
    assert abs(good['translation_z_m']+.014318)<.000005, (good['translation_z_m'],raw,min_eval,[(n,p['min_gap_m'],p['max_gap_m']) for n,p in good['before']['pads'].items()])
    assert all(v['near_contact_fraction']>=.999 for v in good['after']['pads'].values())
    report={'original_raw_mesh_min_m':raw,'original_evaluated_min_m':min_eval,
            'corrected':good,'adversarial':{}}
    transform=obj.matrix_world.copy()
    for mode,reason in [('step','conflicting_pad_heights'),('slot','incomplete_or_layered_pad_support')]:
        bad=slab(mode+' control',mode)
        bpy.context.view_layer.update()
        result=correct_contact_pads(bad,obj,PADS,POLICY)
        assert result['correction']=='refused' and result['before']['candidate']['reason']==reason
        assert obj.matrix_world==transform
        report['adversarial'][mode]=result['before']
        bad.hide_render=True
        bad.hide_set(True)
    result=bpy.ops.wm.save_as_mainfile(filepath=str((args.out/'three-contact-stand.blend').resolve()),compress=True)
    assert 'FINISHED' in result
    emit(args.out/'measurements.json',report)
