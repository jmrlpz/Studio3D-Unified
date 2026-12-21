"""Fit on the hero only, then assemble declared matched-view evaluation artifacts."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

import numpy as np
from PIL import Image,ImageDraw

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from studio3d.imaging import measurements,rgb
from studio3d.relight import propose


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(name):
    return json.loads((folder/name).read_text(encoding='utf-8'))


def write(name,obj):
    p=folder/name
    with p.open('x',encoding='utf-8') as f:
        f.write(json.dumps(obj,indent=2)+'\n')


def instrument(option,witness,anchors):
    start=time.perf_counter()
    cmd=[sys.executable,'-B','-m','studio3d.optics_registration',
         str(folder/'witness-baseline.png'),str(folder/witness),'--backend',option]
    for box in anchors:
        cmd.extend(('--anchor',','.join(map(str,box))))
    r=subprocess.run(cmd,text=True,capture_output=True,check=False,timeout=25)
    if r.returncode not in (0,1):
        raise RuntimeError(f'Registration failed to run: {r.stderr}')
    return dict(report=json.loads(r.stdout),seconds=round(time.perf_counter()-start,5),
                exit_code=r.returncode)


def fit():
    s=read('setup.json')
    if digest(folder/'source.blend') != s['source_sha256']:
        raise ValueError('Original native state changed')
    for sub in ('dark','light-0','light-1','light-2','target-hero','target-shift',
                'witness-baseline','witness-target','witness-shift'):
        file=sub+'.png'
        if digest(folder/file)!=s['records'][sub]['files'][file]:
            raise ValueError('Input does not match native capture '+file)
    checks={}
    for backend in ('opencv','numpy'):
        checks[backend]={key:instrument(backend,'witness-'+key+'.png',s['anchors'])
                         for key in ('shift','target')}
        if [r['exit_code'] for r in checks[backend].values()] != [1,0]:
            raise RuntimeError(json.dumps(checks,indent=2))
        if checks[backend]['shift']['report']['status']!='misregistered':
            raise RuntimeError('Expected measured misregistration, not merely a failure to find witnesses')
    if checks['opencv']['shift']['report']['offset_px']!=checks['numpy']['shift']['report']['offset_px']:
        raise RuntimeError('Witness backend offsets disagree')
    cases={}
    # The wrong-target arm is deliberately evaluated separately, never promoted.
    for name,input_ in [('unregistered','target-shift.png'),('verified','target-hero.png')]:
        image=rgb(folder/input_)
        h,w=image.shape[:2]
        m=np.zeros((h,w),dtype=bool)
        m[h//5:4*h//5,w//5:4*w//5]=True
        start=time.perf_counter()
        case=propose(folder,image,m,3)
        cases[name]=dict(case,seconds=round(time.perf_counter()-start,6),input=input_,
                         input_sha256=digest(folder/input_))
    write('proposal.json',dict(source_sha256=s['source_sha256'],checks=checks,
       deferred_before_fit=True, direct_registered_equivalent=True,**cases))


def evaluate():
    s=read('setup.json')
    p=read('proposal.json')
    n=read('native-report.json')
    if n['source_sha256']!=s['source_sha256'] or digest(folder/'source.blend')!=s['source_sha256']:
        raise ValueError('Source was not preserved')
    if digest(folder/'verified-derivative.blend')!=n['derivative_sha256']:
        raise ValueError('Derivative was changed after reopening')
    h,w=rgb(folder/'target-hero.png').shape[:2]
    board=Image.new('RGB',(4*w,2*(h+26)),(24,26,29))
    draw=ImageDraw.Draw(board)
    target_files=['target-hero','target-held']
    arms=['baseline','unregistered','verified']
    results={}
    for y,(view,target) in enumerate(zip(('hero','held'),target_files,strict=True)):
        base=rgb(folder/(target+'.png'))
        masks=np.ones((h,w),dtype=bool)
        shots=[target]+[a+'-'+view for a in arms]
        for x,nm in enumerate(shots):
            path=folder/(nm+'.png')
            with Image.open(path) as image:
                board.paste(image,(x*w,y*(h+26)))
            draw.text((x*w+4,y*(h+26)+h+4),nm,fill='white')
        results[view]={a:measurements(rgb(folder/(a+'-'+view+'.png')),base,masks) for a in arms}
    out=folder/'matched-comparison.png'
    if out.exists(): raise ValueError('Choose fresh evidence outputs')
    board.save(out)
    record=dict(subject=s['subject'],model_comparison=False,
         registration={k:{'shift_px':v['shift']['report']['offset_px'],
             'shift_seconds':v['shift']['seconds'],'match_seconds':v['target']['seconds']}
             for k,v in p['checks'].items()},
         known_target_gains=s['known_target_gains'],candidate_gains={k:p[k]['gains'] for k in ('verified','unregistered')},
         display=results,linear_holdout=n['guard'],protected=s['protected'],
         phase_render_wall_sum_seconds=dict(setup=sum(r['seconds'] for r in s['records'].values()),
                                          corrections=sum(r['seconds'] for r in n['records'].values())),
         render_exact_appearance_review='not independently assessed',
         source_preserved=n['source_preserved'],reopened_objects=n['reopened_object_count'],
         comparison_sha256=digest(out),tokens=None,gpu_usage=None,peak_ram=None)
    write('evaluation.json',record)
    with (folder/'quality.csv').open('x',encoding='ascii',newline='') as f:
        table=csv.writer(f)
        table.writerow(('subject','condition','view','encoded_rgb_mae','raw_rgb_mae','protected_raw_mae','decision'))
        for a in arms:
            for v in ('hero','held'):
                linear=n['guard']['verified' if a=='baseline' else a]['holdout'] if v=='held' else None
                when='before_mae' if a=='baseline' else 'after_mae'
                table.writerow((s['subject'],a,v,results[v][a]['mae'],
                    linear[when] if linear else None,
                    linear['regions']['material emblem'][when] if linear else None,
                    n['guard'][a]['status'] if a!='baseline' and v=='held' else None))
    print(json.dumps(record))


def details():
    s=read('setup.json')
    x,y,w,h=s['protected']
    pad,font_area,scale=10,20,4
    box=(x-pad,y-pad,x+w+pad,y+h+pad)
    width,height=(w+2*pad)*scale,(h+2*pad)*scale
    board=Image.new('RGB',(width*4,height+font_area),(22,24,26))
    draw=ImageDraw.Draw(board)
    for idx,name in enumerate(('target','baseline','unregistered','verified')):
        with Image.open(folder/(name+'-held.png')) as image:
            board.paste(image.crop(box).resize((width,height),Image.Resampling.NEAREST),(idx*width,0))
        draw.text((idx*width+4,height+1),name,fill='white')
    out=folder/'protected-held-detail-x4.png'
    if out.exists():
        raise ValueError('Choose fresh evidence outputs')
    board.save(out)
    write('detail.json',dict(sha256=digest(out),source_crop=list(box),protected=s['protected'],
                             scale=4,filter='nearest; no upscaling used in the quantitative score'))


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('stage',choices=('fit','evaluate','details'))
    ap.add_argument('folder',type=Path)
    ns=ap.parse_args()
    folder=ns.folder.resolve(strict=True)
    globals()[ns.stage]()
