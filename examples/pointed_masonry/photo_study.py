"""Reference cue study, not photogrammetry. Uses manually identified image points only."""
import json,math,sys
from pathlib import Path
# Initiation = junction of round rib and capital below, crown = centroid of apex arris.
# Reading certainty +/-4 source pixels. Additional landmarks are observations on the same study image, not independent photos.
l,r,k=(78.,220.),(338.,220.),(207.,64.)
rows=[(100.,(129.,282.)),(120.,(109.,306.)),(140.,(95.,319.)),(180.,(82.,334.)),(200.,(79.,338.))]
cx=(l[0]+r[0])/2;a=(r[0]-l[0])/2;h=l[1]-k[1]
def error(rise):
    off=(a*a-rise*rise)/(2*a);rad=a-off;err=[]
    for y,xx in rows:
        for x in xx:
            # Shortest normal residual to the corresponding support arc (instead of lateral errors near apex).
            c=cx+(off if x>=cx else -off)
            err.append(abs(math.hypot(x-c,y-l[1])-rad))
    return err
base=error(a);fitted=error(h)
result={'subject':'The Metropolitan Museum of Art, Doorway from Moutiers-Saint-Jean, object 470313',
 'source':'https://www.metmuseum.org/art/collection/search/470313','image':'DP-30252-001.jpg',
 'usage':'Public domain Met Open Access primary web-large photograph; external style/shape witness only. Original sanctuary is not a reproduction of the historic sculpture.',
 'frame':'416 x 624, image X right / Y down; raw image front view, not a calibrated orthophoto',
 'training':[l,r,k],'additional_trace_rows':rows,'operator_read_tolerance_px':4,'ratio_rise_to_span':h/(2*a),
 'crown_x_disagreement_px':abs(k[0]-cx),'semicircle_normal_residual_px':base,'two_center_normal_residual_px':fitted,
 'mean_normal_px':{'semicircle':sum(base)/len(base),'two_center':sum(fitted)/len(fitted)},
 'limitations':'Same-image hand measurements on an arris, partially obscured at impost; no verified metric/world scale, true geometry or full-building reconstruction. Native transfer uses a chosen 1.8 m design span and 1.45 m spring, not a measured museum interior.'}
if __name__=='__main__': print(json.dumps(result,indent=2))
