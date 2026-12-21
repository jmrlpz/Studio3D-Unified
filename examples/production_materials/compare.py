"""Independent evaluator for native_study.py; no access to hidden metrics by the solver."""
import argparse,json,sys
from pathlib import Path
import numpy as np
from PIL import Image,ImageOps,ImageDraw
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from studio3d.plate_material import srgb_decode,srgb_encode,pix
def im(p):return np.asarray(Image.open(p).convert('RGB'),dtype='float32')/255
def dump(d,p):p.write_text(json.dumps(d,indent=2))
def unit(a):return a/np.maximum(np.linalg.norm(a,axis=2,keepdims=True),1e-9)
def prepared(where,raw,transfer):
    where.mkdir(exist_ok=True,parents=True)
    (where/'metric-width.txt').write_text(str((2. if transfer else 2.4)*400/1024))
    crop=(229,171,629,571) if not transfer else (449,506,849,906)
    for key,name in [('diff','diffuse'),('nor_gl','normal')]:
        with Image.open(next(raw.glob('*_'+key+'_1k.jpg'))) as read:
            read.crop(crop).resize((256,256),Image.Resampling.LANCZOS).save(where/f'truth-{name}.png')
def naive(run):
    j=json.loads((run/'inputs'/'capture.json').read_text());ref=srgb_decode(im(run/'inputs'/'input-0.png'))
    x,y,X,Y=j['reference_box'];flat=np.median(ref[y:Y,x:X].reshape(-1,3),axis=0);a,b,c,d=j['roi']
    rgb=ref[b:d,a:c]*np.array(j['neutral_reflectance_linear'])/flat
    Image.fromarray(pix(srgb_encode(rgb))).save(run/'naive.png')
def metrics(run):
    target=srgb_decode(im(run/'truth'/'truth-diffuse.png'));nt=unit(2*im(run/'truth'/'truth-normal.png')-1)
    report={}
    for mode in ['naive','least','fit']:
        if mode=='naive':
            color=srgb_decode(im(run/'naive.png'));n=np.zeros_like(nt);n[:,:,2]=1;mask=np.ones(n.shape[:2],bool)
        else:
            color=srgb_decode(im(run/mode/'diffuse.png'));n=unit(2*im(run/mode/'normal-gl.png')-1)
            mask=np.asarray(Image.open(run/mode/'supported.png'))>0
        deg=np.arccos(np.clip((n*nt).sum(2),-1,1))*180/np.pi
        err=np.abs(color-target).mean(2)
        data=dict(coverage=float(mask.mean()),within15_whole=float(((deg<=15)&mask).mean()),median_deg_supported=float(np.median(deg[mask])) if mask.any() else None,
                  linear_mae_supported=float(err[mask].mean()) if mask.any() else None,
                  whole_linear_mae_fallback=float(np.abs(np.where(mask[:,:,None],color,[.18,.17,.15])-target).mean()))
        reports={}
        for v in ['held-left','held-rake','held-quarter']:
            ref=im(run/'views-true'/(v+'.png'));cand=im(run/('views-'+mode)/(v+'.png'))
            # Ground-truth image ROI visible native subject; omit external neutral chart and black background.
            inside=(ref.max(2)>.025);inside[:,:16]=False
            de=np.abs(cand-ref).mean(2)
            reports[v]={'eligible_pixels':int(inside.sum()),'display_mae':float(de[inside].mean()),'linear_mae':float(np.abs(srgb_decode(cand)-srgb_decode(ref))[inside].mean())}
        data['held']=reports;report[mode]=data
    dump(report,run/'scores.json')
    rows=['held-left','held-rake','held-quarter']
    cols=['true','naive','least','fit'];board=Image.new('RGB',(4*288,3*310),'#222327');draw=ImageDraw.Draw(board)
    for ii,v in enumerate(rows):
        for jj,mode in enumerate(cols):
            board.paste(Image.open(run/('views-'+mode)/(v+'.png')).convert('RGB'),(jj*288,ii*310+21))
            draw.text((jj*288+4,ii*310+4),f'{v} / {mode}',fill='#ffffff')
    board.save(run/'matched-native.jpg',quality=91)
    print(json.dumps(report))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['prepare','naive','score']);p.add_argument('run',type=Path);p.add_argument('--raw',type=Path);p.add_argument('--transfer',action='store_true');a=p.parse_args()
    if a.mode=='prepare':prepared(a.run/'truth',a.raw,a.transfer)
    elif a.mode=='naive':naive(a.run)
    else:metrics(a.run)

