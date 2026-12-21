"""Display-space regional optical observations, also usable without Blender."""
import numpy as np
from PIL import Image, ImageFilter

from .base import require


def plate(p):
    with Image.open(p) as im:
        require(im.format=='PNG' and max(im.size)<=2048 and min(im.size)>=32, 'Use 32..2048 px PNG plates')
        a=np.asarray(im.convert('RGBA'),dtype=np.float32)/255
    return a[:,:,:3],a[:,:,3]>.5


def region(alpha, file=None):
    if file:
        with Image.open(file) as im:
            require(im.size==alpha.shape[::-1] and im.format=='PNG','Match mask to frame')
            alpha=alpha & (np.asarray(im.convert('L'))>127)
    require(alpha.mean()<.995,'Provide foreground alpha or a mask, white on object')
    m=np.asarray(Image.fromarray(alpha).convert('L').filter(ImageFilter.MinFilter(3)))>127
    require(m.sum()>=128, 'Use at least 128 interior pixels per subject')
    return m


def observe(rgb,m):
    pixels=rgb[m]
    y,x=np.nonzero(m)
    l=pixels @ np.array([.2126,.7152,.0722])
    med,peak=np.quantile(l,[.5,.98])
    # Positive contrast above a robust local floor. Null location means no track.
    w=np.maximum(0,l-med-max(.06,(peak-med)*.55))
    valid=(w>0).sum()>=max(6,len(w)*.003)
    center=spread=None
    if valid:
        w/=w.sum()
        center=[float(c@w) for c in (x,y)]
        spread=[float(np.sqrt(((c-u)**2)@w)) for c,u in zip((x,y),center)]
    return dict(center_px=center,sigma_px=spread,median=float(med),p98=float(peak),
                hot_fraction=float((w>0).mean()),clipped=float((pixels.max(1)>=.99).mean()),
                dark=float((l<.02).mean()),median_rgb=np.median(pixels,axis=0).tolist(),
                bbox_px=[int(x.min()),int(y.min()),int(x.max()),int(y.max())])


def compare(ref,test,mask,initial=None):
    a,b=observe(ref,mask),observe(test,mask)
    error=np.abs(ref-test).mean(2)
    x0,y0,x1,y1=a['bbox_px']
    y,x=np.indices(mask.shape)
    q=(x>(x0+x1)/2).astype(int)+2*(y>(y0+y1)/2)
    quadrants=[float(error[mask & (q==i)].mean()) if (mask & (q==i)).any() else 0. for i in range(4)]
    penalty=0.
    if a['center_px'] and b['center_px']:
        span=max(1,np.hypot(x1-x0,y1-y0))
        for field in ('center_px','sigma_px'):
            penalty+=float(np.linalg.norm(np.subtract(a[field],b[field]))/span)
    elif bool(a['center_px'])!=bool(b['center_px']):
        penalty=.5
    rgb=float(error[mask].mean())
    score=rgb+.15*abs(a['p98']-b['p98'])+.1*penalty+.07*abs(a['hot_fraction']-b['hot_fraction'])
    protected=[0.,0.]
    if initial is not None:
        outside=np.asarray(Image.fromarray(mask).convert('L').filter(ImageFilter.MaxFilter(5)))<128
        if outside.any():
            changes=np.abs(test-initial).max(2)[outside]
            protected=[float(changes.mean()),float(np.percentile(changes,99))]
    return dict(score=score,mae=rgb,quadrants=quadrants,reference=a,render=b,protected=protected)


def gate(rows,trial):
    reasons=[]
    base=np.mean([r['score'] for r in rows])
    revised=np.mean([r['score'] for r in trial])
    if base-revised<=max(2/255,.10*base):
        reasons.append('Insufficient gain')
    for old,new in zip(rows,trial,strict=True):
        if new['score']>old['score']+.01 or new['mae']>old['mae']+.01:
            reasons.append('Frame regression')
        if max(np.subtract(new['quadrants'],old['quadrants']))>.025:
            reasons.append('Local damage')
        if new['render']['clipped']>max(old['render']['clipped'],new['reference']['clipped'])+.02:
            reasons.append('Excess clipping')
        if new['protected'][0]>.01 or new['protected'][1]>.05:
            reasons.append('Protected surroundings changed')
    return dict(before=float(base),after=float(revised),reasons=sorted(set(reasons)))


def timeline(rows):
    tracked=[(i,r) for i,r in enumerate(rows) if r['center_px']]
    steps=[]
    for (i,a),(j,b) in zip(tracked,tracked[1:]):
        if j==i+1:
            steps.append(float(np.linalg.norm(np.subtract(b['center_px'],a['center_px']))))
    return dict(visible=len(tracked),samples=len(rows),adjacent_pairs=len(steps),
                max_step_px=max(steps,default=None),median_step_px=float(np.median(steps)) if steps else None,
                clipped_frames=[i for i,r in enumerate(rows) if r['clipped']>.02],
                brightness_range=float(np.ptp([r['median'] for r in rows])),
                uncertainty='Contrast centroid in screen pixels. Texture, motion, light and response compete. Missing tracks are not interpolated.')
