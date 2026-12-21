"""Profile and optical response fitting on registered transparent turntable images."""
from pathlib import Path
import time
import numpy as np
from PIL import Image, ImageFilter
from .base import ROOT, require, stamp, digest, read, write, root_dir, path, verify, hashes, blender, invoke
from .native import build
from .imaging import board

def plate(f,width):
    with Image.open(f) as im:
        require(im.format=='PNG' and im.size==(width,width) and 'A' in im.getbands(),
                'Expected a square registered RGBA PNG at request width')
        raw=np.array(im.convert('RGBA'))
    mask=raw[:,:,3]>=128
    require(.02<mask.mean()<.88 and not (mask[[0,-1]].any() or mask[:,[0,-1]].any()),
            'Subject absent, clipped or too small')
    return mask,raw[:,:,:3].astype(float)/255

def compare(image,ref):
    mask,rgb=image
    truth,target=ref
    inside=mask&truth
    core=np.asarray(Image.fromarray(inside.astype('uint8')*255).filter(ImageFilter.MinFilter(5)))>0
    require(core.sum()>100,'Insufficient aligned interior. Verify masks and camera calibration')
    weights=np.array([.2126,.7152,.0722])
    y=rgb@weights
    t=target@weights
    residual=np.abs(rgb-target)[core].mean()
    gradients=[]
    for axis in (0,1):
        valid=np.diff(core.astype(int),axis=axis)==0
        valid &= np.take(core,range(1,len(core)),axis=axis)
        gradients.append(np.abs(np.diff(y,axis=axis)-np.diff(t,axis=axis))[valid].mean())
    contrast=np.mean(gradients)
    high=lambda x:float(np.mean(np.maximum(x[core]-np.percentile(t[core],90),0)))
    gloss=high(y)-high(t)
    return dict(iou=float(inside.sum()/(mask|truth).sum()),rgb_mae=float(residual),
                contrast_error=float(contrast),bright_tail_delta=gloss,
                optical=float(residual+.5*contrast+abs(gloss)),clip=float((y[core]>.995).mean()))

def edges(mask):
    return np.argmax(mask,axis=1), mask.shape[1]-np.argmax(mask[:,::-1],axis=1)

def profile(images,refs,info,knots):
    """Solve two horizontal translations by calibrated least squares at each height.
    Radial scale is pooled across cameras. Preserve unobserved and protected rows."""
    lo,hi=info['local_z']
    updated=np.array(knots,dtype=float)
    directions=np.array([cam['right'] for cam in info['views']])
    require(np.linalg.cond(directions)<6,'Add an independent side view at least 20 degrees away')
    observed=[]
    for cam,(mask,_),(ref,_) in zip(info['views'],images,refs,strict=True):
        l,r=edges(mask)
        a,b=edges(ref)
        px=cam['px_per_m']
        z=((cam['origin_y_px']-np.arange(len(mask))-.5)/px-lo)/(hi-lo)
        valid=mask.any(axis=1)&ref.any(axis=1)&(r-l>15)&(b-a>15)
        observed.append((z,valid,(b-a)/np.maximum(1,r-l),(a+b-l-r)*.5/px))
    bands=[]
    for i,(t,scale,dx,dy) in enumerate(knots[1:-1],1):
        widths=[]; offsets=[]
        for z,valid,ratio,center in observed:
            select=(abs(z-t)<=.044)&valid
            if select.sum()<3:break
            widths.append(float(np.median(ratio[select])))
            offsets.append(float(np.median(center[select])))
        if len(widths)!=len(observed):continue
        move=np.linalg.lstsq(directions,offsets,rcond=None)[0]
        disagreement=np.ptp(widths)
        if disagreement>.14:continue
        gain=np.clip(np.median(widths),.89,1.11)
        updated[i,1]=np.clip(scale*gain,.82,1.18)
        updated[i,2:]=np.clip(np.array([dx,dy])+move,-.06*(hi-lo),.06*(hi-lo))
        bands.append(dict(height_fraction=t,width_ratios=widths,shift_m=move.tolist(),
                          confidence='moderate' if disagreement<.045 else 'low'))
    require(bands,'No coherent visible profile. Check registration or use native sculpting')
    smooth=updated.copy()
    smooth[1:-1,1:]=.70*updated[1:-1,1:]+.15*(updated[:-2,1:]+updated[2:,1:])
    return smooth.tolist(),bands

