"""Auditable appearance-based point recovery. Source timestamps, independent subjects, no inferred depth."""
from __future__ import annotations
import argparse
import math
import re
import tempfile
from fractions import Fraction
from pathlib import Path
import cv2 as cv
import numpy as np
from .base import digest, hashes, invoke, parse, require, root_dir, write
from .recover import load, save
from .recovery_motion import transition, patch


def decode(source, tmp):
    src = root_dir(source)
    require(src.is_file() and src.suffix.lower() in ('.mp4','.mov') and src.stat().st_size <= 128*1024**2,
            'Use a local MP4/MOV up to 128 MiB.')
    args = ['-v','error','-protocol_whitelist','file','-f','mov']
    meta = parse(invoke(['ffprobe',*args,'-select_streams','v:0','-read_intervals','%+#242',
        '-show_entries','stream=width,height,time_base,nb_frames:frame=best_effort_timestamp','-of','json',src],30))
    stream, frames = meta['streams'][0], meta['frames']
    n = len(frames)
    require(3<=n<=240 and n==int(stream.get('nb_frames',0)) and stream['width']*stream['height']<=3840*2160,
            'Use 3–240 frames at up to UHD; trim longer clips first.')
    ticks = [int(x['best_effort_timestamp']) for x in frames]
    require(all(b>a for a,b in zip(ticks,ticks[1:])), 'Source timestamps must be strictly increasing.')
    tb = Fraction(stream['time_base'])
    invoke(['ffmpeg','-nostdin','-threads','2',*args,'-i',src,'-map','0:v:0','-an','-filter_threads','1',
        '-vf','scale=640:640:force_original_aspect_ratio=decrease','-fps_mode','passthrough','-frames:v',n,
        '-threads','1','-start_number',0,'-n',tmp/'%03d.png'],90)
    return ticks, tb, (load(tmp/f'{k:03}.png') for k in range(n))


