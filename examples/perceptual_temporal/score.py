"""Score fixed observations under full denominator; never pass this data to the tracker."""
import json,sys,math
from pathlib import Path
import numpy as np


def evaluate(truth,timelines,multi=False):
    doc=truth;res={};w=timelines[0]['width'];h=timelines[0]['height'];scale=np.array([w/doc['width'],h/doc['height']])
    cuts=set(doc2 for tl in timelines for doc2 in tl['cuts']);ts=[]; times=[]
    for n,key in enumerate(('float','marker')):
        actual=timelines[0 if multi else n]['track']
        assert len(actual)==len(doc['rows'])
        errors=[];correct=0;visible=0;hidden=0;leak=0;swap=0; lost=[]; wrong=[]
        for row,ans in zip(actual,doc['rows']):
            obs=row['observations'][key] if multi else row; known=ans['subjects'][key]
            if known['visible']:visible+=1
            else:hidden+=1
            if 'xy' not in obs:
                if known['visible']:lost.append(row['frame'])
                continue
            if not known['visible']:leak+=1;continue
            xy=np.array(obs['xy']);ref=(np.array(known['xy'])+.5)*scale-.5
            err=np.linalg.norm(xy-ref);errors.append(err);correct+=int(err<=4)
            other=ans['subjects'][('marker','float')[n]]
            if other['visible'] and np.linalg.norm(xy-(np.array(other['xy'])+.5)*scale+.5)+1<err:swap+=1
            if err>4:wrong.append(row['frame'])
            ts.append(abs(ans['seconds']-row['seconds']))
        res[key]=dict(visible=visible,correct_4px=correct,visible_success=correct/visible,hidden=hidden,
             false_visible=leak,wrong_id=swap,observed_p95_px=float(np.percentile(errors,95)) if errors else None,
             missing_visible=lost,error_gt_4=wrong)
    return dict(subjects=res,predicted_cuts=sorted(cuts),true_cut=doc['cut'],max_pts_error_s=max(ts),
          working_size=[w,h],true_frames=len(doc['rows']))


if __name__=='__main__':
    doc=json.loads(Path(sys.argv[1]).read_text());tls=[json.loads(Path(x).read_text()) for x in sys.argv[3:]]
    print(json.dumps(evaluate(doc,tls,sys.argv[2]=='multi'),indent=2))
