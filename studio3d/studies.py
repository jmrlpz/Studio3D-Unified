"""Local creative lighting study. The fixture and grader stay on the operator's side."""
from .base import ROOT, digest, read, write, require, hashes, verify, stamp, root_dir
from .native import build
import time
from pathlib import Path

SPEC = ROOT/'benchmarks/studies.json'


def cases(spec,case):
    return [(name,row) for name,row in spec['cases'].items() if case is None or name==case]


def stage_all(folder, assets, case=None):
    spec = read(SPEC)
    require(assets, 'Specify --assets containing the four CC0 GLBs')
    out = root_dir(folder)
    out.mkdir(exist_ok=True, parents=True)
    for name, item in cases(spec,case):
        asset = root_dir(assets)/(name+'.glb')
        require(digest(asset)==item['sha256'], 'Unexpected asset '+name)
        d = out/name
        lock = stamp([digest(SPEC),*[digest(ROOT/'adapters'/(k+'.py')) for k in ['stage','native','plates']]])
        if (d/'prepared.json').exists():
            record = read(d/'prepared.json')
            require(record['lock']==lock, 'Changed fixtures. Use a fresh study')
            verify(d,record['hashes'])
            continue
        t = time.monotonic()
        stage = build(d/'set', dict(asset=str(asset), lights=spec['lights'], width=spec['width'],
                      **{k:item[k] for k in ['exposure','lift','floor','distance','angles','elevation','turn']}),'stage')
        job = dict(source=str(stage/'studio.blend'), lights=[r[0] for r in spec['lights']],
                   cameras=['Hero','Control'], samples=spec['samples'], width=spec['width'])
        build(d/'target',dict(**job,gains=item['gains'],repeat=True),'plates')
        build(d/'basis',dict(**job,gains=[1]*5,basis=True),'plates')
        write(d/'prepared.json',dict(seconds=time.monotonic()-t, lock=lock,
              hashes=hashes(d,[p.relative_to(d).as_posix() for p in d.rglob('*') if p.is_file()])))
    return dict(prepared=[name for name,_ in cases(spec,case)])

def proxies(folder, case=None):
    """Run the unchanged v1 workshop as a preparatory blockout. These are operator templates."""
    from .workshop import compose
    from .imaging import board
    spec=read(SPEC)
    info={}
    for name,item in cases(spec,case):
        d=folder/name
        if (d/'proxy.json').exists():
            info[name]=read(d/'proxy.json')
            continue
        lo,hi=read(d/'set/stage.json')['original_bounds']
        dims=[b-a for a,b in zip(lo,hi)]
        x,y,z=[v/max(dims) for v in dims]
        if item['turn']>1:
            x,y=y,x
        def block(key,shape,dims,loc,pigment):
            return dict(id=key,shape=shape,center_m=loc,size_m=dims,rotation_deg=[0]*3,
                        bevel_m=.002,color=pigment,roughness=.45,metallic=0,glow=0)
        zmid=z/2+item['lift']
        template=dict(schema_version=1,units='m',eye_m=[.48,-item['distance'],zmid+item['elevation'][0]],
            look_m=[0,0,zmid],alternate_m=[-2.2,-3,zmid+.9],key_m=[-2,-1.5,3.4],lens_mm=56,
            sky=[.04,.045,.05],selected_1080=False,protect=['subject'],
            objects=[block('floor','box',[8,8,.08],[0,0,-.04],item['floor']),
                     block('subject',{'WaterBottle':'cylinder','BarramundiFish':'sphere'}.get(name,'box'),
                           [x,y,z],[0,0,zmid],[.21,.2,.18])],
            contacts=[] if item['lift'] else [dict(above='subject',below='floor',tolerance_m=.001)])
        write(d/'scene.json',template)
        t=time.monotonic()
        status,review=compose(d/'scene.json',None,d/'v1')
        info[name]=dict(seconds=time.monotonic()-t,failed=review['failed'],checks=len(review['tests']),
                        note=review['note'],visual_review=review['visual_review'],status=status)
        write(d/'proxy.json',info[name])
    return info

def image_uri(im):
    import base64, io
    f=io.BytesIO()
    im.save(f,'PNG')
    return 'data:image/png;base64,'+base64.b64encode(f.getvalue()).decode()