def accept(previous,trial,kind):
    require(len(previous)==len(trial)>0,'Incomplete paired views')
    if any(t['clip']>p['clip']+.003 or t['iou']<p['iou']-.001 or t['optical']>p['optical']+.003
           for p,t in zip(previous,trial)):
        return False,'protected view, clipping or optical regression'
    if kind=='profile':
        ok=np.mean([t['iou']-p['iou'] for p,t in zip(previous,trial)])>.001
    else:
        ok=np.mean([p['optical']-t['optical'] for p,t in zip(previous,trial)])>.0004
    return bool(ok),'measurable paired improvement' if ok else 'below minimum change'

def validate(spec):
    from .contracts import validate as contract
    contract('Fit',spec)
    for k in ['width','samples','profile_steps','roughness_steps','frequency_steps']:
        require(type(spec.get(k,0))==int,'Integer required for '+k)
    cams=spec['cameras']
    region=spec.get('region',[.05,.95])
    require(isinstance(region,list) and len(region)==2 and all(type(x) in (int,float) for x in region)
            and 0<=region[0]<region[1]<=1 and region[1]-region[0]>=.33,'Invalid vertical edit region')
    controls=spec.get('controls',{})
    require(isinstance(controls,dict) and len(controls)<=2 and not set(controls)&set(cams),'Invalid control cameras')
    if 'references' in spec:
        require(isinstance(spec['references'],list) and len(spec['references'])==len(cams),'One target per camera')
        require(all(isinstance(v,str) and v for v in [*spec['references'],*controls,*controls.values()]),'Invalid reference')
    else:require(not controls and not any(spec.get(k,0) for k in spec if k.endswith('_steps')),'Missing references')
    names=[*spec.get('references',[]),*controls.values()]
    require(len(set(names))==len(names),'Use a unique reference per view')
    for name in [spec['source'],*names]:
        from pathlib import PureWindowsPath
        require(not PureWindowsPath(name).drive and not name.startswith('/') and '\\' not in name
                and '..' not in Path(name).parts and ':' not in name,'Request paths must be local relative files')
    return spec

