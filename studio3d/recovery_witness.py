"""Optional native-resolution correspondence witnesses; no trained model or truth map.

Source pixels are resampled at at most 1.5x the public working raster. Only
two independently reverse-checked, radiometrically different SGBM solutions can
propose previously missing depths. They share data and are not independent GT.
"""
import cv2 as cv
import numpy as np
import math

from .recovery_stereo import match

CLASSES = {'unknown':0,'base_correspondence':1,'local_planar_inference':2,
           'fine_scale_corroborated':3,'fine_scale_recovered':4,'calibrated_overflow_recovered':5}


def inspect_scale(source_left,source_right,baseline,chosen,cam):
    h,w=baseline.shape
    oh,ow=source_left.shape[:2]
    # Medoid-aligned point samples, not disparity interpolation across occlusions.
    sw=min(ow,int(w*1.5)); sh=min(oh,round(h*sw/w))
    kinds=np.where(baseline<=0,0,np.where(chosen>0,1,2)).astype('uint8')
    meta=dict(class_codes=CLASSES,qualifier='evidence class, not a calibrated probability',
              size=[sw,sh],attempted=False)
    if sw<1.18*w or sh<1.18*h or source_right is None or cam['ndisp']*sw/w>384:
        return baseline,kinds,meta
    left=cv.resize(source_left,(sw,sh),interpolation=cv.INTER_AREA)
    right=cv.resize(source_right,(sw,sh),interpolation=cv.INTER_AREA)
    sc=sw/w
    maxdisp=min(384,int(math.ceil(cam['ndisp']*sc/16))*16)
    a,ca=match(left,right,maxdisp,False)
    b,cb=match(left,right,maxdisp,True)
    paired=(a>0)&(b>0)&(abs(a-b)<=.85*sc)&(np.maximum(ca,cb)<37)
    v=np.where(paired,(a+b)*(.5/sc),0).astype('float32')
    x=np.clip(np.floor((np.arange(w)+.5)*sw/w).astype(int),0,sw-1)
    y=np.clip(np.floor((np.arange(h)+.5)*sh/h).astype(int),0,sh-1)
    same=cv.boxFilter(paired.astype('float32'),-1,(3,3),normalize=False)
    fine=v[y[:,None],x]
    good=(fine>.5)&(fine+cam['doffs']>1)&(same[y[:,None],x]>=5)
    stable=good&(baseline>0)&(abs(baseline-fine)<.85)
    new=good&(baseline<=0)
    # No geometry is removed to inflate precision or mask a failed view.
    result=baseline.copy()
    # A subpixel correction, bounded by cross-scale agreement. Never replace
    # a coarse layer with a disagreeing fine layer; the two views are not truth.
    agree=stable & (chosen>0)
    result[agree]=.3*baseline[agree]+.7*fine[agree]
    result[new]=fine[new]
    kinds[stable & (chosen>0)]=3
    kinds[new]=4
    meta.update(attempted=True,corroborated=int((kinds==3).sum()),new=int(new.sum()),
                retained=int((baseline>0).sum()),changed_previous=int((abs(result[agree]-baseline[agree])>1e-4).sum()), maximum_correction_px=.595)
    return result,kinds,meta


def overflow_witness(left,right,baseline,classes,cam):
    """Search calibrated disparities above the primary matcher budget.

    Translating the right crop makes xL-xR-offset a small local disparity.
    Both reverse checks therefore remain in their true shared support. A new
    layer cannot overrule an existing depth. This is *not* inpainting.
    """
    n=cam['ndisp'];need=cam.get('required_ndisp_px',n)
    stats=dict(primary_budget=n,requested=need,attempted=False,recovered=0)
    if right is None or need<=n:return baseline,classes,stats
    h,w=baseline.shape
    offset=n-8
    span=int(math.ceil((need-offset)/16))*16
    if span+4>=w-offset:return baseline,classes,stats
    a,ca=match(left[:,offset:],right[:,:w-offset],span,False)
    b,cb=match(left[:,offset:],right[:,:w-offset],span,True)
    d=(a+b)*.5+offset
    supported=(a>0)&(b>0)&(abs(a-b)<.65)&(np.maximum(ca,cb)<25)&(d>=n-1)&(d<=need)
    # A repeated flat strip can agree in stereo without matching a real point.
    cvf=left[:,offset:].astype('float32'); avg=cv.blur(cvf,(5,5))
    variance=np.maximum(0,cv.blur(cvf**2,(5,5))-avg**2).max(axis=2)
    y,x=np.indices(d.shape,dtype='float32')
    wp=cv.remap(right,x+offset-d,y,cv.INTER_LINEAR)
    colorerr=cv.blur(cv.absdiff(left[:,offset:],wp).mean(axis=2).astype('float32'),(5,5))
    support=cv.boxFilter(supported.astype('float32'),-1,(3,3),normalize=False)
    good=supported&(variance>=36)&(support>=7)&(colorerr<15)&(baseline[:,offset:]<=0)
    out=baseline.copy();cls=classes.copy()
    out[:,offset:][good]=d[good];cls[:,offset:][good]=5
    stats.update(attempted=True,offset=offset,span=span,recovered=int(good.sum()))
    return out,cls,stats

