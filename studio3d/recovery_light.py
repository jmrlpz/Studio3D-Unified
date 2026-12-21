"""Registered alternate lighting evidence. Estimates are relative, never absolute BRDF values."""
import cv2 as cv
import numpy as np


def linear(im):
    a=im.astype('float32')/255
    return np.where(a<=.04045,a/12.92,((a+.055)/1.055)**2.4)


def light_fit(normals,ratio,valid):
    """Fit an affine irradiance ratio, robust to isolated highlights and shadow tails."""
    y,x=np.nonzero(valid)
    if len(x)<500:return dict(status='insufficient support')
    step=max(1,len(x)//12000)
    y,x=y[::step],x[::step]
    test=(x//32+2*(y//32))%5==0
    A=np.column_stack((np.ones(len(x)),normals[y,x]))
    b=ratio[y,x]
    train=~test
    if test.sum()<60 or train.sum()<200 or np.linalg.cond(A[train])>45:
        return dict(status='insufficient normal diversity')
    w=train.astype(float)
    for _ in range(7):
        coeff=np.linalg.lstsq(A*w[:,None],b*w,rcond=None)[0]
        err=abs(A@coeff-b)
        w=train*np.sqrt(np.minimum(1,.14/np.maximum(err,.001)))
    baseline=float(abs(b[test]-np.median(b[train])).mean())
    held=float(err[test].mean())
    result=dict(held_blocks_mae=held,constant_mae=baseline,samples=len(b))
    if held>=.85*baseline or np.linalg.norm(coeff[1:])<.1:
        return dict(result,status='prefer spatially varying illumination or a constant')
    return dict(result,status='directional hypothesis',ambient=float(coeff[0]),
                relative_direction_camera=(coeff[1:]/np.linalg.norm(coeff[1:])).tolist())


def lighting(base,changed,d,z,cam,out):
    from .recover import save
    # Both right images must be of the same static scene. Reject camera drift.
    y0,y1=[cv.cvtColor(v,cv.COLOR_RGB2GRAY) for v in (base,changed)]
    # Recover shared structure despite the change in illumination. Local contrast
    # plus small-window flow prevents shadow edges from dominating coarse levels.
    from .recovery_stereo import contrast
    y0,y1=contrast(base),contrast(changed)
    pts=cv.goodFeaturesToTrack(y0,400,.02,8)
    if pts is None or len(pts)<20:return dict(status='weak texture')
    q,status,_=cv.calcOpticalFlowPyrLK(y0,y1,pts,None,maxLevel=1,winSize=(15,15))
    match=status.ravel().astype(bool)
    drift=np.linalg.norm((q-pts).reshape(-1,2),axis=1)[match]
    if len(drift)<20 or (drift<=1.5).mean()<.35:
        return dict(status='unverified registration',next='Lock the right camera before changing the source.')
    a,b=linear(base),linear(changed)
    weights=np.array([.2126,.7152,.0722],np.float32)
    la,lb=a@weights,b@weights
    valid=(la>.025)&(base.max(2)<249)&(changed.max(2)<249)
    if valid.sum()<500:return dict(status='clipped or dark')
    gains=np.median(((b+.012)/(a+.012))[valid],axis=0).clip(.1,10)
    corrected=b/gains
    ratio=(corrected@weights+.004)/(la+.004)
    chroma=lambda v:v/(v.sum(2,keepdims=True)+.01)
    stable=np.linalg.norm(chroma(a)-chroma(corrected),axis=2)<.19
    # A darker registered observation with similar chromaticity is a shadow
    # hypothesis. Do not assign a new material or a depth discontinuity to it.
    shade=valid&((stable&(ratio<.45))|(ratio<.17))
    shine=valid&(ratio>1.8)
    stable_material=valid&stable&(abs(ratio-1)<.25)
    report=dict(status='relative',median_gain_rgb=gains.tolist(),registration_inliers=int((drift<=1.5).sum()),
                shadow_fraction=float(shade.mean()),bright_change_fraction=float(shine.mean()),
                steady_fraction=float(stable_material.mean()))
    overlay=changed.copy()
    overlay[shade]=[69,118,241]
    overlay[shine]=[245,166,48]
    save(out/'lighting.png',np.hstack([base,changed,overlay]))
    # Unproject the left observation and compare right appearance only where supported.
    y,x=np.indices(d.shape,dtype=np.float32)
    j=(x-d).round().astype(int).clip(0,d.shape[1]-1)
    i=y.astype(int)
    depth=cv.medianBlur(z,5)
    xyz=np.stack(((x-cam['cx'])*depth/cam['fx'],(y-cam['cy'])*depth/cam['fx'],depth),axis=-1)
    dx=cv.Sobel(xyz,cv.CV_32F,1,0,ksize=5)
    dy=cv.Sobel(xyz,cv.CV_32F,0,1,ksize=5)
    normal=np.cross(dy,dx)
    normal/=np.maximum(np.linalg.norm(normal,axis=2,keepdims=True),1e-12)
    kernel=np.ones((7,7),'uint8')
    ok=(cv.dilate(depth,kernel)-cv.erode(depth,kernel)<.025*depth)&(z>0)
    observed=ratio[i,j]
    good=ok&valid[i,j]&stable[i,j]&(observed>.45)&(observed<1.8)
    report['light']=light_fit(normal,observed,good)
    report['continuous_surface_in_shadow_px']=int((ok&shade[i,j]).sum())
    return report