def solicit(root,worker=None,case=None):
    """One independent, stateless response for each arm. Only send the montage and prompt."""
    from .imaging import rgb,region,board
    from .relight import propose,CAP
    from .contracts import obj,vec
    from .base import encode,parse
    from PIL import Image
    import numpy as np
    spec=read(SPEC)
    schema=obj(gains=vec(0,CAP,5))
    names=[l[0] for l in spec['lights']]
    status={}
    for i,(name,item) in enumerate(spec['cases'].items()):
        if case is not None and name!=case:continue
        d=root/name
        verify(d,read(d/'prepared.json')['hashes'])
        maskfile=d/'set/matte-0.png'
        source=d/'target/view-0.png'
        plates=[d/'basis'/f'light-{j}.png' for j in range(5)]
        target=rgb(source)
        mask=region(maskfile,target.shape)
        # Common statistics are observations available to all arms, never the target gains.
        def mean(f):
            x=rgb(f)
            return [round(float(v),3) for v in x[mask].mean(axis=0)]
        files=[source,*plates]
        common=(item['brief']+' Match the top left target by setting the energy multiplier on each '
            'of five existing lights, range 0 to 2.5. Other panels show individual lights at gain 1 '
            'in reading order. Zero turns a lamp off. Same object and locked cameras. '
            'Return JSON with gains as five numbers in this order '+encode(names)+'. '
            'Subject mean display RGB for target then each panel '+encode([mean(f) for f in files])+'. ')
        for arm in ('ABC'[i%3:]+'ABC'[:i%3]):
            out=d/'packets'/arm
            out.mkdir(exist_ok=True,parents=True)
            if (out/'answer.json').exists():
                status[name+arm]='already recorded'
                continue
            t=time.monotonic()
            extra=''
            if arm=='B':
                review=read(d/'proxy.json')
                extra=('Original Studio3D blockout was built with compose and reviewed. '
                       'Proceed in Blender for the final. '+encode(review)+' '+
                       (ROOT/'plugins/studio3d-workshop/skills/studio3d-illumination/SKILL.md').read_text('utf8').split('## Inputs')[0].split('---')[-1])
            if arm=='C':
                fit=propose(d/'basis',target,mask,5)
                extra=('Studio3D estimates gains from isolated render plates using linear light. '
                       'If credible copy the proposal or make a better choice. '+encode(fit))
                write(d/'proposal.json',fit)
            prompt=common+extra+' Reply only with the gains object.'
            if arm=='B':
                files_b=[*files,d/'v1/hero.png',d/'v1/alternate.png']
                im=board(files_b,['Target',*names,'Blockout','Alternate'],out/'input.png',3,(280,178))
            else:
                im=board(files,['Target',*names],out/'input.png',3,(280,178))
            request=dict(prompt=prompt,schema=schema,seed=spec['seed']+i,max_tokens=256,image_sha256=digest(out/'input.png'))
            write(out/'request.json',request)
            if worker:
                before=worker.tokens
                uri=image_uri(im)
                start=time.monotonic()
                reply=worker.ask(prompt,uri,seed=request['seed'],schema=schema,max_tokens=256)
                end=time.monotonic()
                write(out/'answer.json',dict(model=worker.model,tokens=worker.tokens-before,
                      seconds=end-start,setup_s=start-t,reply=reply,packet=stamp(request)))
            status[name+arm]='received' if worker else 'ready'
    return status

def read_gains(request_file, answer_file):
    from .base import parse
    from .relight import CAP
    req = read(request_file)
    reply = read(answer_file)
    if isinstance(reply,dict) and 'reply' in reply:
        require(reply.get('packet')==stamp(req), 'Answer belongs to another packet')
        reply = parse(reply['reply']) if isinstance(reply['reply'],str) else reply['reply']
    require(isinstance(reply,dict) and set(reply)=={'gains'}, 'Expected only a gains field')
    nums=reply['gains']
    require(isinstance(nums,list) and len(nums)==5 and
            all(type(g) in (int,float) and 0<=g<=CAP for g in nums), 'Invalid gain vector')
    return nums


