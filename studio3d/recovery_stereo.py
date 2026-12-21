"""Rectified stereo with alternative matching, supported completion and appearance witnesses."""
import math
import numpy as np
import cv2 as cv
from .base import require, read


def calibration(file,size):
    if file.suffix=='.txt':
        require(file.stat().st_size<32768,'Oversized calibration')
        data=dict(line.split('=',1) for line in file.read_text().splitlines() if '=' in line)
        def camera(k):
            p=[float(x) for x in data[k].strip('[] ').replace(';',' ').split()]
            require(len(p)==9 and p[0]==p[4] and p[1]==p[3]==p[6]==p[7]==0 and p[8]==1,
                    'Use rectified square-pixel cameras')
            return p
        l,r=camera('cam0'),camera('cam1')
        offset=float(data['doffs'])
        require(l[0]==r[0] and abs(l[5]-r[5])<.01 and abs(r[2]-l[2]-offset)<.01,
                'Inconsistent principal points or focal lengths')
        spec=dict(width=int(data['width']),height=int(data['height']),fx=l[0],cx=l[2],cy=l[5],
                  baseline_m=float(data['baseline'])/1000,doffs=offset,ndisp=int(data['ndisp']))
    else:
        spec=read(file)
    require(isinstance(spec,dict) and set(spec)=={'width','height','fx','cx','cy','baseline_m','doffs','ndisp'}
            and all(type(x) in (int,float) and math.isfinite(x) for x in spec.values()),
            'Expected width, height, fx, cx, cy, doffs, ndisp in pixels and baseline_m')
    w,h=size
    require((spec['width'],spec['height'])==size and 0<=spec['cx']<w and 0<=spec['cy']<h and
            .01*w<spec['fx']<100*w and 0<spec['baseline_m']<=100 and
            1<=spec['ndisp']<=w*.6 and abs(spec['doffs'])<w,'Bad stereo dimensions, units or search range')
    scale=min(1.,800/w,800/h)
    sw,sh=round(w*scale),round(h*scale)
    require(min(sw,sh)>=96,'Too narrow for stereo')
    return dict(width=sw,height=sh,fx=spec['fx']*sw/w,baseline_m=spec['baseline_m'],
                cx=(spec['cx']+.5)*sw/w-.5,cy=(spec['cy']+.5)*sh/h-.5,
                doffs=spec['doffs']*sw/w,required_ndisp_px=int(math.ceil(spec['ndisp']*sw/w)),ndisp=min(256,16*math.ceil(spec['ndisp']*sw/w/16)))


def gray(im):
    return cv.cvtColor(im,cv.COLOR_RGB2GRAY)


def contrast(im):
    y=gray(im).astype(np.float32)
    diff=y-cv.GaussianBlur(y,(0,0),3)
    return np.clip(128+45*diff/np.sqrt(cv.GaussianBlur(diff**2,(0,0),3)+7),0,255).astype('uint8')


def match(left,right,n,normalized):
    def solve(a,b):
        # Padding removes OpenCV's arbitrary invalid n-column strip. Only
        # correspondences inside BOTH original frames can survive the guard.
        pad=lambda x:cv.copyMakeBorder(x,0,0,n,0,cv.BORDER_REPLICATE)
        k=3 if normalized else 5
        matcher=cv.StereoSGBM_create(minDisparity=0,numDisparities=n,blockSize=k,P1=8*k*k,
                    P2=32*k*k,uniquenessRatio=8,speckleWindowSize=32,speckleRange=2,
                    disp12MaxDiff=1,mode=cv.STEREO_SGBM_MODE_SGBM_3WAY)
        return matcher.compute(pad(a),pad(b))[:,n:].astype('float32')/16
    a,b=map(contrast if normalized else gray,(left,right))
    d=solve(a,b)
    rev=solve(b[:,::-1],a[:,::-1])[:,::-1]
    y,x=np.indices(d.shape)
    j=np.clip(np.rint(x-d).astype(int),0,d.shape[1]-1)
    reverse=abs(rev[y,j]-d)
    # Score both variants in the same locally normalized domain.
    ca,cb=contrast(left),contrast(right)
    warped=cv.remap(cb,(x-d).astype('float32'),y.astype('float32'),cv.INTER_LINEAR)
    error=cv.blur(cv.absdiff(ca,warped).astype('float32'),(5,5))
    valid=(d>.5)&(x-d>=1)&(d<n-1)&(reverse<=1.05)&(error<38)
    cost=error+12*reverse
    return np.where(valid,d,0).astype('float32'),np.where(valid,cost,1000.)


