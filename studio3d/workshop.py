"""Independent file-oriented scenes. No scripts, file paths or expressions in the model format."""
from .base import *
from .contracts import validate
from .project import LIMITS

def prepare(spec,edit=None):
    scene=validate('Scene',read(spec))
    ids={r['id']:r for r in scene['objects']}
    require(len(ids)==len(scene['objects']),'Duplicate object ID')
    require(set(scene['protect'])<=set(ids),'Missing protected ID')
    require(all(c['above'] in ids and c['below'] in ids and c['above']!=c['below'] for c in scene['contacts']),'Invalid pair')
    for x in ids.values():
        require(x['bevel_m']<min(x['size_m'])/2,'Bevel exceeds half width')
    require(all(math.dist(scene[k],scene['look_m'])>.1 for k in ('eye_m','alternate_m','key_m')),'Invalid camera or light')
    require(scene['eye_m']!=scene['alternate_m'],'Provide a second view')
    if edit:
        change=validate('Edit',read(edit))
        require(change['base_sha256']==digest(spec),'Stale base')
        key=change['asset_id']
        require(key in ids and key not in scene['protect'],'Protected or missing asset')
        ids[key]['center_m']=[a+b for a,b in zip(ids[key]['center_m'],change['delta_m'])]
        validate('Scene',scene)
    return scene

def inspect_scene(scene,records):
    tests={}
    advice=[]
    for k,row in records.items():
        tests['mesh/'+k]=row['faces']>0 and row['open_edges']==row['degenerate']==0
        if k in scene['protect']:
            for view in ['hero','alternate']:
                lo,hi=row[view]
                tests[view+'/'+k]=lo[2]>0 and min(lo[:2])>=0 and max(hi[:2])<=1
    for pair in scene['contacts']:
        hi,lo=pair['above'],pair['below']
        a,b=records[hi]['bounds'],records[lo]['bounds']
        gap=a[0][2]-b[1][2]
        overlap=[min(a[1][i],b[1][i])-max(a[0][i],b[0][i]) for i in range(2)]
        tests['support/'+hi+'/'+lo]=abs(gap)<=pair['tolerance_m'] and min(overlap)>0
        advice.append(dict(above=hi,below=lo,signed_gap_m=gap,xy_overlap_m=overlap,
            movable=[k for k in (hi,lo) if k not in scene['protect']]))
    return tests,advice

def compose(spec,edit,out):
    out=root_dir(out)
    require(not out.exists(),'Use a new candidate folder')
    scene=prepare(spec,edit)
    out.parent.mkdir(parents=True,exist_ok=True)
    guard(out.parent,LIMITS,dict(attempts=0,tokens=0,seconds=0))
    out.mkdir()
    write(out/'scene.json',scene)
    invoke([blender(),'-b','--factory-startup','--disable-autoexec','--python-exit-code','1',
            '--python','adapters/workshop.py','--',out],240)
    invoke(['node','web/validate.cjs',out/'workshop.glb',out/'validation.json'])
    tests,advice=inspect_scene(scene,read(out/'bounds.json'))
    tests['glb']=not read(out/'validation.json')['issues']['numErrors']
    result=dict(base_sha256=digest(out/'scene.json'),failed=[k for k,v in tests.items() if not v],
        joints=advice,tests=tests,visual_review='pending',
        note='Axis-aligned box checks. Verify actual contact, occlusion and artistic quality in both renders.',
        hashes=hashes(out,[f.name for f in out.iterdir()]))
    write(out/'review.json',result)
    return int(not all(tests.values())),result