def run(request,out):
    request=root_dir(request)
    spec=validate(read(request))
    src=path(request.parent,spec['source'])
    require(src.suffix.lower()=='.blend' and src.is_file(),'Use a native Blender source under the request folder')
    out=root_dir(out)
    refs=[path(request.parent,k) for k in spec.get('references',[])]
    controls=spec.get('controls',{})
    held=[path(request.parent,k) for k in controls.values()]
    files=[src,request,Path(__file__),ROOT/'adapters/fit.py',ROOT/'adapters/native.py',*refs,*held]
    version=invoke([blender(),'--version'],15)
    def fingerprint():return stamp([version,str(request),[digest(f) for f in files]])
    lock=fingerprint()
    width=spec['width']
    truth=[plate(p,width) for p in refs]
    journal=path(out,'fit-state.json')
    if journal.exists():
        state=read(journal)
        require(state['lock']==lock,'Stale input, Blender or adapter. Keep existing evidence and choose new output')
        for item in state['rows']+state['checks']:verify(path(out,item['folder']),item['hashes'])
    else:
        out.mkdir(parents=True,exist_ok=False)
        state=dict(lock=lock,rows=[],checks=[],best=0,issued=0)
        write(journal,state)
    rows=state['rows']
    def frames(row):
        return [plate(path(out,row['folder'])/f'view-{i}.png',width) for i in range(len(row['metrics']))]
    def attempt(kind,params,evidence=None,control=False):
        cams=list(controls) if control else spec['cameras']
        targets=[plate(p,width) for p in held] if control else truth
        index=state['issued']
        require(index<18,'Attempt budget exhausted. Diagnose interrupted runs')
        state['issued']+=1
        write(journal,state)
        begin=time.monotonic()
        name=f'trial-{index:02d}'
        folder=path(out,name)
        job=dict(source=str(src),object=spec['object'],cameras=cams,width=width,samples=spec['samples'],
                 save=not control and kind!='baseline',**params)
        try:
            build(folder,job,'fit')
            info=read(folder/'fit.json')
            require(lock==fingerprint(),'Input changed while rendering')
            views=[folder/f'view-{i}.png' for i in range(len(cams))]
            images=[plate(p,width) for p in views]
            metrics=[compare(x,y) for x,y in zip(images,targets,strict=True)] if targets else []
            good,why=(True,'source') if not rows else ((False,'evaluation only') if control else
                      accept(rows[state['best']]['metrics'],metrics,kind))
            artifacts=['job.json','fit.json','render.log',*[p.name for p in views]]
            if job['save']:artifacts.append('candidate.blend')
            row=dict(folder=name,kind=kind,params=params,metrics=metrics,decision=why,accepted=good,
                     evidence=evidence,seconds=round(time.monotonic()-begin,3),hashes=hashes(folder,artifacts))
            if good:state['best']=len(rows)
            (state['checks'] if control else rows).append(row)
            write(journal,state)
            return row
        except Exception as exc:
            state.setdefault('interruptions',[]).append(dict(folder=name,reason=str(exc)[:600]))
            write(journal,state)
            raise
    low,high=spec.get('region',[.05,.95])
    if not rows:attempt('baseline',dict(knots=[[float(t),1,0,0] for t in np.linspace(low,high,10)],roughness=0,frequency=1))
    for j in range(len([r for r in rows if r['kind']=='profile']),spec.get('profile_steps',0)):
        best=rows[state['best']]
        if rows[-1]['kind'] not in ('baseline','profile') or not rows[-1]['accepted'] or min(t['iou'] for t in best['metrics'])>.997:break
        info=read(path(out,best['folder'])/'fit.json')
        knots,bands=profile(frames(best),truth,info,best['params']['knots'])
        attempt('profile',dict(best['params'],knots=knots),bands)
    for key,step in [('roughness',.14),('frequency',.32)]:
        for j in range(sum(r['kind']==key for r in rows),spec.get(key+'_steps',0)):
            best=rows[state['best']]
            if max(v['optical'] for v in best['metrics'])<.0004:break
            last=[r for r in rows if r['kind']==key]
            center=last[-1]['evidence']['center'] if j%2 else best['params'][key]
            delta=step*(-1 if j%2 else 1)/(1+j//2)
            value=center+delta
            if key=='roughness':
                bounds=read(path(out,rows[0]['folder'])/'fit.json')['surface']['roughness']
                value=float(np.clip(value,-min(bounds),1-max(bounds)))
            attempt(key,{**best['params'],key:value},dict(center=center,delta=delta,
                    inference='test optical mismatch under locked illumination',confidence='low',
                    risk='light, geometry or color can mimic a material mismatch'))
    best=rows[state['best']]
    if held:
        for row in [rows[0],best][len(state['checks']):]:
            attempt('held',row['params'],control=True)
    if refs:
        board([p for i,ref in enumerate(refs) for p in (ref,out/rows[0]['folder']/f'view-{i}.png',out/best['folder']/f'view-{i}.png')],
              [v for c in spec['cameras'] for v in [c+' target','Source','Selected']],out/'comparison.png',3,(width,width))
    regression=None
    if held:
        base,other=[row['metrics'] for row in state['checks']]
        regression=any(y['iou']<x['iou']-.002 or y['optical']>x['optical']+.003 for x,y in zip(base,other))
    selected=out/best['folder']/'candidate.blend' if state['best'] and not regression else src
    result=dict(object=spec['object'],source=str(src),selected=str(selected),best_trial=best['folder'],
                locked=lock,attempts=state['issued'],before=rows[0]['metrics'],after=best['metrics'],
                control_regression=regression,control_metrics=[r['metrics'] for r in state['checks']],
                status='reverted' if regression else 'review required' if refs else 'capture only',
                risk='Isolated previews omit neighbors and bounce. Check full scene, surface intersections and other views.',
                visual='unverified')
    write(out/'report.json',result)
    return result

def plan(request):
    """Read-only cost and suitability check. No filesystem or renderer access."""
    spec=validate(request)
    stages=[k for k in ('profile','roughness','frequency') if spec.get(k+'_steps')]
    views=len(spec['cameras'])
    captures=views*(1+sum(spec[k+'_steps'] for k in stages))+2*len(spec.get('controls',{}))
    return dict(operator='fit',subject=spec['object'],stages=stages,maximum_renders=captures,
        maximum_pixel_samples=captures*spec['width']**2*spec['samples'],
        prerequisites=['single-user closed static metre mesh, transforms applied, no prior shape keys',
                       'one Principled surface, orthographic level views, transparent registered targets',
                       'prefer horizontal camera axes separated by 90 degrees for profile edits'],
        warnings=[] if spec.get('controls') else ['No withheld camera. Treat changes as exploratory.'],
        rollback='Keep the original file. Inspect the selected path and control_regression in report.json.',
        next='studio3d fit --request REQUEST.json --out NEW_FOLDER')