class Bank:
    def __init__(self,rgb,xy,chroma=False):
        h,w=rgb.shape[:2]
        self.r=max(5,round(min(h,w)*.030))
        self.big=round(1.85*self.r)
        self.template=patch(rgb,xy,self.big)
        require(self.template is not None,'Choose a target farther from the border.')
        self.template=self.template.copy()
        from .motion_chroma import ChromaCentroid
        self.chroma=ChromaCentroid.seed(rgb,xy,self.r) if chroma else None
        self.inner=patch(rgb,xy,self.r).copy()
        self.fullgray=cv.cvtColor(self.template,cv.COLOR_RGB2GRAY)
        self.ingray=cv.cvtColor(self.inner,cv.COLOR_RGB2GRAY)
        require(float(self.ingray.std())>=5,'Choose a textured point or a boundary.')
        self.chrom=cv.cvtColor(self.inner,cv.COLOR_RGB2LAB).astype('float32')[:,:,1:]
        self.rotated=[]
        if self.chroma:
            for deg in range(0,360,20):
                M=cv.getRotationMatrix2D((self.big,self.big),deg,1)
                aligned=cv.warpAffine(self.fullgray,M,self.fullgray.shape[::-1])
                assert aligned is not None
                self.rotated.append((deg,patch(aligned,(self.big,self.big),self.r)))
        self.last=np.array(xy,dtype=float);self.velocity=np.zeros(2);self.last_t=0.
        self.lost=0;self.pending=None;self.reentry=False

    def candidates(self,rgb,gray,pred=None,radius=0):
        h,w=gray.shape
        if pred is None: xa,xb,ya,yb=0,w,0,h
        else:
            pad=radius+self.big
            xa,xb=max(0,int(pred[0]-pad)),min(w,math.ceil(pred[0]+pad+1))
            ya,yb=max(0,int(pred[1]-pad)),min(h,math.ceil(pred[1]+pad+1))
        crop=gray[ya:yb,xa:xb]; d=self.big-self.r
        if min(crop.shape)<2*self.big+1:return []
        mi=cv.matchTemplate(crop,self.ingray,cv.TM_CCOEFF_NORMED)
        mb=cv.matchTemplate(crop,self.fullgray,cv.TM_CCOEFF_NORMED)
        # Core agreement is mandatory. The larger support helps disambiguate similar centres;
        # allow modest loss of outer support when it crosses a moving background.
        core=mi[d:d+mb.shape[0],d:d+mb.shape[1]]
        scores=.62*core+.38*mb
        peaks=[]
        for _ in range(12):
            _,v,_,(x,y)=cv.minMaxLoc(scores)
            if v<.44:break
            xy=np.array([xa+self.big+x,ya+self.big+y],float)
            c=cv.cvtColor(patch(rgb,xy,self.r),cv.COLOR_RGB2LAB).astype('float32')[:,:,1:]
            delta=float(np.median(np.linalg.norm(c-self.chrom,axis=2)))
            score=float(v)-.22*min(1,delta/28.)
            peaks.append((score,xy,float(core[y,x]),float(mb[y,x]),delta))
            cv.circle(scores,(x,y),max(self.r,5),-1.,-1)
        return sorted(peaks,key=lambda p:p[0],reverse=True)

    def step(self,rgb,gray,t,cut):
        if cut:self.lost=1;self.pending=None;self.velocity[:]=0;self.reentry=True
        dt=max(.0001,t-self.last_t)
        pred=self.last+self.velocity*min(dt,.18)
        global_search=self.lost>0 or cut
        candidates=self.candidates(rgb,gray,None if global_search else pred,max(28,3*self.r+min(70,dt*200)))
        status='unobserved'; res={}
        if candidates:
            score,xy,core,wide,delta=candidates[0]
            margin=score-(candidates[1][0] if len(candidates)>1 else .40)
            res=dict(score=round(score,4),margin=round(margin,4),core=round(core,4),context=round(wide,4),
                     chroma_residual=round(delta,3),search='frame' if global_search else 'local')
            accept=score>=(.68 if global_search else .59) and core>=.55 and wide>=.33 and delta<34
            if accept and margin<(.075 if global_search else .040):
                status='ambiguous';accept=False
            if accept and global_search:
                # Re-entry needs two separately supported observations, bounded by physical screen speed.
                if self.pending is None or np.linalg.norm(xy-self.pending[0])>max(2.2*self.r,360*(t-self.pending[1])):
                    self.pending=(xy,t);self.lost+=1
                    return dict(**res,state='tentative')
                status='reidentified'
            elif accept:status='observed'
            if accept:
                self.velocity=np.zeros(2) if global_search else .55*(xy-self.last)/dt+.45*self.velocity
                self.last,self.last_t,self.lost,self.pending=xy,t,0,None
                self.reentry=False
                return dict(**res,state=status,xy=xy.tolist())
        if self.chroma is not None and not self.reentry and status!='ambiguous':
            nearby=self.chroma.nearby(rgb,pred,dt,self.r)
            if nearby is not None:
                xy,diag=nearby
                # Fit rotated appearance around the measured colour component (not a
                # full-frame template bank). It retains the material point when view
                # and illumination allow it. A longer local gap requires this witness.
                r_search=max(3,round(self.r*.52))
                site=patch(gray,xy,self.r+r_search)
                texture=None
                if site is not None:
                    vals=[]
                    for deg,tmp in self.rotated:
                        response=cv.matchTemplate(site,tmp,cv.TM_CCOEFF_NORMED)
                        _,v,_,(u,vv)=cv.minMaxLoc(response)
                        point=np.rint(xy)+np.array([u-r_search,vv-r_search])
                        vals.append((v,deg,point))
                    score,deg,proposed=max(vals,key=lambda v:v[0])
                    if score>=.71:
                        texture=proposed;diag.update(rotation_deg=deg,rotation_peak=round(score,3))
                if self.lost:
                    if texture is None or self.reentry:
                        self.pending=None;self.lost+=1
                        return dict(**res,state='unobserved')
                    if self.pending is None or np.linalg.norm(texture-self.pending[0])>max(2*self.r,300*(t-self.pending[1])):
                        self.pending=(texture,t);self.lost+=1
                        return dict(**res,**diag,state='tentative')
                method='rotated-color-witness' if texture is not None else 'visible-color-centroid'
                if texture is not None:xy=texture
                self.velocity=.40*(xy-self.last)/dt+.60*self.velocity
                self.last,self.last_t,self.lost,self.pending=xy,t,0,None
                return dict(**res,**diag,state=method,xy=xy.tolist())
        self.pending=None;self.lost+=1
        return dict(**res,state=status)