def score(root,case=None):
    """Operator-only score. Keep the target plates, holdout and results outside worker packets."""
    from .imaging import measurements,rgb,region
    spec=read(SPEC)
    results={}
    for name,_ in cases(spec,case):
        d=root/name
        verify(d,read(d/'prepared.json')['hashes'])
        source=d/'set/studio.blend';target=d/'target'
        image=rgb(target/'view-0.png');control=rgb(target/'view-1.png')
        mask=region(d/'set/matte-0.png',image.shape);cm=region(d/'set/matte-1.png',control.shape)
        repeat=measurements(rgb(target/'repeat.png'),image,mask)['mae']
        summary=dict(repeat_noise=repeat,arms={})
        for arm in 'ABC':
            packet=d/'packets'/arm
            reply=packet/'answer.json'
            if not reply.is_file():
                summary['arms'][arm]=dict(status='missing');continue
            try:
                gains=read_gains(packet/'request.json',reply)
                require(digest(packet/'input.png')==read(packet/'request.json')['image_sha256'],'Edited worker board')
            except (ValueError,KeyError,TypeError) as e:
                summary['arms'][arm]=dict(status='invalid',reason=str(e));continue
            lock=stamp([digest(source),digest(reply),digest(packet/'request.json'),digest(SPEC),
                        digest(Path(__file__)),digest(ROOT/'adapters/plates.py'),digest(ROOT/'adapters/native.py')])
            out=d/'scored'/arm/lock[:16]
            if (out/'score.json').is_file():
                result=read(out/'score.json')
                require(result['lock']==lock,'Stale score')
                verify(out,result['hashes'])
            else:
                t=time.monotonic()
                build(out,dict(source=str(source),lights=[l[0] for l in spec['lights']],
                     cameras=['Hero','Control'],width=spec['width'],samples=spec['samples'],gains=gains,
                     save=True),'plates')
                from .relight import decision
                hit=measurements(rgb(out/'view-0.png'),image,mask)
                hold=measurements(rgb(out/'view-1.png'),control,cm)
                result=dict(status='rendered',lock=lock,answer=digest(reply),gains=gains,seconds=time.monotonic()-t,
                            hero=hit,holdout=hold,hashes=hashes(out,[p.name for p in out.iterdir() if p.is_file()]))
                write(out/'score.json',result)
            summary['arms'][arm]=result|dict(folder=out.relative_to(d).as_posix())
        baseline=summary['arms'].get('A',{})
        for arm in 'BC':
            row=summary['arms'][arm]
            if row['status']=='rendered' and baseline.get('status')=='rendered':
                delta=baseline['hero']['mae']-row['hero']['mae']
                baseline_clip=baseline['hero']['clip']
                row['direction_vs_a']='loss' if delta<=-.005 or row['hero']['clip']>baseline_clip+.001 else 'win' if delta>=.005 else 'tie'
        write(d/'study-score.json',summary)
        results[name]=summary
    return dict(cases=results,visual_review='pending',note='Hero governs comparisons; holdout is separate. Missing/invalid replies are not wins.')


def judge(root,worker=None,case=None):
    """Create a blind board; label mapping stays in a separate operator-only record."""
    from .base import path
    from .imaging import board
    from PIL import Image
    import random
    spec=read(SPEC)
    result={}
    for i,(name,item) in enumerate(spec['cases'].items()):
        if case is not None and name!=case:continue
        d=root/name
        summary=read(d/'study-score.json')
        rows=[(arm,row) for arm,row in sorted(summary['arms'].items()) if row['status']=='rendered']
        require(len(rows)>=2,'Need at least two scored arms: '+name)
        random.Random(spec['seed']+i).shuffle(rows)
        names=[chr(88+j) for j in range(len(rows))]
        blind=d/'blind-review.png'
        paths=[path(d,row['folder']) for _,row in rows]
        for folder,(_,row) in zip(paths,rows,strict=True):verify(folder,row['hashes'])
        board([d/'target/view-0.png',*[folder/'view-0.png' for folder in paths]],
              ['Reference',*names],blind,len(paths)+1,(440,294))
        write(d/'blind-key.json',dict(board=digest(blind),labels=dict(zip(names,[arm for arm,_ in rows],strict=True))))
        row=dict(board=blind.name,labels=names,review='awaiting independent visual judge')
        if worker:
            with Image.open(blind) as im:
                row['unverified_opinion']=worker.ask(item['brief']+' Review the labeled options for fidelity, and report the preferred label plus visible reasons as JSON.',
                                                     image_uri(im),seed=spec['seed']+i,max_tokens=256)
        result[name]=row
    return result


