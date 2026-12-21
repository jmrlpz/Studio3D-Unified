"""Measure explicitly coded native technical plates; never identify photographs."""
import argparse
from hashlib import sha256
import json
import re

from .base import Missing, digest, path, read, require, root_dir, write
from .tech_geometry import validate as validate_geometry

SCHEMA = "studio3d.coded-plates.v1"
# Distinct RGB bits encoded by narrow, non-overlapping channel ranges.
PALETTE = {(r,g,b) for r in (0,255) for g in (0,255) for b in (0,255)}-{(0,0,0)}


def detect(image, colors, area, cv):
    """Find one homogeneous compact bright ID per supplied RGB code."""
    import numpy as np
    require(image.ndim==3 and image.shape[2]==3 and image.dtype == np.uint8,
            "Use lossless RGB8 technical plates with a dark background")
    height,width=image.shape[:2]
    # A midtone gray or antialiased fringe is not a class label.
    result=[]
    for rgb in colors:
        bgr=rgb[::-1]
        lo=np.array([210 if c else 0 for c in bgr],np.uint8)
        hi=np.array([255 if c else 45 for c in bgr],np.uint8)
        mask=cv.inRange(image,lo,hi)
        n,_,stats,centers=cv.connectedComponentsWithStats(mask,connectivity=8)
        blobs=[i for i in range(1,n) if stats[i,cv.CC_STAT_AREA]>=area[0]]
        require(len(blobs)==1, f"Missing or ambiguous marker {rgb}; inspect occlusion/duplicates")
        j=blobs[0]
        l,t,w,h,k=map(int,stats[j])
        require(k<=area[1] and .6<=w/h<=1.6 and k/(w*h)>=.52,
                f"Marker {rgb} is oversized or noncompact")
        require(l>=2 and t>=2 and l+w<=width-2 and t+h<=height-2, f"Clipped marker {rgb}")
        result.append(dict(rgb=rgb,center_px=(centers[j]+.5).tolist(),area_px=k,bounds_px=[l,t,w,h]))
    return result


def acquire(source,name):
    try:
        import cv2 as cv
    except ImportError as exc:
        raise Missing("Optional OpenCV Python is not installed; retain manually confirmed landmarks.") from exc
    import numpy as np
    cv.setNumThreads(2)
    cv.ocl.setUseOpenCL(False)
    cfg_path=root_dir(source)
    base=cfg_path.parent
    require(re.fullmatch("[a-zA-Z][a-zA-Z0-9-]{0,39}",name or ""), "Invalid new output stem")
    job,receipt=path(base,name+".request.json"),path(base,name+".measurements.json")
    require(not job.exists() and not receipt.exists(), "Choose a new output stem")
    cfg=read(cfg_path)
    fields={"schema","template","plates","rgb_ids","component_area_px"}
    require(isinstance(cfg,dict) and set(cfg)==fields and cfg["schema"]==SCHEMA, "Invalid coded-plate request")
    require(isinstance(cfg["template"],str), "Expected a request template file")
    template=path(base,cfg["template"])
    s=validate_geometry(read(template))
    colors=cfg["rgb_ids"]
    require(isinstance(colors,list) and len(colors)==len(s["anchors"]) and all(
        isinstance(rgb,list) and len(rgb)==3 and all(type(c) is int for c in rgb) and tuple(rgb) in PALETTE for rgb in colors
    ) and len({tuple(rgb) for rgb in colors})==len(colors), "Supply one distinct RGB-bit marker ID per anchor")
    area=cfg["component_area_px"]
    require(isinstance(area,list) and len(area)==2 and all(type(a)is int and 4<=a<=6400 for a in area)
            and area[0]<=area[1],"Invalid technical component area")
    names=cfg["plates"]
    require(isinstance(names,dict) and set(names)==set(s["fit"]) and all(isinstance(p,str) for p in names.values())
            and len(set(names.values()))==len(names), "Supply a unique training plate per fitting camera only")
    require(s["width"]*s["height"]<=4_194_304,"Keep RGB8 plates below 4 megapixels")
    before={f:digest(f) for f in (template,cfg_path)}
    report=dict(status="rejected",method="OpenCV connected components on explicitly coded RGB8 marks",
                opencv=cv.__version__,inputs={str(f.relative_to(base)):h for f,h in before.items()},
                holdout="Original numeric labels unchanged; only training plates processed",views={})
    camera=None
    try:
        fit={}
        for camera,relative in names.items():
            png=path(base,relative)
            require(png.suffix.lower()==".png" and png.is_file() and png.stat().st_size<=16_777_216,
                    "Expected a local PNG at most 16 MiB: "+camera)
            bytes_=png.read_bytes()
            # Check signature, IHDR dimensions and format before decode, including 8-bit true color.
            require(len(bytes_)>=33 and bytes_[:8]==b"\x89PNG\r\n\x1a\n" and bytes_[12:16]==b"IHDR"
                    and int.from_bytes(bytes_[16:20],"big")==s["width"] and int.from_bytes(bytes_[20:24],"big")==s["height"]
                    and bytes_[24:26]==bytes((8,2)), "Expected registered-size RGB8 PNG: "+camera)
            content=sha256(bytes_).hexdigest()
            before[png]=content
            report["inputs"][relative]=content
            arr=cv.imdecode(np.frombuffer(bytes_,dtype=np.uint8),cv.IMREAD_UNCHANGED)
            require(arr is not None and arr.shape==(s["height"],s["width"],3), "Unable to decode registered plate")
            nodes=detect(arr,colors,area,cv)
            report["views"][camera]=dict(sha256=content,objects=nodes)
            fit[camera]=[n["center_px"] for n in nodes]
        require(all(h==digest(f) for f,h in before.items()),"Inputs changed during extraction")
        proposed=validate_geometry(s|{"fit":fit})
        write(job,proposed)
        report.update(status="measured",request=job.name,request_sha256=digest(job))
    except (ValueError,cv.error) as exc:
        report["reason"]=str(exc)
        report["last_camera"]=camera
    write(receipt,report)
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("request")
    p.add_argument("--name",required=True,help="Fresh result stem beside the request")
    a=p.parse_args()
    result=acquire(a.request,a.name)
    print(json.dumps(result,indent=2))
    return 0 if result["status"]=="measured" else 2


if __name__=="__main__":
    raise SystemExit(main())
