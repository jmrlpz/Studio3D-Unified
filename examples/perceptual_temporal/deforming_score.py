import json,sys
from pathlib import Path
import numpy as np
root=Path(sys.argv[1])
t=json.loads((root/'truth.json').read_text())
result={}
for name in sys.argv[2:]:
    d=json.loads((root/name/'timeline.json').read_text());sx=d['width']/t['w'];sy=d['height']/t['h'];errors=[];false=0;proxy=0;miss=0
    assert len(d['track'])==len(t['rows'])
    for a,b in zip(d['track'],t['rows']):
        o=a.get('observations',{}).get('center',a)
        proxy+=int(o.get('state')=='visible-color-centroid')
        if o.get('xy') is None:
            miss+=int(b['visible']);continue
        if not b['visible']:false+=1;continue
        errors.append(float(np.linalg.norm(np.array(o['xy'])-((np.array(b['xy'])+.5)*[sx,sy]-.5))))
    result[name]=dict(visible=sum(r['visible'] for r in t['rows']),within4=sum(x<=4 for x in errors),visible_missing=miss,visible_wrong=sum(x>4 for x in errors),
            hidden_false=false,opportunities_hidden=len(t['rows'])-sum(r['visible'] for r in t['rows']),proxy_points=proxy,p95_on_reported_px=float(np.percentile(errors,95)))
(root/'scores.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
