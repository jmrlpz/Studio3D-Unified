"""Finish.v1: local registration, bounded search, witness veto and copy-on-write."""
import shutil
import time

import numpy as np
from PIL import Image

from .base import ROOT, blender, digest, invoke, path, read, require, root_dir, write, verify
from .glints import compare, gate, observe, plate, region, timeline


def proposals(controls, rough, metal, rgb):
    # Mixed coatings are alternatives, not an identification of the substrate.
    if controls:
        return [dict(id=f'custom{i}',**c) for i,c in enumerate(controls)]
    options=[(0.,.16),(0.,.38),(0.,.72),(.95,.15),(.95,.32),(.95,.55)]
    return [dict(id=f'swatch{i}',metal=m,rough=r,rgb=rgb) for i,(m,r) in enumerate(options)
            if abs(m-metal)+abs(r-rough)>.005]


def validate(doc):
    require(isinstance(doc,dict) and set(doc)<=set('schema source object train hold slot mask fps controls solver'.split())
            and doc.get('schema','Finish.v1')=='Finish.v1','Expected Finish.v1')
    native='source' in doc
    require(isinstance(doc.get('object'),str) and 0<len(doc['object'])<=100,'Name the observation or editable mesh')
    require(type(doc.get('slot',0)) is int and 0<=doc.get('slot',0)<64,'Use a zero-based material slot')
    require(type(doc.get('mask',False)) is bool,'mask is a boolean')
    require(type(doc.get('fps',1)) in (int,float) and .01<=doc.get('fps',1)<=1000,'Check acquisition fps')
    t,h=doc.get('train'),doc.get('hold',[])
    require(isinstance(t,list) and isinstance(h,list) and
            ((native and 2<=len(t)<=6 and 2<=len(h)<=12) or
             (not native and 1<=len(t)<=48 and not h)), 'Use 2..6 train and 2..12 held frames for edits or 1..48 observations')
    require(all(type(i) is int and 0<=i<=100000 for i in t+h) and len(set(t+h))==len(t+h)
            and t==sorted(t) and h==sorted(h),'Use disjoint ordered integer frame lists')
    controls=doc.get('controls',[])
    require(isinstance(controls,list) and len(controls)<=6,'Supply at most six controls')
    require(doc.get('solver','sweep')=='sweep' or (native and doc.get('solver')=='local' and not controls),
            'Use local only with a registered scene and without controls')
    for c in controls:
        require(isinstance(c,dict) and set(c)=={'rgb','rough','metal'} and isinstance(c['rgb'],list)
                and len(c['rgb'])==3 and all(type(v) in (float,int) and 0<=v<=1 for v in
                [*c['rgb'],c['rough'],c['metal']]),'Control requires linear rgb, rough, metal in [0,1]')
    return native


def local_trials(initial,frames,reference,pixels,batch,scores,training):
    """Two bounded forward-difference steps. Freeze metal after the first."""
    current=dict(id='base',**initial)
    trials=[]
    evidence=[]
    def evaluate(name,group):
        batch(name,None,group,frames)
        for c in group:
            training[c['id']]=scores(c['id'],frames)
        trials.extend(group)

    def loss(c):
        return np.mean([r['score'] for r in training[c['id']]])

    for turn,indices in enumerate(((0,1,2,3,4),(0,1,2,4))):
        x=np.array([*current['rgb'],current['metal'],current['rough']],float)
        def trial(key,v):
            return dict(id=f'local{turn}_{key}',rgb=v[:3].tolist(),metal=float(v[3]),rough=float(v[4]))
        probes=[]
        steps=[]
        for j in indices:
            step=(.045 if not turn else .016)*(1 if x[j]<.75 else -1)
            shifted=x.copy()
            shifted[j]+=step
            probes.append(trial(j,shifted))
            steps.append(step)
        evaluate(f'probe{turn}',probes)
        matrices,errors=[],[]
        for i in frames:
            ref,_,m=reference(i)
            # Deterministic interior samples bound memory at large plate sizes.
            ids=np.flatnonzero(m)
            ids=ids[::max(1,int(np.ceil(len(ids)/16000)))]
            def sample(key):
                return pixels(key,i)[0].reshape(-1,3)[ids].ravel()
            y=sample(current['id'])
            target=ref.reshape(-1,3)[ids].ravel()
            w=np.sqrt(np.clip((1-np.maximum(target,y))/.07,.12,1))
            matrices.append(np.column_stack([(sample(c['id'])-y)/h for c,h in zip(probes,steps)])*w[:,None])
            errors.append((target-y)*w)
        J=np.vstack(matrices)
        delta,_,rank,_=np.linalg.lstsq(J,np.concatenate(errors),rcond=.002)
        v=x.copy()
        v[list(indices)]+=np.clip(delta,-.28,.28)
        proposal=trial('step',np.clip(v,0,1))
        evaluate(f'step{turn}',[proposal])
        current=min([current,*probes,proposal],key=loss)
        evidence.append(dict(rank=int(rank),dimensions=len(indices),leader=current['id'],score=float(loss(current))))
        if loss(current)<.5/255:
            break
    return trials,evidence



