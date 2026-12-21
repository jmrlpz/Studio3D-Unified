"""Manufactured calibrated *observation* of a pointed archivolt gauge, not scene content.

Two camera centers independently ray-intersect world-coordinate annulus and
a background plane. The test probes the ring centerline, not an ambiguous void edge.
"""
import json,sys
from pathlib import Path
import numpy as np
import cv2 as cv
from PIL import Image

def build(dst):
    dst.mkdir(parents=True,exist_ok=False)
    scale=1.5; w,h=1200,900; f=900.;cx=(399.5+.5)*scale-.5;cy=(309.5+.5)*scale-.5
    cam=dict(width=w,height=h,fx=f,cx=cx,cy=cy,baseline_m=.18,doffs=0,ndisp=64)
    (dst/'camera.json').write_text(json.dumps(cam))
    v,u=np.indices((h,w),dtype='float32')
    def texture(seed,x,z):
        rng=np.random.default_rng(seed)
        tile=rng.normal(120,42,(887,1109)).clip(0,255).astype('uint8')
        fine=cv.remap(tile,np.mod(x*95,1108).astype('float32'),np.mod(z*95,886).astype('float32'),cv.INTER_LINEAR)
        coarse=cv.remap(tile,np.mod(x*20,1108).astype('float32'),np.mod(z*20,886).astype('float32'),cv.INTER_LINEAR)
        return ((.62*fine+.38*coarse).clip(0,255)).astype('uint8')
    for name,camx in [('left',0.),('right',.18)]:
        x=camx+(u-cx)/f*6; z=1.5-(v-cy)/f*6
        xb=camx+(u-cx)/f*10;zb=1.5-(v-cy)/f*10
        a=1.2;rise=1.75;c=(rise**2-a**2)/(2*a);rad=c+a
        sd=np.where(z<=2.1,abs(x)-a,np.hypot(abs(x)+c,z-2.1)-rad)
        ring=(abs(sd)<.125)&(z>-.2)
        # Outside the useful feature there is a real low-texture blank wall.
        bk=texture(27,xb,zb)
        bk[(xb>2.8)&(zb>-.2)&(zb<3.5)]=85
        rock=texture(51,x,z)
        col=np.where(ring,rock,bk*.62).astype('uint8')
        Image.fromarray(np.repeat(col[:,:,None],3,axis=2)).save(dst/(name+'.png'))
    def uv(x,z): return [399.5+x*100,309.5-(z-1.5)*100]
    request=dict(pixels={'spring_left':uv(-1.2,2.1),'spring_right':uv(1.2,2.1),
                         'crown':uv(0,3.85),'occluding_edge':uv(1.325,1.0),
                         'blank_wall':[710,300],'outside':[-10,3]},
                 camera_to_world=[[1,0,0,0],[0,0,1,-6],[0,-1,0,1.5],[0,0,0,1]])
    (dst/'landmarks.json').write_text(json.dumps(request,indent=2))

if __name__=='__main__':build(Path(sys.argv[1]))

