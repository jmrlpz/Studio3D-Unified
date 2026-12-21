"""Score only sealed output. Runtime never consumes PFM or these labels."""
import json,sys
from pathlib import Path
import cv2 as cv
import numpy as np
from PIL import Image,ImageDraw

def inspect(ev,study):
    stats={}; strata=[]
    for name in ['Backpack','Jadeplant','Motorcycle','Classroom1','Cable']:
        src=(ev/'inputs' if name=='Cable' else study)/name
        base=ev/('base-'+name);new=ev/(('dev2-' if name=='Backpack' else 'frozen-')+name)
        d0=np.load(base/'disparity.npy');d=np.load(new/'disparity.npy');cls=np.load(new/'support-class.npy')
        with (src/'disp0.pfm').open('rb') as f:
            assert f.readline().strip()==b'Pf'; w,h=map(int,f.readline().split())
            sign='<' if float(f.readline())<0 else '>'
            truth=np.fromfile(f,dtype=sign+'f4').reshape(h,w)[::-1]
        hh,ww=d.shape;truth=cv.resize(truth,(ww,hh),interpolation=cv.INTER_NEAREST_EXACT)*ww/w
        eligible=np.isfinite(truth)&(truth>0)
        # Only finite adjacent disparities identify a true measured step. Dilate a 2-pixel band.
        edge=np.zeros(d.shape,bool)
        for ax in (0,1):
            a,b=np.take(truth,range(d.shape[ax]-1),axis=ax),np.take(truth,range(1,d.shape[ax]),axis=ax)
            valid=np.isfinite(a)&np.isfinite(b)&(a>0)&(b>0)
            with np.errstate(invalid='ignore'):
                jumps=valid & (abs(a-b)>2)
            if ax:edge[:,1:]|=jumps;edge[:,:-1]|=jumps
            else:edge[1:,:]|=jumps;edge[:-1,:]|=jumps
        edge=cv.dilate(edge.astype('uint8'),np.ones((5,5),'uint8'))>0
        def grade(arr,m):
            ok=(arr>0)&m;error=abs(arr[ok]-truth[ok]);n=int(m.sum())
            return dict(eligible=n,coverage=float(ok.sum()/n),within1_all=float((error<1).sum()/n),
                        over2_all=float((error>2).sum()/n),over2_returned=float((error>2).mean()),
                        mae_returned=float(error.mean()))
        v={}
        for arm,arr,job in [('baseline',d0,base),('candidate',d,new)]:
            v[arm]={k:grade(arr,eligible&m) for k,m in [('all',True),('edge',edge),('interior',~edge)]}
            v[arm]['seconds']=json.loads((job/'report.json').read_text())['seconds']
            actual=json.loads((job/'evaluation.json').read_text())['disparity']['within1_all']
            assert abs(v[arm]['all']['within1_all']-actual)<2e-5
        v['evidence_classes']={str(i):grade(d,(cls==i)&eligible) for i in [1,2,3,4] if np.any((cls==i)&eligible)}
        stats[name]=v
        score=np.zeros((*d.shape,3),'uint8')
        a=eligible&(d0>0)&(abs(d0-truth)<1);b=eligible&(d>0)&(abs(d-truth)<1)
        im=np.asarray(Image.open(src/'im0.png').convert('RGB').resize((ww,hh)))
        score[:]=(im*.29).astype('uint8')
        score[(~a)&b]=[40,230,140];score[a&(~b)]=[238,85,47]
        def pic(a):return Image.fromarray(a).resize((368,round(hh*368/ww)),Image.Resampling.LANCZOS)
        if name in ['Jadeplant','Cable']:
            row=Image.new('RGB',(736,round(hh*368/ww)+42),(27,28,33));row.paste(pic(im),(0,25));row.paste(pic(score),(368,25))
            draw=ImageDraw.Draw(row);draw.text((9,5),name+'  |  rectified left photograph',fill='white')
            draw.text((376,5),'At 1 px: recovered (green) / lost (orange)',fill='white')
            strata.append(row)
    # Development-sample calibration only; these probabilities are not exported by runtime.
    learned={k:v['within1_all'] for k,v in stats['Backpack']['evidence_classes'].items()}
    for name,v in stats.items():
        bins=v['evidence_classes'];n=sum(g['eligible'] for g in bins.values())
        v['development_calibration_on_returned']={'expected_accuracy':sum(learned[k]*g['eligible'] for k,g in bins.items())/n,
             'observed_accuracy':sum(g['within1_all']*g['eligible'] for g in bins.values())/n,
             'class_ece':sum(abs(learned[k]-g['within1_all'])*g['eligible'] for k,g in bins.items())/n,
             'brier':sum((g['within1_all']*(1-learned[k])**2+(1-g['within1_all'])*learned[k]**2)*g['eligible'] for k,g in bins.items())/n}
    (ev/'SCORES.json').write_text(json.dumps(stats,indent=2))
    view=Image.new('RGB',(736,sum(r.height for r in strata)),(0,0,0)); y=0
    for r in strata:view.paste(r,(0,y));y+=r.height
    view.save(ev/'PHOTO-ERROR-WITNESS.png')
    for n,v in stats.items():
        print(n, 'edge', *[round(v[arm]['edge']['within1_all'],4) for arm in ('baseline','candidate')],
              'ECE',round(v['development_calibration_on_returned']['class_ece'],4))
if __name__=='__main__': inspect(*map(Path,sys.argv[1:3]))