def run(a):
    started=time.perf_counter()
    request=root_dir(a.request)
    folder=request.parent
    out=root_dir(a.out)
    require(a.reuse or not out.exists(),'Choose a fresh evidence directory or --reuse')
    doc=read(request)
    native=validate(doc)
    frames,held=doc['train'],doc.get('hold',[])
    files=[request]
    for i in frames+held:
        files.append(path(folder,f'{i}.png'))
        if doc.get('mask'):
            files.append(path(folder,f'mask-{i}.png'))
    if native:
        require(isinstance(doc['source'],str),'Supply the relative path to a trusted .blend')
        source=path(folder,doc['source'])
        require(source.suffix.lower()=='.blend','Use a trusted local Blender project')
        files.append(source)
    require(all(p.is_file() and p.stat().st_size<=(512 if p.suffix.lower()=='.blend' else 16)*1024**2
                for p in files),'Check numbered PNGs, masks and project. Limit 16 MiB per plate and 512 MiB per scene.')
    report=dict(schema='FinishReport.v1',object=doc['object'],adopted=False,visual_review='pending',
                operation='fit' if native else 'diagnose',renderer=shutil.which(blender()),
                max_renders=((1+(len(doc.get('controls',[])) or 11))*len(frames)+2*len(held)+1) if native else 0,
                coordinates='screen px from upper left, x right y down. Display RGB 0..1',
                assumptions='Matched camera, animation, light, frame numbering, response and intended finish. No BRDF identification.')
    def fingerprints():
        return {p.relative_to(folder).as_posix():digest(p) for p in files}
    report['implementation']={key:digest(ROOT/key) for key in
            ['studio3d/finish.py','studio3d/glints.py','studio3d/outline.py','adapters/finish_native.py']}
    if a.reuse:
        receipt=read(path(out,'report.json'))
        require(receipt.get('schema')==report['schema'] and receipt.get('implementation')==report['implementation']
                and receipt.get('inputs')==fingerprints(),'Changed inputs or operator. Choose a new output.')
        require(receipt.get('status') in ('verified','rejected','diagnostic') and receipt.get('hashes'),
                'Incomplete evidence. Inspect the hold and start in a new directory.')
        verify(out,receipt['hashes'])
        if native:
            chosen=out/'selected.blend'
            expected=out/'trial.blend' if receipt['adopted'] else source
            require(digest(chosen)==digest(expected),'Selection mismatch')
        result=dict(status=receipt['status'],adopted=receipt['adopted'],cached=True,writes=0,
                    draws=0,report=str(out/'report.json'),next=receipt['next'])
        return (1,result) if result['status']=='rejected' else result
    if a.dry_run:
        return report|dict(writes=0,status='plan')
    out.mkdir(parents=True)
    report['inputs']=fingerprints()
    require(read(request)==doc,'Changed request')
    def reference(i):
        rgb,alpha=plate(folder/f'{i}.png')
        if not native and not doc.get('mask') and alpha.all():
            from .outline import segment
            require(max(alpha.shape)<=960,'Resize to 960 px or provide a registered mask')
            alpha,stats=segment(rgb*255.)
            report.setdefault('inferred_masks',{})[str(i)]=stats
            Image.fromarray(alpha).save(out/f'mask-{i}.png')
        return rgb,alpha,region(alpha,folder/f'mask-{i}.png' if doc.get('mask') else None)
    def batch(name,p,trials,indices,save=False):
        require(fingerprints()==report['inputs'],'Source changed')
        config=dict(source=str(p or source),slot=doc.get('slot',0),object=doc['object'],trials=trials,
                    frames=indices,save=save,receipt=name+'.json')
        write(out/(name+'-job.json'),config)
        t=time.perf_counter()
        log=invoke([blender(),'-b','--factory-startup','--disable-autoexec','-t','4','--python-exit-code','1',
                    '-P',ROOT/'adapters'/'finish_native.py','--',out,name+'-job.json'],300)
        (out/(name+'.log')).write_text(log,encoding='utf8')
        rec=read(out/(name+'.json'))
        report.setdefault('costs',{})[name]=dict(seconds=time.perf_counter()-t,renders=len(rec['timings']),
                                                  render_seconds=sum(rec['timings'].values()))
        return rec
    def pixels(key,i):
        return plate(out/f'{key}-{i}.png')
    def scores(key,indices):
        results=[]
        for i in indices:
            ref,alpha,m=reference(i)
            image,support=pixels(key,i)
            require(ref.shape==image.shape and (alpha^support).sum()<=.01*(alpha|support).sum(),
                    'Silhouette mismatch. Register geometry, crop and alpha before fitting.')
            old=pixels('base',i)[0] if key!='base' else None
            results.append(compare(ref,image,m,old)|dict(frame=i))
        return results
    def finish(status,reason):
        report.update(status=status,next=reason,seconds=time.perf_counter()-started)
        report['hashes']={p.name:digest(p) for p in out.iterdir() if p.is_file() and p.name!='report.json'}
        write(out/'report.json',report)
        brief={k:report[k] for k in ('status','object','adopted','operation','next','seconds')}
        brief.update(report=str(out/'report.json'),decision=report.get('decision'))
        return (3,brief) if status=='missing' else (1,brief) if status in ('rejected','hold') else brief
    def restore(reason):
        require(fingerprints()==report['inputs'],'Source changed during verification')
        shutil.copyfile(source,out/'selected.blend')
        require(digest(out/'selected.blend')==report['inputs'][source.relative_to(folder).as_posix()],'Restore mismatch')
        state=batch('rollback',out/'selected.blend',[],[])
        require(state['protected']==initial['protected'] and state['sockets']==initial['sockets'],'Restore readback mismatch')
        return finish('rejected',reason)
    try:
        items=[]
        sheet=Image.new('RGB',(160*min(len(frames),5),160*((len(frames)+4)//5)),'#1a2026')
        for j,i in enumerate(frames):
            rgb,_,m=reference(i)
            if native:
                require(max(m.shape)<=768,'Supply registered previews at most 768 px per side')
            obs=observe(rgb,m)
            items.append(obs|dict(frame=i,seconds=(i-frames[0])/doc['fps'] if 'fps' in doc else None))
            im=Image.fromarray(np.uint8(rgb*255))
            im.thumbnail((160,160))
            sheet.paste(im,(160*(j%5),160*(j//5)))
        sheet.save(out/'observed.png')
        write(out/'observations.json',items)
        report['timeline']=timeline(items)
        report['findings']=[]
        def flag(issue,evidence,action):
            report['findings'].append(dict(region=doc['object'],issue=issue,evidence=evidence,
                action=action,confidence='display only',risk='irreversible channel loss or incorrect normalization'))
        if report['timeline']['clipped_frames']:
            flag('Saturated channel',[frames[j] for j in report['timeline']['clipped_frames']],
                 'Bracket the same view at lower exposure. Preserve light geometry.')
        if any(x['dark']>.25 for x in items):
            flag('Dark response',[x['frame'] for x in items if x['dark']>.25],
                 'Check black point, shadow fill and linear versus display response with a gray patch.')
        if report['timeline']['brightness_range']>.15:
            flag('Frame brightness drift',report['timeline']['brightness_range'],
                 'Compare a stationary neutral patch before attributing changes to material.')
        report['diagnostic_seconds']=time.perf_counter()-started
        if not native or not report['renderer']:
            require(fingerprints()==report['inputs'],'Input changed during observation')
            return finish('diagnostic' if not native else 'missing',
                          'Set STUDIO3D_BLENDER or use a supported host.' if native else
                          report['findings'][0]['action'] if report['findings'] else
                          'Use a registered source, masks and reserved frames for a material trial.')
        base=[dict(id='base')]
        initial=batch('inspect',source,base,frames)
        first=scores('base',frames)
        def finding(r):
            q=int(np.argmax(r['quadrants']))
            return dict(frame=r['frame'],severity=r['score'],region=['NW','NE','SW','SE'][q],
                        error=r['quadrants'][q],evidence='training.json',operator='finish',
                        confidence='registered display difference only',cost_frames=report['max_renders'],
                        alternatives=['light size or position','pigment','camera response','roughness'],
                        expected='Reduce localized display and highlight differences',risk='spill, clipping or baked illumination',
                        verification='held frames, protected regions and native reopen')
        report['ranked']=sorted(map(finding,first),key=lambda x:-x['severity'])
        training={'base':first}
        write(out/'training.json',training)
        if np.mean([v['score'] for v in first])<=2/255:
            return restore('Below display precision margin. Keep baseline.')
        def loss(c):
            return np.mean([v['score'] for v in training[c['id']]])

        if doc.get('solver')=='local':
            trials,report['steps']=local_trials(initial['sockets'],frames,reference,pixels,batch,scores,training)
        else:
            trials=proposals(doc.get('controls'),**initial['sockets'])
            batch('sweep',source,trials,frames)
            for c in trials:
                training[c['id']]=scores(c['id'],frames)
            leader=min(trials,key=loss)
            if not doc.get('controls'):
                # Estimate an effective pigment gain using mid-range paired pixels only.
                gains=[]
                for i in frames:
                    ref,_,mask=reference(i)
                    img,_=pixels(leader['id'],i)
                    use=mask & (ref.max(2)<.97) & (img.max(2)<.97) & (img.mean(2)>.04)
                    if use.sum()>64:
                        gains.append(np.median(((ref[use]+.055)/(img[use]+.055))**2.4,axis=0))
                if gains:
                    rgb=np.clip(np.array(leader['rgb'])*np.clip(np.median(gains,axis=0),.45,2.25),.002,.99).tolist()
                    refine=[leader|dict(id='tint',rgb=rgb),leader|dict(id='lobe',rgb=rgb,
                            rough=leader['rough']+(.085 if leader['rough']<.3 else -.085))]
                    batch('refine',source,refine,frames)
                    trials+=refine
                    for c in refine:
                        training[c['id']]=scores(c['id'],frames)
                    # Interpolate the saturation crossing using training frames only.
                    def bias(name):
                        return np.mean([v['render']['clipped']-v['reference']['clipped'] for v in training[name]])
                    u,v=bias('tint'),bias('lobe')
                    if u*v<0 and abs(u-v)>.025:
                        mix=float(np.clip((u+.01)/(u-v),.1,.95))
                        step=refine[1]['rough']-refine[0]['rough']
                        middle=refine[0]['rough']+mix*step
                        partial=.8*leader['metal']+.1
                        extra=[leader|dict(id='cross',rgb=rgb,rough=middle),
                               leader|dict(id='layer',rgb=rgb,rough=middle,metal=partial),
                               leader|dict(id='guard',rgb=rgb,rough=float(middle-np.sign(u)*.018*np.sign(step*(v-u))),metal=partial)]
                        batch('bracket',source,extra,frames)
                        trials+=extra
                        for c in extra:
                            training[c['id']]=scores(c['id'],frames)
        write(out/'training.json',training)
        def priority(c):
            spill=max(v['render']['clipped']-v['reference']['clipped'] for v in training[c['id']])
            return loss(c)+max(0.,spill-.01)
        ranked=sorted(trials,key=priority)
        report['history']=[dict(proposal=c,**gate(first,training[c['id']])) for c in ranked]
        best=next((x['proposal'] for x in report['history'] if not x['reasons']),None)
        if not best:
            return restore('No safe improvement. Check registration, illumination and linked surface inputs.')
        write(out/'freeze.json',dict(selected=best,train=frames,training_sha256=digest(out/'training.json')))
        batch('witness',source,base,held)
        state=batch('edit',source,[best],held,True)
        require(state['protected']==initial['protected'],'Dependency drift before edit')
        before,after=scores('base',held),scores(best['id'],held)
        write(out/'held.json',dict(before=before,after=after))
        report['decision']=gate(before,after)
        for i in held:
            old,_=pixels('base',i)
            new,_=pixels(best['id'],i)
            ref,_,m=reference(i)
            diff=np.clip(np.abs(ref-new)*3,0,1)
            Image.fromarray(np.uint8(np.hstack((ref,old,new,diff))*255)).save(out/f'comparison-{i}.png')
        if report['decision']['reasons']:
            return restore('Witness veto. Original restored. Acquire independent lighting or inspect protected regions.')
        check=batch('readback',out/'trial.blend',[dict(id='again')],held[:1])
        actual=check['sockets']
        repeat=float(np.abs(pixels('again',held[0])[0]-pixels(best['id'],held[0])[0]).mean())
        report['repeat_mae']=repeat
        if (check['protected']!=initial['protected'] or check['link']!='OBJECT' or repeat>=.003 or
            any(not np.allclose(actual[k],best[k],rtol=0,atol=1e-6) for k in actual)):
            return restore('Reopen mismatch. Retained the source.')
        require(fingerprints()==report['inputs'],'Source changed during fit')
        shutil.copyfile(out/'trial.blend',out/'selected.blend')
        require(digest(out/'selected.blend')==digest(out/'trial.blend'),'Selected file mismatch')
        report.update(adopted=True,selected=best)
        return finish('verified','Review comparison strips and unseen lighting before delivery.')
    except Exception as exc:
        if native and 'initial' in locals() and fingerprints()==report['inputs']:
            try:
                return restore('Fit interrupted, source restored. '+str(exc)[-800:])
            except Exception as rollback:
                return finish('hold','Readback failed. Keep original. '+str(rollback)[-500:])
        return finish('hold',str(exc)[-1200:])