def fill_planes(d,image):
    """Try local affine disparity inside a supported, color-coherent patch only."""
    h,w=d.shape
    weak=d<=0
    y,x=np.nonzero(weak)
    if not len(x):
        return d.copy()
    # Require nearby observed support in all four quadrants, no extrapolation.
    a=cv.boxFilter((d>0).astype('float32'),-1,(7,7),normalize=False,borderType=cv.BORDER_CONSTANT)
    mask=np.zeros_like(weak)
    mask[4:-4,4:-4]=np.minimum.reduce([a[:-8,:-8],a[8:,:-8],a[:-8,8:],a[8:,8:]])>=5
    y,x=np.nonzero(mask & weak)
    result=d.copy()
    for i in range(0,len(x),1500):
        xx,yy=x[i:i+1500],y[i:i+1500]
        dy,dx=np.mgrid[-6:7:2,-6:7:2].reshape(2,-1)
        X,Y=xx[:,None]+dx,yy[:,None]+dy
        inside=(X>=0)&(Y>=0)&(X<w)&(Y<h)
        X,Y=X.clip(0,w-1),Y.clip(0,h-1)
        values=d[Y,X]
        color=abs(image[Y,X].astype('int16')-image[yy,xx,None]).max(2)
        use=(values>0)&(color<32)&inside
        design=np.stack((np.ones_like(dx),dx,dy),axis=1).astype(float)
        weighted=design.T[None]*use[:,None,:]
        sol=np.linalg.solve(weighted@design+1e-6*np.eye(3),weighted@values[:,:,None])[:,:,0]
        err=abs(sol@design.T-values)
        ok=(use.sum(1)>=12)&((err*use).sum(1)<.55*use.sum(1))&(np.linalg.norm(sol[:,1:],axis=1)<.35)
        for sign in (dx,-dx,dy,-dy):
            ok &= ((sign>0)&use).sum(1)>=3
        ok &= (sol[:,0]>0)&(sol[:,0]<=d.max())
        result[yy[ok],xx[ok]]=sol[ok,0]
    return result


def reconstruct(left,images,cam):
    records=[]
    best=np.zeros(left.shape[:2],np.float32)
    cost=np.full_like(best,1000)
    chosen=np.zeros(best.shape,'uint8')
    first=None
    corroboration=[]
    for role,im in images:
        for normalized in (False,True):
            d,c=match(left,im,cam['ndisp'],normalized)
            c[d+cam['doffs']<=1]=1000
            if first is None:
                first=np.where(c<1000,d,0)
            # Keep a good correspondence unless the alternative has a clear margin.
            use=(c+3<cost)&((cost>25)|(abs(best-d)<1.5)|(c<.52*cost))
            if role=='right':
                corroboration.append(d)
                if not normalized and len(images)>1:
                    use |= (c<22)&(abs(best-d)>1.5)
            best[use]=d[use]
            cost[use]=c[use]
            chosen[use]=len(records)+1
            records.append(dict(role=role,method='local_contrast' if normalized else 'gray',
                                valid=float((c<1000).mean()),changed=int(use.sum())))
            if (cost<14).mean()>.92 and (cost<1000).mean()>.97:
                break
    # Treat competing depth layers as unknown, especially at occlusions.
    # A changed-light estimate which lacks any matched witness needs a tighter gate.
    if len(corroboration)==2:
        a,b=corroboration
        conflict=(a>0)&(b>0)&(abs(a-b)>2)
        unmatched=(a==0)&(b==0)&(cost>15)
        reject=conflict|unmatched
        best[reject]=0
        chosen[reject]=0
    for i,r in enumerate(records,1):
        r['retained']=int((chosen==i).sum())
    result=fill_planes(best,left)
    return first,result,chosen,dict(attempts=records,initial_coverage=float((first>0).mean()),
               consistency_coverage=float((best>0).mean()),plane_filled=int(((result>0)&(best==0)).sum()),
               coverage=float((result>0).mean()))


