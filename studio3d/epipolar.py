"""Detect bounded scanline slip. Never infer horizontal calibration or fill a missing row."""
import cv2 as cv
import numpy as np


def diagnose(left,right,cam):
    h,w=left.shape[:2]
    sift=cv.SIFT_create(nfeatures=1800)
    def detect(img):
        return sift.detectAndCompute(cv.cvtColor(img,cv.COLOR_RGB2GRAY),None)
    a,x=detect(left)
    b,y=detect(right)
    record={'decision':'insufficient evidence','working_size':[w,h]}
    if min(len(a),len(b))<30:return record
    def mutual(x,y):
        return {(m.queryIdx,m.trainIdx) for m,n in cv.BFMatcher().knnMatch(x,y,k=2)
                if m.distance<.72*n.distance}
    pairs=sorted(mutual(x,y)&{(j,i) for i,j in mutual(y,x)})
    points=[]
    for i,j in pairs:
        u,v=a[i].pt; r,s=b[j].pt
        if .5<u-r<cam['required_ndisp_px'] and u-r+cam['doffs']>1:
            points.append((r,s,s-v))
    # One observation per small spatial cell. Reserve whole blocks, not keypoint orientations.
    bins={(int(r/12),int(s/12)):(r,s,d) for r,s,d in points}
    if len(bins)<30:return record
    r,s,d=np.array(list(bins.values())).T
    held=((r//64+2*(s//64))%3==0)
    if min(held.sum(),(~held).sum())<9:return record
    if any(np.ptp(r[k])<.35*w or np.ptp(s[k])<.35*h for k in (held,~held)):return record
    shift=float(np.median(d[~held]))
    corrected=np.abs(d[held]-shift)
    record.update(vertical_bias_px=shift,held=int(held.sum()),training=int((~held).sum()),
                  median_before=float(np.median(abs(d[held]))),median_after=float(np.median(corrected)),
                  held_agreement=float((corrected<.85).mean()))
    # A near-zero median agrees with the supplied rig. Do not veto it merely
    # because repeated features also produced unrelated descriptor outliers.
    regions=[d[held & mask] for mask in (r<w/2,r>=w/2,s<h/2,s>=h/2)]
    spatial=all(len(region)>=4 and abs(np.median(region)-shift)<.55 for region in regions)
    record['spatial_agreement']=bool(spatial)
    if abs(shift)<.8 and record['median_before']<.6:
        record['decision']='retain'
    elif (record['held_agreement']<.8 and not (spatial and record['held_agreement']>=.7)) or abs(shift)>min(16,.06*h):
        record['decision']='recalibrate'
    elif abs(shift)<.8:record['decision']='insufficient evidence'
    elif record['median_after']<.38 and record['median_after']<.4*record['median_before']:
        record['decision']='retry'
    else:record['decision']='recalibrate'
    return record


def shift_view(view,bias,work_h):
    h,w=view.shape[:2]
    return cv.warpAffine(view,np.float32([[1,0,0],[0,1,-bias*h/work_h]]),(w,h),
                         flags=cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)


def localize(d,k):
    """List disconnected missing regions, including holes that cross the frame."""
    n,_,stats,_=cv.connectedComponentsWithStats((d<=0).astype('uint8'))
    regions=[]
    for x,y,w,h,size in sorted(stats[1:].tolist(),key=lambda q:-q[-1])[:6]:
        if size<25:break
        edge=x==0 or x+w==d.shape[1] or y==0 or y+h==d.shape[0]
        regions.append(dict(xywh=[x,y,w,h],missing=size,action='recapture with more overlap' if edge
                       else 'check occlusion and reflective areas with a third angle'))
    return dict(unobserved=regions,plane_only=int((k==2).sum()),origin='upper left, working pixels')
