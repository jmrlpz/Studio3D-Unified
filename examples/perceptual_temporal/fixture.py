"""Original controlled harbor float/marker stimulus, two moving subjects, no third-party artwork."""
import argparse,json,math,subprocess,tempfile
from pathlib import Path
import numpy as np
import cv2 as cv


def background(rng,h,w,palette,variant):
    yy,xx=np.mgrid[:h,:w]; field=np.zeros((h,w),np.float32)
    for d,amp in [(12,13),(33,9),(95,4)]:
        small=rng.normal(size=(max(2,h//d),max(2,w//d))).astype(np.float32)
        field+=amp*cv.resize(small,(w,h),interpolation=cv.INTER_CUBIC)
    field+=4*np.sin(yy*.16+np.sin(xx*.04))
    im=np.uint8(np.clip(np.array(palette)[None,None,:]+field[:,:,None]+yy[:,:,None]*.10,0,255))
    for i in range(95):
        x=int(rng.integers(w));y=int(rng.integers(h))
        shade=tuple(int(n) for n in np.clip(np.asarray(palette)+rng.uniform(-45,45),0,255))
        cv.line(im,(x,y),(x+int(rng.integers(2,27)),y+int(rng.integers(-2,4))),shade,1,cv.LINE_AA)
    return im


def tag(im,x,y,k,seed,clone=False):
    # A textured curved float with rim, brass fastening and directional worn paint.
    col=[(53,114,189),(155,143,56)][k]
    cv.ellipse(im,(x,y+5),(19,8),-9,0,360,(34,48,53),-1,cv.LINE_AA)
    cv.ellipse(im,(x,y),(17,12),-9,0,360,(35,48,56),-1,cv.LINE_AA)
    cv.ellipse(im,(x,y-1),(16,11),-9,0,360,col,-1,cv.LINE_AA)
    cv.ellipse(im,(x-3,y-4),(11,3),-12,185,343,tuple(min(255,v+46) for v in col),2,cv.LINE_AA)
    cv.line(im,(x-9,y+4),(x+9,y+1),(46,65,66),2,cv.LINE_AA)
    r=np.random.default_rng(seed+900*k)
    for a in range(20):
        u,v=r.integers(-9,10),r.integers(-6,7)
        cv.circle(im,(x+int(u),y+int(v)),1,tuple(int(n) for n in np.clip(np.array(col)+r.uniform(-28,35),0,255)),-1,cv.LINE_AA)
    cv.circle(im,(x,y),4,(177,192,194),-1,cv.LINE_AA)
    cv.circle(im,(x,y),2,(64,72,74),-1,cv.LINE_AA)
    if k:cv.line(im,(x+4,y-5),(x+9,y+4),(193,191,121),2,cv.LINE_AA)
    else:cv.line(im,(x-7,y+4),(x-11,y-4),(215,166,100),2,cv.LINE_AA)


def make(out,seed):
    out.mkdir(parents=True,exist_ok=False);rng=np.random.default_rng(seed);h,w=200,352
    variant=seed!=37
    bgs=[background(rng,h+24,w+48,p,variant) for p in ((48,74,90),(99,74,57))]
    rows=[];names=['float','marker']; n=103 if not variant else 114;cut=61 if not variant else 70
    with tempfile.TemporaryDirectory(dir=out) as td:
        td=Path(td); listings=['ffconcat version 1.0']; t=0.
        for i in range(n):
            shot=int(i>=cut);j=i-shot*cut
            offx=int(17+8*math.sin(i*.11));offy=int(7+5*math.cos(.09*i))
            im=bgs[shot][offy:offy+h,offx:offx+w].copy()
            pos=[(int(57+2.65*j+15*math.sin(j*.11)),int(95+20*math.sin(j*.080+variant))),
                 (int(260-1.48*j),int(125+11*math.cos(j*.105)))]
            if shot:pos=[(w-1-x,int(y-33)) for x,y in pos]
            if variant:pos=[(x,int(y+6*math.sin(i*.15+1))) for x,y in pos]
            hidden0=(24<=i<=34) or (cut+11<=i<=cut+16);hidden1=43<=i<=51
            for k,(x,y) in enumerate(pos):
                if (hidden0,hidden1)[k]:continue
                tag(im,x,y,k,seed)
            # Distractor uses the same small central pin, but different pigment/outer construction.
            if i>15:
                dx,dy=((112+int(8*math.sin(i*.17)),97) if not shot else (167,64))
                if all(math.hypot(x-dx,y-dy)>34 for x,y in pos):
                    cv.circle(im,(dx,dy),11,(96,101,95),-1,cv.LINE_AA)
                    cv.circle(im,(dx,dy),4,(177,192,194),-1,cv.LINE_AA);cv.circle(im,(dx,dy),2,(64,72,74),-1,cv.LINE_AA)
            if i%17==8:im=cv.GaussianBlur(im,(3,3),.65)
            gain=(.98+.055*math.sin(.14*i))*(1.07 if shot else 1)
            im=np.uint8(np.clip(im.astype(float)*gain,0,255))
            cv.imwrite(str(td/f'{i:03}.png'),im)
            dt=(.04,.04,.08,.04,.08,.12,.04)[(i+(1 if variant else 0))%7]
            listings += [f"file '{i:03}.png'",f'duration {dt:.6f}']
            rows.append(dict(frame=i,seconds=round(t,6),subjects={k:dict(xy=[x,y],visible=not (hidden0,hidden1)[q]) for q,(k,(x,y)) in enumerate(zip(names,pos))}));t+=dt
        (td/'v.txt').write_text('\n'.join(listings)+'\n',encoding='utf8')
        subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-nostdin','-f','concat','-safe','1','-i',str(td/'v.txt'),
              '-fps_mode','vfr','-c:v','libx264','-threads','2','-crf','16','-pix_fmt','yuv420p','-n',str(out/'clip.mp4')],check=True)
    data=dict(width=w,height=h,cut=cut,seed=seed,rows=rows)
    (out/'answer-key.json').write_text(json.dumps(data),encoding='utf8')
    (out/'anchors.json').write_text(json.dumps({k:[v['xy'][0]/w,v['xy'][1]/h] for k,v in rows[0]['subjects'].items()}),encoding='utf8')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('out',type=Path);parser.add_argument('--seed',type=int,default=37)
    a=parser.parse_args();make(a.out,a.seed)
