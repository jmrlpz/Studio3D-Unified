"""Conservative affine correction for a near-planar specimen with measured fiducials.

This is not 3D registration or automatic feature detection. Marker identity/order must be
established by the capture system. At least three independent checks reserved before fitting.
"""
import numpy as np
from PIL import Image

def align(image,reference_points,observed_points,boxes):
    h,w=image.height,image.width
    p=np.asarray(reference_points,dtype=float);q=np.asarray(observed_points,dtype=float)
    def valid(a):return a.ndim==2 and a.shape[1]==2 and 9<=len(a)<=96 and np.isfinite(a).all() and (a>=0).all() and (a<np.array([w,h])).all()
    if not valid(p) or not valid(q) or p.shape!=q.shape:raise ValueError('Provide matching, ordered, finite fiducial x/y pairs')
    test=np.arange(len(p))%3==1;train=~test
    if (any(len(np.unique(a,axis=0))!=len(a) for a in (p,q)) or
        any(np.min(np.ptp(p[ind],axis=0)/[w,h])<.25 or
            np.linalg.matrix_rank(p[ind]-p[ind].mean(0))<2 for ind in (train,test))):
        raise ValueError('Training and independent fiducials must span both image dimensions')
    X=np.column_stack((p,np.ones(len(p))))
    B,res,rank,_=np.linalg.lstsq(X[train],q[train],rcond=None)
    if rank!=3:raise ValueError('Degenerate fiducial configuration')
    predicted=X@B
    error=np.linalg.norm(predicted-q,axis=1)
    # No unseen warp at unsampled margins: cap local scale and maximal displacement for all corners.
    c=np.array([[0,0],[w-1,0],[0,h-1],[w-1,h-1]],float)
    offs=(np.c_[c,np.ones(4)]@B)-c
    sv=np.linalg.svd(B[:2],compute_uv=False)
    if np.linalg.det(B[:2])<=0 or not np.all((sv>.96)&(sv<1.04)) or np.linalg.norm(offs,axis=1).max()>16:
        raise ValueError('Fiducial camera drift is too large: reacquire the fixed rig')
    if np.max(error[train])>1.0 or np.max(error[test])>1.0:
        raise ValueError('Fiducial registration failed withheld error: reacquire or use a geometric reconstruction workflow')
    for x0,y0,x1,y1 in boxes:
        a=np.array([[x0,y0,1],[x1-1,y0,1],[x0,y1-1,1],[x1-1,y1-1,1]],float)@B
        if (a<-.001).any() or (a>(np.array([w-1,h-1])+.001)).any():raise ValueError('Registered ROI or calibration target leaves original frame')
    # Pillow transforms output-to-input. Points are pixel centers; PIL's affine basis uses corner coordinates.
    A=B.T.copy();A[:,2]+=[.5,.5]-A[:,:2]@np.array([.5,.5])
    A[np.abs(A)<1e-10]=0
    A[np.abs(A-np.rint(A))<1e-10]=np.rint(A[np.abs(A-np.rint(A))<1e-10])
    result=image.transform((w,h),Image.Transform.AFFINE,A.ravel(),resample=Image.Resampling.BILINEAR)
    return result,{'method':'bounded planar affine from supplied fiducials','training':int(train.sum()),'held':int(test.sum()),'max_held_px':float(max(error[test])),'max_corner_drift_px':float(np.linalg.norm(offs,axis=1).max())}

