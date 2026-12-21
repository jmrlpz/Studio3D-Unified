"""Competing foreground hypotheses on a plain sweep. Preserve meaningful negative space."""
import cv2 as cv
import numpy as np
from .base import require,write
from .recover import save
from .recovery_light import linear


def backdrop(im):
    h,w=im.shape[:2]
    y,x=np.mgrid[-1:1:complex(h),-1:1:complex(w)].astype('float32')
    border=(np.maximum(abs(x),abs(y))>.935)
    basis=np.stack([np.ones_like(x),x,y,x*y,x*x,y*y],2)
    A=basis[border]
    sample=im[border]
    ok=np.ones(len(A),bool)
    for _ in range(4):
        fit=np.linalg.lstsq(A[ok],sample[ok],rcond=None)[0]
        err=np.linalg.norm(A@fit-sample,axis=1)
        ok=err<=max(9,np.percentile(err,78))
    return np.clip(basis@fit,1,255),float(np.median(err))


def largest(mask):
    count,labels,stats,_=cv.connectedComponentsWithStats(mask.astype('uint8'))
    if count<2:return np.zeros_like(mask,dtype=bool)
    return labels==(1+np.argmax(stats[1:,cv.CC_STAT_AREA]))


def contours(mask):
    rings,hierarchy=cv.findContours(mask.astype('uint8'),cv.RETR_CCOMP,cv.CHAIN_APPROX_SIMPLE)
    if not rings:return []
    primary=max(range(len(rings)),key=lambda i:cv.contourArea(rings[i]))
    indices=[primary]+[i for i,row in enumerate(hierarchy[0]) if row[3]==primary and cv.contourArea(rings[i])>20]
    return [cv.approxPolyDP(rings[i],.85,True).reshape(-1,2).tolist() for i in indices]


def propose(im):
    reference,noise=backdrop(im)
    diff=np.linalg.norm(im-reference,axis=2)
    gain=(im*reference).sum(2)/(reference**2).sum(2)
    residual=np.linalg.norm(im-reference*gain[:,:,None],axis=2)
    threshold=max(20,4*noise)
    raw=diff>threshold
    tint=residual>max(12,3*noise)
    shade=raw & ~tint & (gain>.44)&(gain<1)
    strong=raw & (tint|(gain<=.44)|(gain>=1.04))
    options={'distance':largest(raw),'chromatic':largest(strong)}
    if strong.mean()>.008 and (~raw).mean()>.12:
        seeds=np.where(raw,cv.GC_PR_FGD,cv.GC_PR_BGD).astype('uint8')
        seeds[shade]=cv.GC_PR_BGD
        seeds[diff<threshold*.65]=cv.GC_BGD
        seeds[cv.erode(strong.astype('uint8'),np.ones((5,5),'uint8'))>0]=cv.GC_FGD
        if (seeds==cv.GC_FGD).any() and (seeds==cv.GC_BGD).any():
            cv.grabCut(im,seeds,None,None,None,3,cv.GC_INIT_WITH_MASK)
            options['graphcut']=largest((seeds&1)==1)
    boundary=cv.morphologyEx(im,cv.MORPH_GRADIENT,np.ones((5,5),'uint8')).max(2)
    scores={}
    for name,m in options.items():
        edge=cv.morphologyEx(m.astype('uint8'),cv.MORPH_GRADIENT,np.ones((3,3),'uint8'))>0
        if not .012<m.mean()<.85 or not edge.any() or m[[0,-1]].any() or m[:,[0,-1]].any():continue
        agreement=float(np.minimum(boundary[edge]/55,1).mean())
        leakage=float(shade[m].mean())
        recall=float((strong&m).sum()/max(1,strong.sum()))
        scores[name]=dict(area=float(m.mean()),edge=agreement,shadow_risk=leakage,core=recall,
                          score=agreement+.32*recall-.38*leakage)
    return options,scores,noise,shade


def isolate(rgb,out,flat=None):
    if flat is not None:
        require(len(flat)==2 and all(type(x) in (float,int) for x in flat) and
                1<=flat[0]<=5000 and .1<=flat[1]<=.4*flat[0],'Specify frontal width and smaller thickness in mm')
    scale=min(1,900/max(rgb.shape[:2]))
    im=cv.resize(rgb,None,fx=scale,fy=scale,interpolation=cv.INTER_AREA)
    options,scores,noise,shade=propose(im)
    for key,m in options.items():
        save(out/(key+'.png'),m.astype('uint8')*255)
    report=dict(status='acquire',next='Retake with visible margins and a contrasting, plain backdrop. For a scene use a rectified pair.',
                hypotheses=scores,border_residual=noise)
    if not scores or noise>18:return report
    name=max(scores,key=lambda k:scores[k]['score'])
    # A hard cast-shadow edge may have stronger contrast than the actual object.
    # If removing neutral attenuation preserves both support and a clear boundary,
    # retain the smaller silhouette instead of absorbing that shadow.
    clean=scores.get('chromatic')
    if clean and scores[name]['shadow_risk']>.05 and clean['edge']>.65 and clean['core']>.93:
        report['rejected']=dict(method=name,reason='shadow contamination with a supported inner silhouette')
        name='chromatic'
    m=options[name]
    report.update(selected=name)
    if scores[name]['edge']<.48 or scores[name]['core']<.6:return report
    rings=contours(m)
    if not rings or len(rings)>40 or any(len(r)<3 for r in rings):return report
    inside=cv.erode(m.astype('uint8'),np.ones((5,5),'uint8'))>0
    if inside.sum()<64:return report
    colors=linear(im)[inside]
    # This is a diffuse color starting point in display-derived linear RGB.
    # Discard the bright tail and deep shadows, retaining chromatic variation.
    luma=colors@np.array([.2126,.7152,.0722])
    lo,hi=np.percentile(luma,[20,80])
    color=np.median(colors[(luma>=lo)&(luma<=hi)],axis=0).tolist()
    report['finish']=dict(appearance_rgb=color,p20_p80=[float(lo),float(hi)],
                          roughness='unresolved. Compare a second source at a grazing angle.')
    delta=shade&~m&options['distance']
    overlay=im.copy()
    overlay[delta]=[88,113,240]
    cv.drawContours(overlay,[np.array(r,np.int32) for r in rings],-1,(36,239,165),2)
    save(out/'overlay.png',overlay)
    save(out/'selected.png',m.astype('uint8')*255)
    if delta.sum()>m.sum()*.04:
        direction=np.argwhere(m).mean(0)-np.argwhere(delta).mean(0)
        report['possible_light_xy']=(direction[::-1]/max(1,np.linalg.norm(direction))).tolist()
    report.update(holes=len(rings)-1,status='mask',next='Inspect green silhouette and blue shadow exclusions. Supply --flat-mm WIDTH THICKNESS only for a planar part, otherwise acquire a right view.')
    if flat is not None:
        spec=dict(rings=rings,width=flat[0]*.001,thickness=flat[1]*.001,color=color,
                  direction=report.get('possible_light_xy',[-.7,-.7]))
        write(out/'scene.json',spec)
        report.update(status='review',next='Check the cutouts, perpendicular thickness and edge rounding. Appearance is provisional.')
    return report
