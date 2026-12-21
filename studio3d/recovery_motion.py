"""Short-shot analysis with independent scene motion and optional subject tracking."""
from fractions import Fraction
from pathlib import Path
import tempfile
import numpy as np
import cv2 as cv
from .base import invoke,parse,require,write
from .recover import load,save


def transition(a,b):
    # Estimate common motion only from cycle-consistent observations.
    pts=cv.goodFeaturesToTrack(a,420,.014,7)
    change=float(cv.absdiff(a,b).mean())
    if pts is not None and len(pts)>12:
        q,f,_=cv.calcOpticalFlowPyrLK(a,b,pts,None)
        back,r,_=cv.calcOpticalFlowPyrLK(b,a,q,None)
        valid=(f.ravel()>0)&(r.ravel()>0)&(np.linalg.norm((pts-back).reshape(-1,2),axis=1)<1.)
        if valid.sum()>=10:
            p,q=pts[valid].reshape(-1,2),q[valid].reshape(-1,2)
            A,inliers=cv.estimateAffinePartial2D(p,q,method=cv.RANSAC,ransacReprojThreshold=2.0)
            if A is not None:
                support=float(inliers.sum()/len(pts))
                residual=np.linalg.norm(q-(p@A[:,:2].T+A[:,2]),axis=1)
                if support>=.26:
                    xy=np.array([a.shape[1]/2,a.shape[0]/2])
                    common=A[:,:2]@xy+A[:,2]-xy
                    return dict(event='tracked',support=support,mean_change=change,affine=A.tolist(),
                                center_shift_px=common.tolist(),residual_fraction=float((residual>3).mean()))
    return dict(event='discontinuity' if change>12 else 'uncertain',mean_change=change)


def patch(im,xy,r):
    x,y=np.rint(xy).astype(int)
    if x<r or y<r or x+r>=im.shape[1] or y+r>=im.shape[0]:return None
    return im[y-r:y+r+1,x-r:x+r+1]


