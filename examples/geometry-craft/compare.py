"""Offline OpenCV side-by-sides plus exposure/registration control diagnostics."""
from pathlib import Path
import json,sys
import cv2
import numpy as np

p=Path(sys.argv[1]);metrics={};rows=[]
for view in ('matched','close','opposite'):
    a,b=(cv2.imread(str(p/(mode+'-'+view+'.png'))) for mode in ('before','after'))
    if a is None or b is None or a.shape!=b.shape:raise ValueError('Missing or mismatched paired frames '+view)
    h,w,_=a.shape
    both=np.hstack([a,b]);band=np.full((42,w*2,3),24,np.uint8)
    for label,x in ((view.upper()+' | simpler native control',20),('Paired fracture and shaped wall',w+20)):
        cv2.putText(band,label,(x,28),cv2.FONT_HERSHEY_SIMPLEX,.72,(230,230,230),1,cv2.LINE_AA)
    row=np.vstack((band,both));rows.append(row)
    gray=lambda img:cv2.GaussianBlur(cv2.cvtColor(img,cv2.COLOR_BGR2GRAY),(5,5),1.2)
    dif=cv2.absdiff(gray(a),gray(b))
    metrics[view]={'size_px':[w,h],'blurred_luma_mean_absolute_delta_code_values':float(np.mean(dif)),
                   'fraction_delta_over_12_levels':float(np.mean(dif>12))}
    if view=='matched':
        anchor=(slice(int(h*.03),int(h*.13)),slice(int(w*.03),int(w*.13)))
        metrics[view]['top_left_textured_slate_control_mean_delta']=float(np.mean(dif[anchor]))
        metrics[view]['control_roi_tlbr']=[int(w*.03),int(h*.03),int(w*.13),int(h*.13)]
        heat=cv2.applyColorMap(np.uint8(np.clip(dif.astype(np.float32)*5,0,255)),cv2.COLORMAP_VIRIDIS)
        cv2.imwrite(str(p/'matched-luma-diagnostic.jpg'),heat)
    cv2.imwrite(str(p/('duo-'+view+'.jpg')),row,[cv2.IMWRITE_JPEG_QUALITY,94])
cv2.imwrite(str(p/'THREE-VIEWS.jpg'),cv2.resize(np.vstack(rows),None,fx=.68,fy=.68,interpolation=cv2.INTER_AREA),[cv2.IMWRITE_JPEG_QUALITY,95])
(p/'pixel-diagnostics.json').write_text(json.dumps({'opencv':cv2.__version__,'meaning':'Display-code delta is a localization and framing check, not a metric of realism. Native reopen checks camera values exactly.', 'views':metrics},indent=2))
