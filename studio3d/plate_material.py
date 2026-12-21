"""Recover conditional diffuse reflectance and tangent-space normals of registered surface plates.

Offline optional NumPy/Pillow. No material classification, BRDF, absolute height, unseen
texture or automatic registration is inferred. Use `python -m studio3d.plate_material --help`.
"""
from pathlib import Path
import argparse
import itertools
import json
import numpy as np
from PIL import Image

LUMA=np.array([.2126,.7152,.0722])
def srgb_decode(x):
    return np.where(x<=.04045,x/12.92,((x+.055)/1.055)**2.4)
def srgb_encode(x):
    return np.where(x<=.0031308,12.92*x,1.055*np.maximum(x,0)**(1/2.4)-.055)
def pix(x):
    return np.rint(np.clip(x,0,1)*255).astype('uint8')
def demand(value,problem):
    if not value: raise ValueError(problem)

def solve(stack, lights, usable, method='consensus', tile=2048):
    """Inputs: F,H,W,RGB linear gain-normalized observations; F,3 known unit vectors;
    F,H,W validity; +X right,+Y plate-up,+Z outward. Return RGB, normal, mask, votes.
    Unknown output RGB is zero and normal neutral. The mask is required by consumers."""
    f,h,w,c=stack.shape
    demand(c==3 and 6<=f<=12 and usable.shape==(f,h,w) and lights.shape==(f,3),'Need 6..12 registered RGB observations and matching directions')
    demand(np.isfinite(stack).all() and np.isfinite(lights).all() and np.allclose(np.linalg.norm(lights,axis=1),1,atol=.001),'Nonfinite samples or invalid unit direction')
    demand(np.linalg.cond(lights)<12 and np.all(lights[:,2]>.12),'Light rig is not sufficiently diverse or accessible from the surface')
    demand(method in ['consensus','least-squares'],'Unknown method')
    need=max(5,(f+1)//2+1)
    triplets=[]
    for ids in itertools.combinations(range(f),3):
        d=lights[list(ids)]
        if np.linalg.cond(d)<6.5: triplets.append((list(ids),np.linalg.inv(d)))
    demand(triplets,'No well-conditioned directional triplet')
    rgb=np.zeros((h*w,3),np.float32); normals=np.zeros_like(rgb);normals[:,2]=1
    mask=np.zeros(h*w,bool);votes=np.zeros(h*w,np.uint8)
    values=stack.reshape(f,-1,3); active=usable.reshape(f,-1)
    for start in range(0,h*w,tile):
        sl=slice(start,min(start+tile,h*w));obs=values[:,sl];v=active[:,sl].copy()
        y=obs@LUMA; tol=.004+.072*np.maximum(y,.012)
        v &= y>.0025
        if method=='least-squares':
            wt=v.copy()
        else:
            size=y.shape[1]; best=np.full(size,-1e4);wt=np.zeros_like(v);alt=np.zeros(size,bool); best_n=np.zeros((size,3))
            for ids,inv in triplets:
                g=inv@y[ids];pred=lights@g
                ng=np.linalg.norm(g,axis=0); nn=(g/np.maximum(ng,1e-9)).T
                eligible=v[ids].all(axis=0)&(nn[:,2]>.12)&(ng<1.1)
                residual=np.abs(y-pred)/tol;inside=(residual<1)&(pred>.001)&v
                cnt=inside.sum(0)
                score=cnt+(.49*(np.maximum(0,1-residual)*inside).sum(0)/np.maximum(cnt,1))
                # Tied consensus groups with drastically different surface normals are ambiguous.
                comparable=(np.floor(best)==cnt)&eligible&(cnt>=need)
                alt|=comparable&(np.einsum('ij,ij->i',best_n,nn)<.9)
                winner=eligible&(score>best)
                alt[winner&(cnt>np.floor(best))]=False
                best[winner]=score[winner];best_n[winner]=nn[winner];wt[:,winner]=inside[:,winner]
        # Solve all pixels in the chosen consensus set by weighted least squares.
        gram=np.einsum('fp,fi,fj->pij',wt,lights,lights)
        eig=np.linalg.eigvalsh(gram);ok=(wt.sum(0)>=need)&(eig[:,0]>.045*np.maximum(eig[:,2],1e-8))
        rhs=np.einsum('fp,fp,fi->pi',wt,y,lights)
        g=np.linalg.solve(gram+np.eye(3)*1e-8,rhs[:,:,None])[:,:,0]
        n=g/np.maximum(np.linalg.norm(g,axis=1,keepdims=True),1e-8)
        dot=lights@n.T; supported=wt&(dot>.08)
        ratio=obs/np.maximum(.08,dot)[:,:,None]
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter('ignore',RuntimeWarning)
            col=np.nanmedian(np.where(supported[:,:,None],ratio,np.nan),axis=0)
        cnt=supported.sum(0)
        ok&=(cnt>=need)&(n[:,2]>.12)&np.isfinite(col).all(1)&(col.max(1)<=1.025)
        if method=='consensus':
            ok&=~alt
        rgb[sl]=np.where(ok[:,None],np.clip(np.nan_to_num(col),0,1),0)
        normals[sl]=np.where(ok[:,None],n,[0,0,1]); mask[sl]=ok; votes[sl]=cnt
    return rgb.reshape(h,w,3),normals.reshape(h,w,3),mask.reshape(h,w),votes.reshape(h,w)

def box(shape,xy):
    H,W=shape
    demand(isinstance(xy,list) and len(xy)==4 and all(type(i) is int for i in xy),'Boxes are integer left,top,right,bottom (exclusive)')
    a,b,c,d=xy;demand(0<=a<c<=W and 0<=b<d<=H,'Box outside frame')
    return (slice(b,d),slice(a,c))

def recover(jobfile,out,method='consensus',suggest_normals=False):
    jobfile=Path(jobfile).resolve(); out=Path(out).resolve()
    want=json.loads(jobfile.read_text(encoding='utf-8-sig'))
    assert_cond=want.get('registration',{})
    regkind=assert_cond.get('kind')
    demand(regkind in ('fixed-calibrated-rig','planar-fiducials') and bool(assert_cond.get('evidence')),'Supply a fixed calibrated rig and registration evidence; do not fit moving shots')
    frames=want['frames'];demand(6<=len(frames)<=12,'Capture six to twelve independent light directions')
    demand(want.get('encoding')=='sRGB' and want.get('response')=='linear-exposure-no-tone-map','Expected standard sRGB encoding of a linear exposure, no tone mapping')
    physical=want.get('size_metres'); demand(isinstance(physical,list) and len(physical)==2 and all(type(x) in (float,int) and np.isfinite(x) and x>0 for x in physical),'Declare measured plate width/height in metres')
    refl=np.asarray(want['neutral_reflectance_linear'],dtype=float)
    demand(refl.shape==(3,) and np.isfinite(refl).all() and np.all((refl>.02)&(refl<.9)),'Need measured linear RGB reference tile')
    stack=[];valid=[];dirs=[];stats=[];tokens=set();shape=None
    for fr in frames:
        path=(jobfile.parent/fr['image']).resolve()
        demand(path.is_relative_to(jobfile.parent),'Image outside capture folder')
        with Image.open(path) as pic:
            demand(pic.width*pic.height<=4_194_304 and pic.mode in ('RGB','RGBA'),'Expected RGB PNG <=4 Mpx')
            image=pic.convert('RGB');alignment=None
            if regkind=='planar-fiducials':
                from .plate_alignment import align
                image,alignment=align(image,assert_cond['reference_points_px'],fr['fiducials_px'],[want['roi'],want['reference_box']])
            arr=np.asarray(image,dtype='float32')/255
        if shape is None: shape=arr.shape[:2]
        demand(arr.shape[:2]==shape,'Dimensions changed')
        region=box(shape,want['roi']); ref=box(shape,want['reference_box'])
        demand(not (max(region[0].start,ref[0].start)<min(region[0].stop,ref[0].stop) and max(region[1].start,ref[1].start)<min(region[1].stop,ref[1].stop)),'Calibration region must not overlap subject')
        tokens.add(fr.get('camera_token'));d=np.asarray(fr['to_light'],dtype=float)
        demand(d.shape==(3,) and d[2]>.12,'Light must be above the calibrated reference plane')
        refimg=srgb_decode(arr[ref]); sample=np.median(refimg.reshape(-1,3),axis=0)
        demand(np.all((sample>.008)&(sample<.93)),'Reference tile is dark or clipped')
        spread=np.median(np.abs(refimg-sample).reshape(-1,3),axis=0)/sample
        demand(np.all(spread<.09),'Reference illumination is nonuniform')
        gain=sample/(refl*d[2]);regionrgb=arr[region]
        demand(regionrgb.shape[0]*regionrgb.shape[1]*len(frames)<=6_291_456,'Light stack ROI exceeds memory budget; downsample together or tile the subject')
        stack.append((srgb_decode(regionrgb)/gain).astype('float32'));valid.append(regionrgb.max(2)<.985);dirs.append(d)
        stats.append({'image':fr['image'],'neutral_gain_rgb':gain.tolist(),'relative_median_absolute_deviation':spread.tolist()})
        if alignment is not None:stats[-1]['registration']=alignment
    demand(regkind=='planar-fiducials' or (len(tokens)==1 and None not in tokens),'Camera identity or pose changed; register again')
    stack=np.stack(stack);dirs=np.stack(dirs);valid=np.stack(valid)
    rgb,n,mask,votes=solve(stack,dirs,valid,method)
    demand(not out.exists(),'Output exists; choose a fresh directory')
    out.mkdir(parents=True)
    Image.fromarray(pix(srgb_encode(rgb))).save(out/'diffuse.png')
    Image.fromarray(pix(n*.5+.5)).save(out/'normal-gl.png')
    Image.fromarray(np.uint8(mask)*255).save(out/'supported.png')
    Image.fromarray(votes).save(out/'inlier-count.png')
    # Compare against each pixel's fitted pigment and normal, not a global darkness threshold.
    shadow=np.zeros(mask.shape,np.uint8)
    for view,light,visible in zip(stack,dirs,valid):
        response=n@light
        predicted=(rgb@LUMA)*response
        shadow+=mask&visible&(response>.18)&(predicted>.012)&((view@LUMA)<.65*predicted)
    rep_shadow=dict(file='shadow-frequency.png',lights=len(frames),affected=int((shadow>0).sum()),
                    interpretation='Raw count of unexpectedly dim lights on supported texels. Persistent shadows remain ambiguous.')
    Image.fromarray(shadow).save(out/'shadow-frequency.png')
    if suggest_normals:
        from .plate_normal_recovery import provisional_normals
        pn,cls=provisional_normals(stack,dirs,valid,n,mask)
        Image.fromarray(pix(pn*.5+.5)).save(out/'review-only-normal.png')
        Image.fromarray(cls).save(out/'review-only-status.png')
    rep=dict(schema='studio3d.diffuse-plate.v1',method=method,size_metres=physical,eligible_pixels=int(mask.size),
             shadow=rep_shadow,supported_pixels=int(mask.sum()),coverage=float(mask.mean()),lights=stats,calibration_evidence=assert_cond['evidence'],
             maps={'diffuse':'diffuse.png','tangent_normal_gl':'normal-gl.png','supported':'supported.png','votes':'inlier-count.png'},
             conventions='diffuse=sRGB of linear conditional reflectance; normal=linear OpenGL +Y; support=0/255; votes=raw count; UV origin lower left',
             limitations=['Registered opaque near-Lambertian patch under known separated directional sources only.','Same exposure response and sufficiently uniform chart illumination required. Fixed-rig mode checks declared camera identity only; planar-fiducial mode tests supplied held markers, not arbitrary parallax.','Persistent multiplicative shadows or ambient light can mimic true reflectance. No BRDF, roughness, metalness, height or hidden geometry is measured.','Normals include observed mesostructure; do not double-apply corresponding mesh-scale shape.','Unsupported texels must not be used as zero reflectance: apply support mask and explicit prior.'])
    if suggest_normals:
        rep['review_only']={'normal':'review-only-normal.png','status':'review-only-status.png','strict':int((cls==1).sum()),'provisional':int((cls==2).sum()),'unknown':int((cls==0).sum()),'status_values':{'0':'unknown','1':'strict supported','2':'weak hypothesis: do not auto-apply'}}
    (out/'material.json').write_text(json.dumps(rep,indent=2),encoding='utf-8')
    return rep
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('job',type=Path);p.add_argument('--out',required=True,type=Path);p.add_argument('--control-least-squares',action='store_true');p.add_argument('--suggest-normals',action='store_true',help='Emit a review-only lower-confidence alternative for rejected pixels; no change to measured material');a=p.parse_args()
    try: result=recover(a.job,a.out,'least-squares' if a.control_least_squares else 'consensus',a.suggest_normals)
    except (OSError,ValueError,KeyError,TypeError) as err: p.exit(2,str(err)+'\n')
    print(json.dumps({k:result[k] for k in ('method','eligible_pixels','supported_pixels','coverage')}))
if __name__=='__main__':main()
