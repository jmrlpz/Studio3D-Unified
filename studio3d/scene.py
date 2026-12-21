"""Public scene workflow. Choose one light change using only the hero preview."""
import time
import shutil
from types import SimpleNamespace
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from .base import ROOT,blender,digest,invoke,read,require,root_dir,write
from .interior import plan
from . import continuity


def inspect(path,frame):
    with Image.open(path) as im:
        rgb=np.asarray(im.convert('RGB'),dtype=float)/255
    h,w=rgb.shape[:2]
    luma=rgb@np.array([.2126,.7152,.0722])
    samples=frame['samples']
    require(samples,'Focal object invisible. Raise view or move obstruction.')
    values=np.array([luma[min(int(y*h),h-1),min(int(x*w),w-1)] for x,y in samples])
    x,y,u,v=frame['roi']
    inset=luma[max(0,int(y*h)):int(v*h),max(0,int(x*w)):int(u*w)]
    gradient=float(np.mean(abs(np.diff(inset,axis=1)))) if inset.shape[1]>1 else 0.
    return dict(across_detail=gradient,median=float(np.median(values)),shadow=float(np.mean(values<.12)),
                range90=float(np.ptp(np.percentile(values,[5,95]))),
                clipping=float((rgb.max(axis=2)>.99).mean()),scene=float(np.median(luma)),
                peak=float(np.percentile(values,98)),visible=len(samples),margin=frame['margin'])


def spill(before,after,frame):
    with Image.open(before) as a, Image.open(after) as b:
        delta=np.abs(np.asarray(a.convert('RGB'),float)-np.asarray(b.convert('RGB'),float)).mean(2)/255
    h,w=delta.shape
    x,y,u,v=frame['roi']
    ring=np.ones_like(delta,dtype=bool)
    ring[max(0,int(y*h)-3):int(v*h)+3,max(0,int(x*w)-3):int(u*w)+3]=False
    samples=delta[ring]
    entities={name:float(np.mean([delta[int(b*h),int(a*w)] for a,b in pts]))
              for name,pts in frame.get('guards',{}).items() if len(pts)>=3}
    return dict(mean=float(samples.mean()) if samples.size else 0.,
                p95=float(np.percentile(samples,95)) if samples.size else 0.,entities=entities)


def protect(diff):
    return (diff['mean']>.012 or diff['p95']>.04 or max(diff['entities'].values(),default=0)>.038)


def lighting(base,nominal,span,watts):
    # With detail already above the shadow floor, a dark pigment needs only a
    # modest lift. Bound the power by inverse-square scaling with the rig size.
    selective=base['scene']>nominal and base['shadow']<.20 and base['median']<nominal-.04
    target=min(nominal,base['median']+.068) if selective else nominal
    delta=target-base['median']
    if abs(delta)<=.04:
        return target,{}
    if selective:
        return target,dict(strip=span**2*.22,strip_bright=span**2*5.)
    gentle=min(22,max(.2,watts+delta*37))
    return target,dict(soft=gentle,strong=min(110,gentle*6) if delta>0 else .05)


def assess(q,base,target):
    reasons=[]
    if q['clipping']>base['clipping']+.008:
        reasons.append('Clipped highlights')
    if q['scene']>max(base['scene']+.02,target+.075):
        reasons.append('Lost mood contrast')
    if q['peak']>.96 and q['peak']>base['peak']+.02:
        reasons.append('Focal glare')
    if q['range90']<base['range90']*.62:
        reasons.append('Flattened subject')
    if q['visible']!=base['visible'] or q['margin']<0:
        reasons.append('Lost framing')
    loss=abs(q['median']-target)+.06*q['shadow']+max(0,q['scene']-target)*.4
    return dict(loss=loss,reasons=reasons)


def board(out):
    with Image.open(out/'initial-hero.png') as im:
        w,h=im.size
    sheet=Image.new('RGB',(2*w,2*(h+50)),'#10191d')
    pen=ImageDraw.Draw(sheet)
    for j,which in enumerate(('hero','alternate')):
        for i,key in enumerate(('initial','scene')):
            x,y=i*w,j*(h+50)
            title=('Initial' if not i else 'Selected')+'  /  '+('main camera' if not j else 'withheld angle')
            pen.text((x+16,y+12),title,font=ImageFont.load_default(size=22),fill='#f5dfbd')
            sheet.paste(Image.open(out/f'{key}-{which}.png'),(x,y+50))
    sheet.save(out/'comparison.png')