def parts(d,cam):
    """Identify supported planar patches, then split residual depth layers."""
    y,x=np.indices(d.shape,dtype=np.float32)
    h,w=d.shape
    z=np.divide(cam['fx']*cam['baseline_m'],d+cam['doffs'],out=np.zeros_like(d),where=d>0)
    valid=d>0
    rng=np.random.default_rng(41)
    labels=np.zeros_like(d,'uint8')
    info=[]
    for _ in range(5):
        iy,ix=np.nonzero(valid)
        if len(ix)<.07*d.size:
            break
        ids=rng.choice(len(ix),min(4000,len(ix)),replace=False)
        A=np.column_stack((ix[ids]/w,iy[ids]/h,np.ones(len(ids))))
        b=d[iy[ids],ix[ids]]
        triples=rng.integers(0,len(ids),(160,3))
        keep=abs(np.linalg.det(A[triples]))>.03
        if not keep.any():break
        solves=np.linalg.solve(A[triples[keep]],b[triples[keep],None])[:,:,0]
        scores=(abs(A@solves.T-b[:,None])<.85).sum(0)
        coeff=solves[scores.argmax()]
        close=abs(A@coeff-b)<.85
        if close.sum()<100:break
        coeff=np.linalg.lstsq(A[close],b[close],rcond=None)[0]
        raw=np.abs(x*coeff[0]/w+y*coeff[1]/h+coeff[2]-d)<1.1
        mask=raw & valid
        # Do not swallow an entire smoothly curved surface with a single plane.
        core=cv.blur(mask.astype('float32'),(11,11))>.73
        patch=mask & (cv.dilate(core.astype('uint8'),np.ones((7,7),'uint8'))>0)
        if patch.sum()<.035*d.size:break
        valid[patch]=False
        labels[patch]=len(info)+1
        normal=np.array([coeff[0]*cam['fx']/w,coeff[1]*cam['fx']/h,
                         coeff[2]+cam['doffs']+coeff[0]*cam['cx']/w+coeff[1]*cam['cy']/h])
        normal/=np.linalg.norm(normal)
        role='support candidate' if normal[1]>.55 else ('backdrop candidate' if normal[2]>.88 else 'inclined surface')
        info.append(dict(role=role,pixels=int(patch.sum()),median_m=float(np.median(z[patch])),
                         plane_normal_camera=normal.tolist(),disparity_plane=coeff.tolist()))
    if valid.any():
        limits=np.quantile(z[valid],[.333,.667])
        bins=np.searchsorted(limits,z)
        for i,role in enumerate(('near structure','middle structure','far structure')):
            mask=valid & (bins==i)
            if mask.any():
                labels[mask]=len(info)+1
                info.append(dict(role=role,pixels=int(mask.sum()),median_m=float(np.median(z[mask]))))
    return z,labels,info


def refine(d,labels,info):
    """Remove stereo stair steps without bridging depth or fabricating support."""
    y,x=np.indices(d.shape,dtype='float32')
    h,w=d.shape
    # Smooth quantization noise inside layers. Preserve the original missing mask.
    candidate=cv.bilateralFilter(d,11,1.15,2.7)
    candidate=np.where((d>0)&(abs(candidate-d)<.65),candidate,d)
    for i,region in enumerate(info,1):
        if 'disparity_plane' not in region:continue
        a,b,c=region['disparity_plane']
        fitted=a*x/w+b*y/h+c
        keep=(labels==i)&(abs(fitted-d)<1.05)
        candidate[keep]=.94*fitted[keep]+.06*candidate[keep]
    return candidate.astype('float32')
