"""Optional figure generation (pre-existing OpenCV). Does not modify source renders."""
import cv2, numpy as np, sys
from pathlib import Path
P=Path(sys.argv[1]);rows=[]
for view in ('matched','raking'):
    a,b=[cv2.imread(str(P/(mode+'-'+view+'.png'))) for mode in ('before','after')]
    h,w,c=a.shape
    assert a.shape==b.shape
    band=np.full((34,w*2,3),26,dtype=np.uint8)
    for title,x in ((view.upper()+' / square-cut control',17),('Variation tied to lapped assembly',w+17)):
        cv2.putText(band,title,(x,24),cv2.FONT_HERSHEY_SIMPLEX,.66,(250,249,244),1,cv2.LINE_AA)
    rows.append(np.vstack([band,np.hstack([a,b])]))
cv2.imwrite(str(P/'THREE-SCALE-CEDAR.jpg'),np.vstack(rows),[cv2.IMWRITE_JPEG_QUALITY,94])
