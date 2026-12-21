"""Landmark handoff from an observed rectified stereo surface. All axes explicit."""
from pathlib import Path
import math
import numpy as np
from .base import read,require
from .recovery_witness import CLASSES


def sample_landmarks(project, landmarks, camera_to_world=None):
    """Sample working-image pixel centers. Missing/edge/plane-only data are held."""
    p=Path(project)
    c=read(p/'scene.json')['camera']
    require(isinstance(landmarks,dict) and 1<=len(landmarks)<=2048,'Expected named working-image landmarks')
    tf=None
    if camera_to_world is not None:
        tf=np.asarray(camera_to_world,dtype=float)
        require(tf.shape==(4,4) and np.isfinite(tf).all() and np.allclose(tf[3],[0,0,0,1]) and
                np.allclose(tf[:3,:3].T@tf[:3,:3],np.eye(3),atol=1e-6) and
                abs(np.linalg.det(tf[:3,:3])-1)<1e-6,'Expected right-handed rigid camera-to-world matrix')
    d=np.load(p/'disparity.npy',allow_pickle=False)
    k=np.load(p/'support-class.npy',allow_pickle=False)
    require(d.shape==k.shape==(c['height'],c['width']),'Mismatching working rasters')
    with np.load(p/'surfaces.npz',allow_pickle=False) as f: rgb=f['colors']
    require(rgb.shape==(*d.shape,3),'Mismatching stereo appearance raster')
    labels={v:n for n,v in CLASSES.items()}
    obs={}
    for name,uv in landmarks.items():
        require(isinstance(name,str) and len(name)<=96 and isinstance(uv,(tuple,list)) and len(uv)==2 and
                all(type(v) in (int,float) and math.isfinite(v) for v in uv),'Expected finite working-image (u,v)')
        x,y=map(int,np.rint(uv)); out=dict(pixel=list(uv),status='hold')
        obs[name]=out
        if not(2<=x<d.shape[1]-2 and 2<=y<d.shape[0]-2):
            out['reason']='outside interior';continue
        cls=int(k[y,x]); out['support']=labels.get(cls,'unknown')
        if cls not in (1,3,4,5):
            out['reason']='unmeasured or planar-only';continue
        if np.std(rgb[y-1:y+2,x-1:x+2].astype(float),axis=(0,1)).max()<2:
            out['reason']='untextured local support';continue
        loc=d[y-2:y+3,x-2:x+3]
        near=(k[y-2:y+3,x-2:x+3]>0)&(k[y-2:y+3,x-2:x+3]!=2)
        if near.sum()<18 or np.ptp(loc[near])>1.0:
            out['reason']='discontinuous/unsupported neighborhood';continue
        disp=float(d[y,x]); den=disp+c['doffs']
        if not den>1: out['reason']='nonpositive depth';continue
        z=c['fx']*c['baseline_m']/den
        pt=[(x-c['cx'])*z/c['fx'],(y-c['cy'])*z/c['fx'],z]
        out.update(status='observed',sampled_pixel=[x,y],camera_xyz_m=pt,disparity_px=disp,
                   depth_sensitivity_m_per_px=z/den,
                   neighborhood_spread_px=float(np.ptp(loc[near])))
        if tf is not None: out['world_xyz_m']=(tf@np.array([*pt,1]))[:3].tolist()
    return dict(schema='studio3d.metric_landmarks.v1',unit='m',camera_axes='right, down, forward',
                source_raster=[c['width'],c['height']],camera_to_world=camera_to_world,
                uncertainty='Local disparity sensitivity; excludes calibration and semantic point error.',
                landmarks=obs)



def main():
    import argparse
    from .base import root_dir,write
    ap=argparse.ArgumentParser(description='Acquire individually supported metric landmarks from a stereo recover report.')
    ap.add_argument('--project',required=True,type=Path)
    ap.add_argument('--request',required=True,type=Path)
    ap.add_argument('--out',required=True,type=Path)
    ns=ap.parse_args()
    dest=root_dir(ns.out); require(not dest.exists(),'Use a fresh output file')
    spec=read(root_dir(ns.request))
    require(isinstance(spec,dict) and set(spec)<= {'pixels','camera_to_world'} and 'pixels' in spec,'Provide pixels and optional camera_to_world')
    result=sample_landmarks(root_dir(ns.project),spec['pixels'],spec.get('camera_to_world'))
    write(dest,result)

if __name__=='__main__':
    main()
