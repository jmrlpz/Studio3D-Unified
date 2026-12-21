"""Rotating marker, changing face and partial/complete occlusion; original controlled transfer."""
import json,sys,subprocess
from pathlib import Path
import cv2 as cv
import numpy as np


def make(out,seed=51):
    out.mkdir(parents=True,exist_ok=False);rng=np.random.default_rng(seed)
    w,h=304,180;n=101
    base=cv.resize(rng.integers(35,95,(16,35,3),np.uint8),(w,h),interpolation=cv.INTER_CUBIC)
    shape=np.full((41,41,3),(42,50,205) if seed==51 else (45,175,133),np.uint8)
    for _ in range(34):
        x,y=rng.integers(2,39,2);f=rng.uniform(.42,1.13)
        cv.line(shape,(x,y),(x+3,y-1),tuple(np.clip(shape[0,0]*f,0,255).astype(int).tolist()),2,cv.LINE_AA)
    cv.ellipse(shape,(20,20),(18,12),-17,100,330,tuple((shape[0,0]*.44).astype(int).tolist()),2)
    cv.line(shape,(13,20),(25,17),tuple((shape[0,0]*.58).astype(int).tolist()),3,cv.LINE_AA)
    mask=np.zeros((41,41),np.uint8);cv.ellipse(mask,(20,20),(17,13),-12,0,360,255,-1,cv.LINE_AA)
    truth=[]
    proc=subprocess.Popen(['ffmpeg','-v','error','-nostdin','-f','rawvideo','-pix_fmt','bgr24','-s',f'{w}x{h}','-r','25',
        '-i','-','-an','-threads','2','-c:v','libx264','-crf','15','-pix_fmt','yuv420p','-n',str(out/'clip.mp4')],stdin=subprocess.PIPE)
    try:
        for i in range(n):
            x=round(58+i*1.6);y=round(90+16*np.sin(i*.09+int(seed!=51)))
            im=np.roll(base,round(4*np.sin(i*.06)),axis=1).copy()
            cv.circle(im,(253-((i*3)//14),119),11,tuple(shape[0,0].astype(int).tolist()),-1,cv.LINE_AA)
            show=not 46<=i<=53
            if show:
                mat=cv.getRotationMatrix2D((20,20),i*3.1,1)
                col=cv.warpAffine(shape,mat,(41,41));a=cv.warpAffine(mask,mat,(41,41))[:,:,None]/255
                area=im[y-20:y+21,x-20:x+21]
                area[:]=col*a+area*(1-a)
                if 18<=i<=29 or 71<=i<=79:
                    cv.line(im,(x+5,y-12),(x+10,y+16),(84,91,81),4,cv.LINE_AA)
            truth.append(dict(frame=i,xy=[x,y],visible=show))
            proc.stdin.write(im.tobytes())
    finally:proc.stdin.close()
    assert proc.wait()==0
    (out/'truth.json').write_text(json.dumps(dict(rows=truth,w=w,h=h,seed=seed)))
    (out/'anchor.json').write_text(json.dumps([truth[0]['xy'][0]/w,truth[0]['xy'][1]/h]))


if __name__=='__main__':make(Path(sys.argv[1]),int(sys.argv[2]))
