"""Independent forward-projection stress plate: near solid, far wall, and two real openings."""
import json,sys
from pathlib import Path
import cv2 as cv
import numpy as np
from PIL import Image

def build(out):
    out.mkdir(parents=True,exist_ok=False)
    w,h=800,320;near=286;far=32
    y,x=np.indices((h,w))
    fg=((x-545)**2/200**2+(y-162)**2/123**2<1)&~(((x-523)**2/43**2+(y-160)**2/62**2<1)|((x-645)**2/21**2+(y-181)**2/70**2<1))
    rng=np.random.default_rng(872993)
    def tex():
        small=rng.uniform(40,190,(65,190,3)).astype('uint8')
        base=cv.resize(small,(w+near,h),interpolation=cv.INTER_CUBIC).astype(float)
        return np.uint8(np.clip(base+rng.normal(0,11,base.shape),0,255))
    t0,t1=tex(),tex()
    l=t0[:,0:w].copy();r=t0[:,far:w+far].copy()
    l[fg]=t1[:,0:w][fg]; ry,rx=np.where(fg&(x>=near))
    r[ry,rx-near]=t1[ry,rx]
    Image.fromarray(l).save(out/'left.png');Image.fromarray(r).save(out/'right.png')
    (out/'camera.json').write_text(json.dumps(dict(width=w,height=h,fx=1250,cx=399.5,cy=159.5,baseline_m=.40,doffs=0,ndisp=320)))
    # Truth kept outside the runtime input directory.
    truth=np.where(fg,near,far).astype('float32')
    np.save(out.parent/'wide-truth.npy',truth)
if __name__=='__main__':build(Path(sys.argv[1]))

