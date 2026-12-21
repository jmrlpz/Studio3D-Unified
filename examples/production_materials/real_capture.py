"""Optional evidence-only DIR-PMS acquisition and held scanner-normal check.
Fetches public images/metadata, never an executable. No credentials. CC BY 4.0.
The solver sees no target normals. See PREREGISTRATION in the evidence directory.
Requires cv2, scipy, numpy, PIL; core operator does not. No network unless --fetch.
"""
import argparse,hashlib,json,sys
from pathlib import Path
import urllib.request
import numpy as np
from PIL import Image
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from studio3d.plate_material import solve, pix
REV='0fa9faa5d30a995edc62383c44b0d250ca766e3f'
BASE='https://huggingface.co/datasets/SeokjunChoi/display-inverse-rendering-dataset/resolve/'+REV+'/DIR_pms/'
SUBJECTS=('01_ElephantPNG','02_OwlPNG','03_CatPNG','04_FrogPNG')
def fetch(raw,subject):
    def get(n):
        p=raw/n
        if not p.exists():
            with urllib.request.urlopen(BASE+subject+'/'+n,timeout=30) as f:
                b=f.read(8_000_001)
            if len(b)>8_000_000:raise ValueError('Unexpected input size')
            p.write_bytes(b)
    for n in ('filenames.txt','light_directions.txt','light_intensities.txt','mask.png'):get(n)
    L=np.loadtxt(raw/'light_directions.txt');files=(raw/'filenames.txt').read_text().split()
    ids=lighting_indices(L)
    for i in ids:get(files[i])
    # Truth is read only by final scoring, never used for direction choice or fitting.
    get('Normal_gt.mat')
def lighting_indices(L):
    # D-optimal greedy spread using calibration only. First nearest to camera, then 7 maximizing gain.
    ids=[int(np.argmax(L[:,2]))];mat=np.eye(3)*.01+np.outer(L[ids[0]],L[ids[0]])
    for _ in range(7):
        g=np.einsum('fc,cd,fd->f',L,np.linalg.inv(mat),L);g[ids]=-np.inf
        i=int(np.argmax(g));ids.append(i);mat+=np.outer(L[i],L[i])
    return ids
def run(d,subject,network):
    import cv2,scipy.io
    d.mkdir(exist_ok=True,parents=True);raw=d/'raw';raw.mkdir(exist_ok=True)
    if network:fetch(raw,subject)
    files=(raw/'filenames.txt').read_text().split();L=np.loadtxt(raw/'light_directions.txt');gains=np.loadtxt(raw/'light_intensities.txt')
    ids=lighting_indices(L);sel=L[ids];ms=cv2.imread(str(raw/'mask.png'),0)>0
    stack=[];valid=[]
    for i in ids:
        a=cv2.imread(str(raw/files[i]),cv2.IMREAD_UNCHANGED)
        if a is None or a.ndim!=3:raise ValueError('Source is not an RGB image')
        a=a[:,:,::-1].astype('float32')/np.iinfo(a.dtype).max
        valid.append((a.max(2)<.985)&ms);stack.append(a/gains[i])
    # Cropped object, *not* selected by fit/normal quality. Operate at native resolution; exclude only outside mask.
    y,x=np.nonzero(ms);reg=(slice(int(y.min()),int(y.max())+1),slice(int(x.min()),int(x.max())+1))
    st=np.stack([a[reg] for a in stack]);v=np.stack([a[reg] for a in valid]);mask=ms[reg]
    # Dataset radiance is relative, not a calibrated diffuse reflectance scale.
    scale=.65/max(float(np.quantile(st[:,:, :, :][:,mask,:],.98)),1e-7)
    st*=scale
    rc={}
    for mo in ('least-squares','consensus'):
        col,n,sup,ct=solve(st,sel,v,mo)
        Image.fromarray(pix(n*.5+.5)).save(d/(mo+'-normal.png'));Image.fromarray(pix(sup)).save(d/(mo+'-support.png'))
        rc[mo]=(n,sup)
    from studio3d.plate_normal_recovery import provisional_normals
    pn,cls=provisional_normals(st,sel,v,*rc['consensus']);rc['strict-plus-provisional']=(pn,cls>0)
    Image.fromarray(pix(pn*.5+.5)).save(d/'review-only-normal.png');Image.fromarray(cls).save(d/'review-only-status.png')
    # Fixed solve outputs are now complete. Read scanner normals ONLY for this scoring phase.
    md=scipy.io.loadmat(raw/'Normal_gt.mat')
    keys=[k for k,a in md.items() if isinstance(a,np.ndarray) and a.shape==(*ms.shape,3)]
    if len(keys)!=1:raise RuntimeError('Could not identify unique ground truth shape')
    gt=md[keys[0]][reg];valid_gt=np.isfinite(gt).all(2)&(np.linalg.norm(gt,axis=2)>.5)
    gt=gt/np.maximum(np.linalg.norm(gt,axis=2,keepdims=True),1e-10)
    result=dict(subject=subject,revision=REV,source='Seokjun Choi et al., Display Inverse Rendering Dataset, CC BY 4.0, https://huggingface.co/datasets/SeokjunChoi/display-inverse-rendering-dataset',claimed='real captured conditional normal direction; no measured absolute reflectance or BRDF',
                chosen_lights=ids,relative_signal_gain=scale,eligible=int(mask.sum()),missing_gt=int((mask&~valid_gt).sum()),relative_radiometry='provider light RGB intensities divided out; a single common intensity scale normalizes the stack; source linear PNG assumption',method={},
                sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(raw.iterdir()) if p.is_file()})
    flat=np.zeros_like(gt);flat[:,:,2]=1;rc['flat-control']=(flat,mask)
    for mo,(n,sup) in rc.items():
        angle=np.rad2deg(np.arccos(np.clip((n*gt).sum(2),-1,1)));ok=mask&sup&valid_gt
        result['method'][mo]=dict(coverage=float((sup&mask).sum()/mask.sum()),median_deg_on_supported=float(np.median(angle[ok])) if ok.any() else None,mean_deg_on_supported=float(angle[ok].mean()) if ok.any() else None,
                                  within15_whole=float(((angle<15)&ok).sum()/mask.sum()),within30_whole=float(((angle<30)&ok).sum()/mask.sum()))
    (d/'scores.json').write_text(json.dumps(result,indent=2));print(json.dumps(result['method']))
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('out',type=Path);ap.add_argument('subject',choices=SUBJECTS);ap.add_argument('--fetch',action='store_true');a=ap.parse_args()
    run(a.out,a.subject,a.fetch)

