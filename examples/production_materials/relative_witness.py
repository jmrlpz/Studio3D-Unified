"""Exercise Studio3D 397d19a two-light diagnostic on the SAME trusted fixed camera inputs, separately from estimator controls."""
import json,sys
from pathlib import Path
import numpy as np
from PIL import Image
root=Path(__file__).resolve().parents[2];sys.path.insert(0,str(root))
from studio3d.recovery_light import lighting
p=Path(sys.argv[1]);out=p/'baseline-relative';out.mkdir(exist_ok=False)
# Cue solver expects image arrays in left/right coordinates; identity / zero disparity here
# because this fixture compares the same camera on a flat measured slab, not a stereo match.
s=json.loads((p/'inputs'/'capture.json').read_text());left=np.asarray(Image.open(p/'inputs'/s['frames'][0]['image']).convert('RGB'));changed=np.asarray(Image.open(p/'inputs'/s['frames'][1]['image']).convert('RGB'));h,w=left.shape[:2]
d=np.zeros((h,w),np.float32);z=np.ones_like(d);r=lighting(left,changed,d,z,{'cx':w/2,'cy':h/2,'fx':float(w)},out)
(out/'report.json').write_text(json.dumps(r,indent=2));print(r)