def run(source,out,anchors,native=False,chroma=False,shape=False):
    from .motion_shape import ShapeBank
    require(not (shape and chroma),'Choose one center tracking mode.')
    from .recover import native as build
    cv.setNumThreads(2);cv.setRNGSeed(41)
    src=root_dir(source);out=root_dir(out)
    require(1<=len(anchors)<=8 and all(re.fullmatch('[A-Za-z][A-Za-z0-9_-]{0,31}',k) and
            len(v)==2 and all(math.isfinite(x) and 0<x<1 for x in v) for k,v in anchors.items()),'Use 1–8 named normalized interior anchors.')
    require(not out.exists(),'Use a fresh output directory.')
    initial=digest(src);out.mkdir(parents=True)
    rows=[];cuts=[];bank={};panels=[];last_states={};old=None;shot=0
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        ticks,tb,ims=decode(src,Path(tmp))
        for i,(tick,rgb) in enumerate(zip(ticks,ims)):
            t=float((tick-ticks[0])*tb); h,w=rgb.shape[:2]
            gray=cv.cvtColor(rgb,cv.COLOR_RGB2GRAY)
            event=dict(event='start') if old is None else transition(old,gray)
            cut=event['event']=='discontinuity'
            if cut:cuts.append(i);shot+=1
            obs={}
            for k,a in anchors.items():
                if i==0:
                    xy=np.rint(np.array(a)*[w,h])
                    bank[k]=ShapeBank(rgb,xy) if shape else Bank(rgb,xy,chroma=chroma)
                    obs[k]=dict(state='seed',xy=bank[k].last.tolist())
                else:obs[k]=bank[k].step(rgb,gray,t,cut)
            # Two subjects cannot receive the same point as a confirmed ID.
            valid=[k for k,o in obs.items() if 'xy' in o];conflicts=set()
            for j,k in enumerate(valid):
                for other in valid[j+1:]:
                    if np.linalg.norm(np.array(obs[k]['xy'])-obs[other]['xy'])<max(3,bank[k].r*.5):
                        conflicts.update((k,other))
            for k in conflicts:
                obs[k].pop('xy');obs[k]['state']='conflict';bank[k].lost=1;bank[k].pending=None
                if shape:
                    require(i>0,'Choose separate silhouettes for each --track.')
                    bank[k].stopped=True
            if event.get('support',0)>=.45 and event.get('residual_fraction',1)<.4:
                for k,o in obs.items():
                    prev=rows[-1]['observations'][k]
                    if 'xy' in o and 'xy' in prev:
                        delta=np.array(o['xy'])-np.array(event['affine'])@np.r_[prev['xy'],1.]
                        o['relative_to_common_px']=delta.tolist()
                        o['relative_speed_px_s']=float(np.linalg.norm(delta)/(t-rows[-1]['seconds']))
            rows.append(dict(frame=i,pts=tick,seconds=t,shot=shot,**event,observations=obs))
            states={k:'xy' in o for k,o in obs.items()}
            if len(panels)<18 and (i==0 or i%20==0 or cut or states!=last_states):
                frame=rgb.copy()
                for k,o in obs.items():
                    if 'xy' in o:
                        p=tuple(np.rint(o['xy']).astype(int))
                        cv.circle(frame,p,12,(253,184,71),2);cv.putText(frame,k,(p[0]+12,p[1]-5),0,.45,(255,226,170),1)
                cv.putText(frame,f'{i:03d} | {t:.2f}s | shot {shot+1}',(9,20),0,.48,(255,238,210),1,cv.LINE_AA)
                panels.append(cv.resize(frame,(240,round(240*h/w)),interpolation=cv.INTER_AREA))
            old=gray;last_states=states
    while len(panels)%3:panels.append(np.zeros_like(panels[-1]))
    save(out/'witness.png',np.vstack([np.hstack(panels[j:j+3]) for j in range(0,len(panels),3)]))
    result=dict(schema='studio3d.motion-observations.v1',width=w,height=h,space='decoded work pixels, origin at upper left',time_base=str(tb),
        first_tick=ticks[0],anchors=anchors,chroma_centroid=chroma,cuts=cuts,track=rows,source_sha256=initial,
        scope='Appearance correspondence, not proof of personal identity or metric depth. No hidden trajectory or cross-cut interpolation.')
    if shape:
        result.update(shape_center=True,scope='Convex silhouette center in screen pixels. No surface point, depth or cross-cut identity.')
    require(initial==digest(src),'Source changed during tracking.')
    write(out/'timeline.json',result)
    readback=None
    if native:
        write(out/'scene.json',result);readback=build(out,'tracks')
    summary=dict(frames=len(rows),cuts=cuts,tracked={k:sum('xy' in r['observations'][k] for r in rows) for k in anchors},
                 native=readback,hashes=hashes(out,[f.name for f in out.iterdir() if f.is_file()]))
    write(out/'summary.json',summary);return summary


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('clip',type=Path);p.add_argument('--out',required=True,type=Path)
    p.add_argument('--anchor',action='append',nargs=3,required=True,metavar=('ID','X','Y'))
    p.add_argument('--native',action='store_true',help='Build editable Blender screen guides and inspect them on fresh reopen.')
    p.add_argument('--chroma-centroid',action='store_true',help='Allow local visible-color centroid under deformation, only when seeded at a compact saturated object center; not a material surface-point track.')
    a=p.parse_args(); anchors={k:(float(x),float(y)) for k,x,y in a.anchor}
    require(len(anchors)==len(a.anchor),'Anchor names must be unique.')
    import json
    print(json.dumps(run(a.clip,a.out,anchors,a.native,a.chroma_centroid),indent=2))


if __name__=='__main__':main()