def run(a):
    start=time.perf_counter()
    src,out=root_dir(a.brief),root_dir(a.out)
    require(src.is_file() and src.stat().st_size<16384,'Supply a local UTF-8 brief under 16 KiB')
    raw=src.read_text(encoding='utf-8-sig')
    doc=plan(raw)
    require(0<=a.variation<=1 and 1<=a.grain_mm<=12,'Use variation 0..1 and grain spacing 1..12 mm')
    doc['craft']=dict(condition=a.condition,variation=a.variation,grain_mm=a.grain_mm)
    doc.update(quick=a.quick,frames=6 if a.quick else 10)
    if a.dry_run:
        return dict(plan=doc,max_renders=doc['frames']+(5 if a.no_correct else 7),writes=0)
    require(not out.exists(),'Choose a new output folder')
    out.mkdir(parents=True)
    (out/'brief.txt').write_text(raw,encoding='utf8')
    write(out/'plan.json',doc)
    report=dict(status='hold',focus=doc['focus'],adopted=[],unresolved=[],brief_sha256=digest(src),
                repeat=['studio3d','scene','--brief',str(src),'--out','NEW']+(['--no-correct'] if a.no_correct else [])+(['--quick'] if a.quick else []))
    report['repeat']+=['--condition',a.condition,'--variation',str(a.variation),'--grain-mm',str(a.grain_mm)]
    def native(mode):
        log=invoke([blender(),'-b','--factory-startup','--disable-autoexec','-t','6','--python-exit-code','1',
                    '-P',ROOT/'adapters/interior_native.py','--',out,mode],420)
        (out/(mode+'.log')).write_text(log,encoding='utf8')
    try:
        native('build')
        view=read(out/'composition.json')['chosen']
        target=dict(dusk=.29,morning=.47,overcast=.405)[doc['mood']]
        watts=1.1 if doc['mood']=='dusk' else 5
        base=inspect(out/'base.png',view)
        focal=next(item for item in doc['items'] if item['name']==doc['focus'])
        report['nominal']=target
        target,trials=lighting(base,target,max(.09,*focal['size']),watts)
        delta=target-base['median']
        report['findings']=[dict(object=doc['focus'],box_normalized_xyxy=view['roi'],
            issue='dark focal area' if delta>.04 else 'bright focal area' if delta<-.04 else 'within tone band',
            median=base['median'],target=target,causes=['indirect light','surface albedo','occlusion'],
            confidence='Visible camera rays only. Display luma does not identify reflectance.')]
        powers={'base':watts}
        if trials and not a.no_correct:
            write(out/'lights.json',trials)
            powers.update(trials)
            native('try')
        history={}
        for k,v in powers.items():
            q=inspect(out/(k+'.png'),view)
            history[k]=dict(watts=v,metrics=q,**assess(q,base,target))
            if k.startswith('strip'):
                entry=history[k]
                entry['spill']=spill(out/'base.png',out/(k+'.png'),view)
                if protect(entry['spill']):
                    entry['reasons'].append('Protected area spill')
                if q['across_detail']<base['across_detail']*.9:
                    entry['reasons'].append('Lost lateral detail')
                if q['median']>target+.075:
                    entry['reasons'].append('Lost dark pigment')
        best='base'
        for k,r in history.items():
            if not r['reasons'] and r['loss']+.015<history[best]['loss']:
                best=k
        local=best.startswith('strip')
        write(out/'selection.json',dict(chosen=best,watts=watts if local else powers[best],
              strip=powers[best] if local else 0,history=history,target=target))
        report['selection']=best
        report['camera_deg']=view['angle']
        report['rejected']={k:v['reasons'] or ['No better safe score'] for k,v in history.items() if k!=best}
        report['findings'][0]['test']='Compare locked camera with a bounded light bracket'
        report['findings'][0]['rank']=1
        report['findings'][0]['observed_response']=history[best]['metrics']['median']-base['median']
        report['findings'][0]['remaining']=abs(history[best]['metrics']['median']-target)>.08
        if best!='base':
            report['adopted'].append(dict(operation='Gridded strip watts' if local else 'Bounce watts',before=0 if local else watts,after=powers[best]))
        native('deliver')
        audit=read(out/'reopened.json')
        report['objects']=audit['objects']
        report['matched']={}
        for which in ('hero','alternate'):
            scores=[]
            for key in ('initial','scene'):
                name=key+'-'+which
                scores.append(inspect(out/(name+'.png'),read(out/(name+'.json'))))
            report['matched'][which]=scores
            gate=assess(scores[1],scores[0],target)
            issues=gate['reasons']
            if local:
                change=spill(out/f'initial-{which}.png',out/f'scene-{which}.png',read(out/f'initial-{which}.json'))
                report.setdefault('protected',{})[which]=change
                if protect(change):
                    issues.append('Protected area spill')
                if scores[1]['median']>target+.085:
                    issues.append('Glaze washed out')
            if gate['loss']>assess(scores[0],scores[0],target)['loss']+.015:
                issues.append('Tone regression')
            report['unresolved'].extend([which+' '+reason for reason in issues])
        board(out)
        invoke(['ffmpeg','-v','error','-framerate','12','-start_number','1','-i',out/'move-%d.png',
                '-pix_fmt','yuv420p','-crf','15',out/'move.mp4'])
        motion=continuity.run(SimpleNamespace(clip=out/'move.mp4',out=out/'motion',basic=True,dry_run=False))
        path=read(out/'path.json')
        report['motion']=dict(frames=motion['frames'],peak=motion['peak'],min_margin=min(x['margin'] for x in path),
                              min_visible=min(x['visible'] for x in path),coordinates=motion['coordinates'])
        if motion['peak']['impulse']>.08 or report['motion']['min_margin']<0 or report['motion']['min_visible']<3:
            report['unresolved'].append('Check motion/events.png and neighboring frames for occlusion or flash')
        chosen='initial' if report['unresolved'] else 'scene'
        shutil.copyfile(out/(chosen+'.blend'),out/'selected.blend')
        require(digest(out/'selected.blend')==digest(out/(chosen+'.blend')),'Selection copy failed')
        report['restoration']=dict(source_sha256=digest(out/'initial.blend'),selected_sha256=digest(out/'selected.blend'),
            rollback=chosen=='initial')
        if chosen=='initial':
            report['adopted']=[]
        report.update(status='review' if chosen=='scene' else 'fallback',
                      next='Review comparison.png and move.mp4. Keep initial.blend to undo.' if chosen=='scene'
                      else 'Source retained. Candidate previews failed verification. Change viewpoint or placement.')
    except Exception as exc:
        report.update(status='hold',next=str(exc)[-1150:])
    report['seconds']=time.perf_counter()-start
    report['renders']=sum(len(read(p)) for p in out.glob('*-times.json'))
    write(out/'report.json',report)
    brief={k:v for k,v in report.items() if k!='matched'}
    return brief if report['status']=='review' else (1,brief)