def locate(im,template,prediction,search):
    r=template.shape[0]//2
    x,y=np.rint(prediction).astype(int)
    x0,y0=max(0,x-search-r),max(0,y-search-r)
    roi=im[y0:y+search+r+1,x0:x+search+r+1]
    if min(roi.shape[:2])<=2*r:return None
    score=cv.matchTemplate(roi,template,cv.TM_CCOEFF_NORMED)
    _,peak,_,(i,j)=cv.minMaxLoc(score)
    cv.circle(score,(i,j),max(4,r//2),-1,-1)
    margin=peak-cv.minMaxLoc(score)[1]
    return np.array([x0+i+r,y0+j+r],float),peak,margin


def features(rgb,color):
    # Track a compact color island only if supported by the initial point.
    inside=(np.linalg.norm(rgb.astype('float32')-color,axis=2)<17).astype('uint8')
    return cv.connectedComponentsWithStats(inside)


def follow(images,anchor):
    h,w=images[0].shape[:2]
    result=[]
    old=None
    last=None
    velocity=np.zeros(2)
    template=None
    r=max(6,round(min(h,w)*.034))
    for i,rgb in enumerate(images):
        current=cv.cvtColor(rgb,cv.COLOR_RGB2GRAY)
        row=dict(frame=i,event='start') if i==0 else dict(frame=i,**transition(old,current))
        if anchor is not None:
            if i==0:
                xy=np.array(anchor)*[w,h]
                template=patch(rgb,xy,r)
                require(template is not None and np.std(patch(current,xy,r))>6,
                        'Choose a textured target or distinct boundary away from frame edges')
                last=xy
                color=np.median(patch(rgb,xy,2).reshape(-1,3),axis=0)
                _,groups,stats,centers=features(rgb,color)
                index=groups[round(xy[1]),round(xy[0])]
                area=stats[index,4]
                island=(index!=0 and .25*r*r<=area<=6*r*r and np.linalg.norm(xy-centers[index])<r*.42)
                row.update(xy=xy.tolist(),method='seed')
            else:
                restart=row['event']=='discontinuity' or last is None
                pred=np.array([w/2,h/2]) if restart else last+velocity
                found=locate(rgb,template,pred,max(w,h) if restart else max(22,2*r))
                match=None
                if found is not None:
                    xy,peak,margin=found
                    row.update(peak=float(peak),margin=float(margin))
                    if peak>(.71 if restart else .58) and margin>(.055 if restart else .018):
                        match=xy
                        row['method']='reacquired' if restart else 'template'
                if match is None and not restart:
                    p=last.astype('float32').reshape(1,1,2)
                    q,ok,_=cv.calcOpticalFlowPyrLK(old,current,p,None)
                    back,reverse,_=cv.calcOpticalFlowPyrLK(current,old,q,None)
                    test=patch(rgb,q.ravel(),r)
                    if (ok.item() and reverse.item() and np.linalg.norm(back-p)<.75 and
                        test is not None and np.linalg.norm(q.ravel()-pred)<r and
                        cv.matchTemplate(test,template,cv.TM_CCOEFF_NORMED).item()>.42):
                        match=q.ravel()
                        row['method']='cycle_checked_flow'
                if match is None and island:
                    _,_,stats,centers=features(rgb,color)
                    choices=[]
                    for j in np.flatnonzero((stats[:,4]>.55*area)&(stats[:,4]<1.8*area)):
                        center=centers[j]
                        test=patch(rgb,center,r)
                        if j==0 or test is None or (not restart and np.linalg.norm(center-pred)>r):continue
                        confidence=cv.matchTemplate(test,template,cv.TM_CCOEFF_NORMED).item()
                        if confidence>.38:choices.append(center)
                    if len(choices)==1:
                        match=choices[0]
                        row['method']='color_reacquired' if restart else 'color_verified'
                if match is not None:
                    velocity=np.zeros(2) if restart else .6*(match-last)+.4*velocity
                    row['xy']=match.tolist()
                    if not restart and 'affine' in row:
                        row['relative_px']=(match-np.array(row['affine'])@np.r_[last,1]).tolist()
                else:
                    row['method']='lost'
                last=match
        result.append(row)
        old=current
    return result


def analyze(file,out,anchor=None):
    if anchor is not None:
        require(len(anchor)==2 and all(0<x<1 for x in anchor),'Use normalized x y in the first frame')
    args=['-v','error','-protocol_whitelist','file','-f','mov']
    meta=parse(invoke(['ffprobe',*args,'-select_streams','v:0','-read_intervals','%+#242',
        '-show_entries','stream=width,height,time_base,nb_frames:frame=best_effort_timestamp',
        '-of','json',file],30))
    require(meta.get('streams') and meta.get('frames'),'Missing video stream')
    s=meta['streams'][0]
    n=len(meta['frames'])
    require(3<=n<=240 and n==int(s.get('nb_frames',0)) and s['width']*s['height']<=3840*2160,
            'Provide a 3 to 240 frame MP4/MOV window up to UHD. For longer clips start with pdev.py clip.')
    ticks=[int(f['best_effort_timestamp']) for f in meta['frames']]
    require(all(a<b for a,b in zip(ticks,ticks[1:])),'Invalid presentation order')
    seconds=[float((t-ticks[0])*Fraction(s['time_base'])) for t in ticks]
    with tempfile.TemporaryDirectory(dir=out) as temp:
        invoke(['ffmpeg','-nostdin',*args,'-i',file,'-map','0:v:0','-an',
            '-vf','scale=640:640:force_original_aspect_ratio=decrease','-fps_mode','passthrough',
            '-frames:v',n,'-start_number',0,'-n',Path(temp)/'%03d.png'],75)
        frames=[load(Path(temp)/f'{i:03}.png') for i in range(n)]
    track=follow(frames,anchor)
    h,w=frames[0].shape[:2]
    cuts=[]
    for row,t in zip(track,seconds):
        row['seconds']=t
        if row['event']=='discontinuity':cuts.append(row['frame'])
    pics=[]
    indices=sorted(set([0,n//2,n-1]+[j for i in cuts[:3] for j in (i-1,i)]))
    for i in indices:
        im=frames[i].copy()
        if 'xy' in track[i]:
            cv.circle(im,tuple(np.rint(track[i]['xy']).astype(int)),15,(235,55,48),2)
        cv.putText(im,str(i),(10,26),cv.FONT_HERSHEY_SIMPLEX,.7,(10,10,10),2)
        pics.append(cv.resize(im,(280,round(h*280/w)),interpolation=cv.INTER_AREA))
    save(out/'witness.png',np.hstack(pics))
    report=dict(width=w,height=h,cuts=cuts,track=track)
    write(out/'timeline.json',report)
    tracked=sum('xy' in row for row in track)
    if tracked>=3:
        write(out/'scene.json',report)
    return dict(status='track' if tracked>=3 else ('acquire' if anchor else 'analysis'),
        frames=n,tracked=tracked,cuts=cuts,reacquisitions=[r['frame'] for r in track if r.get('method','').endswith('reacquired')],
        next='Inspect witness.png at cuts. Screen motion has no metric depth.' if tracked>=3 else
             'Inspect witness.png. Add --anchor X Y at a distinctive feature normalized from top left to create editable motion guides.')
