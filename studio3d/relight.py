"""Calibrate real lights from registered render plates. All candidates are freshly rendered."""
import time
from pathlib import Path
import numpy as np
from .base import ROOT, stamp, write, read, hashes, verify, digest, require, root_dir, path, invoke, blender
from .native import build, quality
from .imaging import rgb, region, board, measurements

CAP = 2.5


def linear(x):
    return np.where(x<=.04045, x/12.92, ((x+.055)/1.055)**2.4)


def bounded(a, b, prior):
    """Coordinate descent on the regularized normal equations, box constrained."""
    gram=a.T@a
    reg=max(1e-9,np.trace(gram)*1e-6)
    rhs=a.T@b+reg*prior
    gram+=reg*np.eye(len(prior))
    x=prior.copy()
    for _ in range(160):
        prev=x.copy()
        for j in range(len(x)):
            x[j]=np.clip(x[j]+(rhs[j]-gram[j]@x)/gram[j,j],0,CAP)
        if np.max(abs(x-prev))<1e-7:
            break
    return x


def propose(folder, target, mask, count, current=None, gains=None, strategy=0):
    """Subtract emission and environment. Reweight by local display sensitivity.
    For a residual step, anchor the prediction at an actual combined render.
    """
    def sample(x):
        require(x.shape==target.shape and mask.shape==x.shape[:2], 'Registration dimensions changed')
        return x[mask][::stride].reshape(-1).astype(float)
    stride=max(1,int(mask.sum()//80000))
    t=sample(target)
    dark=sample(rgb(folder/'dark.png'))
    stack=np.column_stack([sample(rgb(folder/f'light-{j}.png')) for j in range(count)])
    good=(stack.max(axis=1)<.985)&(dark<.98)&(t<.99)
    design=np.maximum(0,linear(stack)-linear(dark[:,None]))
    prior=np.array(gains if gains is not None else [1]*count,float)
    b=linear(t)-linear(dark)
    if current is not None:
        actual=sample(current)
        good &= actual<.992
        b=linear(t)-linear(actual)+design@prior
    good &= design.max(axis=1)>1e-5
    require(good.sum()>=max(16,count*4), 'Insufficient unsaturated light response. Reduce power or change mask')
    # Minimize a display-aware residual, then switch to absolute-error weighting on stalls.
    a=design[good]
    b=b[good]
    weight=1/(.12+t[good])
    x=bounded(a*weight[:,None],b*weight,prior)
    if strategy:
        for _ in range(4):
            w=weight/np.sqrt(.002+abs((a@x-b)*weight))
            x=bounded(a*w[:,None],b*w,prior)
    if strategy>=2:
        x=prior+.5*(x-prior)
    return dict(gains=x.round(5).tolist(), usable=int(good.sum()), rank=int(np.linalg.matrix_rank(a)),
                lights=count, strategy=['least squares','robust','damped robust'][min(strategy,2)])


def grade(folder, target, mask, control=None):
    value=measurements(rgb(folder/'view-0.png'), target, mask)
    if control is not None:
        value['control']=measurements(rgb(folder/'view-1.png'),control,np.ones(control.shape[:2],bool))['mae']
    return value


def decision(before, after, noise, target_clip):
    slack=max(.0002,noise*2)
    if after['clip']>max(before['clip'],target_clip)+.001:
        return False,'additional clipping'
    if after['full']>before['full']+slack:
        return False,'unmasked regression'
    if 'control' in before and after['control']>before['control']+slack:
        return False,'control view regressed'
    if after['mae']>=before['mae']-slack:
        return False,'below repeat margin'
    return True,'lower registered error'


def trial(job,out,gains,basis=False,save=True):
    require(len(gains)==len(job['lights']) and all(type(g) in (int,float) and 0<=g<=CAP for g in gains),
            'Invalid light gains')
    return build(out, dict(**job,gains=gains,basis=basis,save=save,repeat=basis),'plates')


def commit_entry(folder,state,attempt,metrics,gains,accepted,reason):
    entry=dict(index=len(state['history']), folder=attempt.name, metrics=metrics, gains=gains,
               accepted=accepted, reason=reason, parent=state.get('best'),
               hashes=hashes(attempt,[p.name for p in attempt.iterdir() if p.is_file()]))
    state['history'].append(entry)
    if accepted:
        state['best']=state['selected']=entry['index']
    state.pop('in_progress',None)
    write(folder/'state.json',state)


def verify_run(folder,state):
    require(state['history'] and state['history'][0]['accepted'], 'Missing baseline')
    for i,r in enumerate(state['history']):
        require(r['index']==i and r['hashes'] and 'view-0.png' in r['hashes']
                and (not i or 'candidate.blend' in r['hashes']), 'Incomplete revision')
        verify(path(folder,r['folder']),r['hashes'])
    for key in ('best','selected'):
        require(0<=state[key]<len(state['history']) and state['history'][state[key]]['accepted'],
                'Invalid selection')


def start_or_resume(folder,lock):
    folder=root_dir(folder)
    state_file=path(folder,'state.json')
    if state_file.exists():
        state=read(state_file)
        require(state['lock']==lock, 'Inputs, evaluator or engine changed. Choose a new run')
        if state['history']:
            verify_run(folder,state)
        if 'in_progress' in state:
            state['interrupted'].append(state.pop('in_progress'))
            write(state_file,state)
        return state
    require(not folder.exists(), 'Choose a new output directory')
    folder.mkdir(parents=True)
    state=dict(version=1,lock=lock,history=[],interrupted=[],rollbacks=[])
    write(state_file,state)
    return state


def reserve(folder,state):
    suffix=f"r{len(state['history']):03d}-{len(state['interrupted']):02d}"
    state['in_progress']=suffix
    write(folder/'state.json',state)
    return path(folder,suffix)


def select(folder,state,index):
    require(0<=index<len(state['history']) and state['history'][index]['accepted'], 'Not an accepted revision')
    state['rollbacks'].append([state['selected'],index])
    state['selected']=index
    write(folder/'state.json',state)


def relight(a):
    require(0<=a.steps<=12 and 1<=len(a.lights)<=12 and len(a.lights)==len(set(a.lights)),
            'Use 1–12 distinct lights and 0–12 refinement steps')
    require(1<=len(a.cameras)<=2 and (len(a.cameras)==2)==bool(a.control),
            'Name a fitting camera and optionally a control camera with --control reference')
    require(len(set(a.cameras))==len(a.cameras),'Use a different control view')
    root=root_dir(a.out)
    src=root_dir(a.blend)
    target=rgb(a.reference)
    mask=region(a.mask,target.shape)
    control=rgb(a.control) if a.control else None
    job=dict(source=str(src),lights=a.lights,cameras=a.cameras,**quality(target.shape[1],a.samples))
    files=[src,a.reference,a.mask,a.control,Path(__file__),ROOT/'studio3d/imaging.py',
           ROOT/'adapters/native.py',ROOT/'adapters/plates.py']
    def fingerprint():
        return stamp([job,[digest(p) if p else None for p in files],invoke([blender(),'--version'],15)])
    lock=fingerprint()
    state=start_or_resume(root,lock)
    rows=state['history']
    if not rows:
        base=trial(job,reserve(root,state),[1]*len(a.lights),True,False)
        info=read(base/'plates.json')
        metrics=grade(base,target,mask,control)
        state['noise']=measurements(rgb(base/'repeat.png'),rgb(base/'view-0.png'),mask)['mae']
        state['transform']=info['transform']
        state['job']=job
        commit_entry(root,state,base,metrics,[1]*len(a.lights),True,'original scene')
    base=path(root,rows[0]['folder'])
    if a.select is not None:
        select(root,state,state['best'] if a.select=='best' else int(a.select))
    else:
        clip=measurements(target,target,mask)['clip']
        while len(rows)<=a.steps:
            best=rows[state['best']]
            stalls=len(rows)-1-state['best']
            if stalls>=3 or best['metrics']['mae']<=max(.001,2*state['noise']):
                break
            current=rgb(path(root,best['folder'])/'view-0.png')
            fit=propose(base,target,mask,len(a.lights),current if len(rows)>1 else None,best['gains'],stalls)
            if np.max(abs(np.array(best['gains'])-fit['gains']))<.0001:
                break
            candidate=trial(job,reserve(root,state),fit['gains'])
            require(fingerprint()==lock,'Changed locked inputs')
            metrics=grade(candidate,target,mask,control)
            ok,why=decision(best['metrics'],metrics,state['noise'],clip)
            commit_entry(root,state,candidate,metrics,fit['gains'],ok,fit['strategy']+' / '+why)
    row=rows[state['selected']]
    folder=path(root,row['folder'])
    board([a.reference,base/'view-0.png',folder/'view-0.png'],['Registered target','Native input','Selected'],
          root/'comparison.png',3)
    return dict(accepted=state['best'],selected=state['selected'],attempts=len(rows)-1,
        before=rows[0]['metrics'],after=row['metrics'],noise=state['noise'],
        selected_blend=str(folder/'candidate.blend' if row['index'] else src),
        view=state['transform'], visual_review='pending',comparison=str(root/'comparison.png'))
