"""Local image and temporal evidence. Predictions and estimates never become quality grades."""
import math, subprocess, json, hashlib, shutil, itertools
from pathlib import Path
import numpy as np
import cv2 as cv

def read(p):
    raw=np.fromfile(p,dtype=np.uint8)
    im=cv.imdecode(raw,cv.IMREAD_COLOR)
    if im is None or min(im.shape[:2])<8: raise ValueError("cannot decode image: "+str(p))
    return im

def png(path,im):
    ok,data=cv.imencode(".png",im)
    if not ok: raise ValueError("encoding failed")
    data.tofile(str(path))

def small(im,width=360):
    h,w=im.shape[:2]
    return cv.resize(im,(width,max(2,round(width*h/w))),interpolation=cv.INTER_AREA)

def gray(im): return cv.cvtColor(im,cv.COLOR_BGR2GRAY)

def stats(im):
    y=gray(im)
    h,w=y.shape
    v=y.astype(np.float32)/255
    light,shade=np.unravel_index(np.argmax(cv.resize(v,(3,3),interpolation=cv.INTER_AREA)),(3,3))
    return dict(size=[w,h],display_luma=np.round(np.percentile(v,[5,50,95]),4).tolist(),
                brightest_grid_xy=[int(shade),int(light)],clipped_fraction=float(np.mean(np.max(im,2)>=254)),
                shadow_fraction=float(np.mean(y<=4)),rgb_median=np.median(im.reshape(-1,3),axis=0)[::-1].tolist(),
                gradient_energy=float(cv.Laplacian(y,cv.CV_32F).var()))

def foreground(im,roi=None,source=None):
    h,w=im.shape[:2]
    if source:
        m=gray(read(source))
        if m.shape!=(h,w): raise ValueError("mask size differs")
        return (m>127).astype("uint8")*255
    if roi:
        x,y,r,s=roi
        if x<0 or y<0 or min(r,s)<2 or x+r>w or y+s>h or r*s>=w*h: raise ValueError("invalid ROI")
        m=np.zeros((h,w),np.uint8)
        cv.grabCut(im,m,(x,y,r,s),np.zeros((1,65)),np.zeros((1,65)),3,cv.GC_INIT_WITH_RECT)
        binary=(m%2)*255
        # Exclude a cast shadow when the centered subject has consistent saturated pigment.
        hsv=cv.cvtColor(im,cv.COLOR_BGR2HSV)
        center=hsv[y+s//3:y+2*s//3,x+r//3:x+2*r//3].reshape((-1,3))
        hue,sat,val=np.median(center,axis=0)
        border=binary[y:y+s,x:x+r]
        if sat>85 and np.std(center[:,0])<9 and (border[:,0].any() or border[:,-1].any()):
            chroma=cv.dilate((hsv[:,:,1]>min(65,sat*.35)).astype(np.uint8),np.ones((3,3),np.uint8))
            if (chroma*binary).sum()>.7*binary.sum():
                filtered=cv.morphologyEx(binary*chroma,cv.MORPH_OPEN,cv.getStructuringElement(cv.MORPH_ELLIPSE,(9,9)))
                contours=cv.findContours(filtered,cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE)[0]
                if contours:
                    cv.drawContours(filtered,[max(contours,key=cv.contourArea)],-1,255,-1)
                    binary=filtered
        return binary
    lab=cv.cvtColor(im,cv.COLOR_BGR2LAB).astype(np.float32)
    # Border color distance for uncluttered product shots.
    border=np.concatenate((lab[0],lab[-1],lab[:,0],lab[:,-1]))
    distance=np.linalg.norm(lab-np.median(border,axis=0),axis=2)
    threshold,mask=cv.threshold(np.clip(distance,0,255).astype(np.uint8),0,255,cv.THRESH_BINARY+cv.THRESH_OTSU)
    mask[distance<max(10,threshold)]=0
    return cv.morphologyEx(mask,cv.MORPH_CLOSE,np.ones((3,3),np.uint8),iterations=2)

def detect(im,mask):
    h,w=mask.shape
    shapes=[]
    for c in sorted(cv.findContours(mask,cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE)[0],key=cv.contourArea,reverse=True)[:12]:
        area=cv.contourArea(c)
        if area<max(8,.002*h*w): continue
        x,y,dx,dy=cv.boundingRect(c)
        m=cv.moments(c)
        pts=cv.approxPolyDP(c,.008*cv.arcLength(c,True),True)
        crop=im[y:y+dy,x:x+dx]
        pixels=crop[mask[y:y+dy,x:x+dx]>0]
        shapes.append(dict(bounds=[x,y,dx,dy],centroid=[round(m["m10"]/area,2),round(m["m01"]/area,2)],
                           area_px=area,aspect=dx/dy,color_rgb=np.median(pixels,axis=0)[::-1].tolist(),
                           contour=pts.reshape(-1,2).tolist(),touches_border=x*y==0 or x+dx==w or y+dy==h))
    return shapes

def depth(im,path,sha,out):
    import onnxruntime as ort
    if not sha or hashlib.sha256(Path(path).read_bytes()).hexdigest()!=sha.lower():
        raise ValueError("supply the verified local ONNX file SHA256")
    session=ort.InferenceSession(str(path),providers=["CPUExecutionProvider"])
    h,w=im.shape[:2]
    s=min(518/min(h,w),1008/max(h,w))
    dims=tuple(14*max(1,round(val*s/14)) for val in (w,h))
    rgb=cv.resize(im,dims,interpolation=cv.INTER_CUBIC)[:,:,::-1]/255.
    tensor=((rgb-[.485,.456,.406])/[.229,.224,.225]).transpose(2,0,1)[None].astype("float32")
    values=session.run(["predicted_depth"],{"pixel_values":tensor})[0].squeeze()
    if values.ndim!=2 or not np.isfinite(values).all(): raise ValueError("invalid model result")
    field=cv.resize(values,(w,h))
    np.save(out/"relative.npy",field,allow_pickle=False)
    a,b=np.percentile(field,[2,98])
    png(out/"relative.png",np.clip((field-a)/max(1e-7,b-a)*255,0,255).astype("uint8"))
    return {"range_2_98":[float(a),float(b)],"model_sha256":sha,"input_size":dims,
            "interpretation":"inferred relative inverse depth, lighter usually nearer. Unknown scale. Confirm occlusions in another view."}

def inspect(a,out):
    im=read(a.input)
    measured=stats(im)
    mask=foreground(im,a.roi,a.mask)
    png(out/"mask.png",mask)
    objects=detect(im,mask)
    data=dict(measured=measured,objects=objects,segmentation="supplied" if a.mask else "GrabCut" if a.roi else "border color",
              confidence="supplied mask needs review" if a.mask else "medium within ROI" if a.roi else "low on clutter or gradients",
              operations=[],limits="Display RGB mixes illumination, albedo and processing. Check a neutral swatch before changing roughness.")
    ops=data["operations"]
    if not objects or objects[0]["touches_border"]:
        ops.append("Subject unclear or cropped. Supply --roi X Y W H on the original or a registered mask.")
    if measured["clipped_fraction"]>.01:
        ops.append("Bracket exposure down 0.5 EV, preserve framing. Inspect specular detail and compare shadows.")
    if a.depth: data["depth"]=depth(im,a.depth,a.sha256,out)
    if a.reference:
        ref=read(a.reference)
        if ref.shape!=im.shape: raise ValueError("align views and dimensions before comparison")
        refmask=foreground(ref,a.roi,a.reference_mask)
        refobjects=detect(ref,refmask)
        other=stats(ref)
        union=np.count_nonzero(mask|refmask)
        info={"measured":other,"mask_iou":float(np.count_nonzero(mask&refmask)/union) if union else None}
        data["reference"]=info
        png(out/"residual.png",cv.merge([refmask,mask,mask]))
        if objects and refobjects and not (objects[0]["touches_border"] or refobjects[0]["touches_border"]):
            x,y=objects[0],refobjects[0]
            shift=[round(v-u,2) for u,v in zip(x["centroid"],y["centroid"])]
            ratio=[round(v/u,4) for u,v in zip(x["bounds"][2:],y["bounds"][2:])]
            info.update(centroid_delta_px=shift,screen_scale_xy=ratio)
            ops.append({"region":"largest component","operation":"test projected translation and scale",
                        "right_down_px":shift,"width_height_multiplier":ratio,
                        "precondition":"confirm correspondence and lock lens. Check alternate view before editing shape."})
        else: ops.append("Correspondence unresolved. Supply two foreground masks before geometry changes.")
        if measured["brightest_grid_xy"]!=other["brightest_grid_xy"]:
            ops.append("Brightest third changed. Check background and key direction before lifting the whole exposure.")
    if a.landmarks:
        marks=json.loads(Path(a.landmarks).read_text(encoding="utf-8-sig"))
        data["landmarks"]={}
        for k,(p,q) in marks.items():
            if len(p)!=2 or len(q)!=2: raise ValueError("landmarks require two pixel pairs per name")
            data["landmarks"][k]={"right_down_px":[j-i for i,j in zip(p,q)],"distance_px":math.dist(p,q)}
    return data

def stereo(a,out):
    left,right=map(lambda p:gray(read(p)),[a.input,a.right])
    if left.shape!=right.shape or min(a.fx,a.baseline_m)<=0 or not math.isfinite(a.fx*a.baseline_m): raise ValueError("rectified pair and positive calibration required")
    h,w=left.shape
    n=min(192,16*(w//64))
    if n<16: raise ValueError("increase image width")
    alg=cv.StereoSGBM_create(minDisparity=0,numDisparities=n,blockSize=5,P1=200,P2=800,
                             uniquenessRatio=12,speckleWindowSize=48,speckleRange=2,disp12MaxDiff=1)
    disp=alg.compute(left,right).astype("float32")/16
    valid=disp>1
    z=np.zeros_like(disp)
    z[valid]=a.fx*a.baseline_m/disp[valid]
    np.save(out/"depth_m.npy",z,allow_pickle=False)
    png(out/"disparity.png",np.clip(disp*255/n,0,255).astype("uint8"))
    yy,xx=np.nonzero(valid)
    step=max(1,len(xx)//20000)
    xx,yy=xx[::step],yy[::step]
    zz=z[yy,xx]
    cloud=np.stack([(xx-(w-1)/2)*zz/a.fx,(yy-(h-1)/2)*zz/a.fx,zz],axis=1)
    np.savetxt(out/"points.xyz",cloud,fmt="%.7g")
    return {"valid_fraction":float(valid.mean()),"median_depth_m":float(np.median(z[valid])) if valid.any() else None,
            "samples":len(zz),"axes":"x right y down z forward, centered pinhole and square pixels",
            "confidence":"limited by calibration, occlusion and texture. Zero is invalid. Confirm with a measured distance."}

def run(a):
    folder=Path(a.out).resolve()
    if folder.exists() and (not folder.is_dir() or any(folder.iterdir())): raise ValueError("use a new evidence directory")
    folder.mkdir(exist_ok=True,parents=True)
    try:
        cv.setRNGSeed(42)
        cv.setNumThreads(2)
        result=globals()[a.op](a,folder)
    except (cv.error,subprocess.SubprocessError) as exc:
        raise ValueError("image/video processing failed: "+str(exc)[:300])
    result["input"]=str(a.input)
    report=folder/"report.json"
    report.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf8")
    return {"report":str(report),"operations":result.get("operations",[]),"summary":result.get("summary",result.get("measured",{k:v for k,v in result.items() if k in ("valid_fraction","median_depth_m")}))}

def motion(im,other,fx):
    a,b=gray(im),gray(other)
    flow=cv.calcOpticalFlowFarneback(a,b,None,.5,3,19,3,5,1.2,0)
    length=np.linalg.norm(flow,axis=2)
    result={"estimated_flow_px_p50_p90":np.percentile(length,[50,90]).tolist(),
            "camera":"insufficient parallax or matches"}
    p=cv.goodFeaturesToTrack(a,320,.009,6)
    if p is None or len(p)<10: return result
    q,status,_=cv.calcOpticalFlowPyrLK(a,b,p,None)
    rev,ok,_=cv.calcOpticalFlowPyrLK(b,a,q,None)
    good=(status.ravel()==1)&(ok.ravel()==1)&(np.linalg.norm((rev-p).reshape(-1,2),axis=1)<1)
    p,q=p[good].reshape(-1,2),q[good].reshape(-1,2)
    if len(p)<10: return result
    transform,inliers=cv.estimateAffinePartial2D(p,q,method=cv.RANSAC,ransacReprojThreshold=2)
    if transform is None: return result
    result.update(features=len(p),inlier_fraction=float(inliers.mean()),image_plane=transform.tolist(),
                  rotation_deg=math.degrees(math.atan2(transform[1,0],transform[0,0])))
    if fx and fx>0 and len(p)>24:
        h,w=a.shape
        K=np.array([[fx,0,w/2],[0,fx,h/2],[0,0,1.]],np.float64)
        E,valid=cv.findEssentialMat(p,q,K,method=cv.RANSAC,threshold=.8,prob=.999)
        if E is not None and E.shape==(3,3):
            count,R,t,valid=cv.recoverPose(E,p,q,K,mask=valid)
            if count>=max(16,.48*len(p)):
                result.update(camera="two-view hypothesis for static scene, unknown scale",
                              cheirality_support=count,R=R.tolist(),translation_direction=t.ravel().tolist())
    return result

def clip(a,out):
    if not 2<=a.budget<=64 or not 0<a.seconds<=60 or not a.start>=0 or not math.isfinite(a.start):
        raise ValueError("limit to 2-64 selected frames and 0-60 seconds per window")
    path=Path(a.input).resolve(strict=True)
    if not path.is_file(): raise ValueError("local video file required")
    def call(tool,opts):
        exe=shutil.which(tool)
        if not exe: raise ValueError("missing "+tool)
        p=subprocess.run([exe,"-v","error","-protocol_whitelist","file,pipe",*opts],capture_output=True,timeout=90)
        if p.returncode: raise ValueError(p.stderr.decode(errors="replace")[:350])
        return p.stdout
    info=json.loads(call("ffprobe",["-select_streams","v:0","-show_entries","stream=width,height,avg_frame_rate:format=duration",
                                    "-of","json",str(path)]))
    if not info.get("streams"): raise ValueError("no video track")
    src=info["streams"][0]
    length=min(float(info.get("format",{}).get("duration",a.start+a.seconds))-a.start,a.seconds)
    if length<=0: raise ValueError("window outside recording")
    rate=min(24,max(3,math.ceil(min(600,a.budget*8)/length)))
    def decode(t,d,fps,width,suffix,count):
        call("ffmpeg",["-nostdin","-ss",str(t),"-t",str(d),"-i",str(path),"-an","-sn","-vf",
             f"fps={fps},scale={width}:{width}:force_original_aspect_ratio=decrease",
             "-frames:v",str(count),"-start_number","0",str(out/(suffix+"%04d.png"))])
    # First pass is bounded in both space and time and uses a uniform presentation clock.
    decode(a.start,length,rate,192,"scan-",1440)
    scans=sorted(out.glob("scan-*.png"))
    if len(scans)<2: raise ValueError("need a longer clip")
    changes=np.zeros(len(scans))
    hist=[]
    old=None
    for i,f in enumerate(scans):
        im=read(f)
        h=cv.calcHist([cv.cvtColor(im,cv.COLOR_BGR2HSV)],[0,1],None,[24,16],[0,180,0,256])
        h=cv.normalize(h,None,1,0,cv.NORM_L1)
        if old is not None:
            changes[i]=float(cv.absdiff(im,old).mean()/255)+.5*cv.compareHist(hist[-1],h,cv.HISTCMP_BHATTACHARYYA)
        old=im
        hist.append(h)
    threshold=max(.26,np.median(changes)+5*np.median(abs(changes-np.median(changes))))
    cuts=[int(i) for i in np.where(changes>threshold)[0]]
    selected={0,len(scans)-1}
    for i in sorted(cuts,key=lambda k:-changes[k]):
        for j in (i,i-1):
            if len(selected)<a.budget: selected.add(j)
    while len(selected)<min(len(scans),a.budget):
        distance=np.min(np.abs(np.arange(len(scans))[:,None]-list(selected)),axis=1)
        selected.add(int(np.argmax(distance*(1+5*changes))))
    frames=[]
    strip=[]
    prev=None
    prev_i=-1
    identity=0
    trajectory=np.eye(3)
    checklist=[]
    indexes=sorted(selected)
    selector="+".join("eq(n\\,%d)"%i for i in indexes)
    call("ffmpeg",["-nostdin","-ss",str(a.start),"-t",str(length),"-i",str(path),"-an","-sn",
         "-vf",f"fps={rate},select={selector},scale=640:640:force_original_aspect_ratio=decrease",
         "-fps_mode","passthrough","-start_number","0",str(out/"pick-%04d.png")])
    for serial,index in enumerate(indexes):
        stamp=a.start+index/rate
        filename=f"frame-{index:04}.png"
        (out/f"pick-{serial:04}.png").rename(out/filename)
        im=read(out/filename)
        y=stats(im)
        cut=any(prev_i<k<=index for k in cuts)
        objects=detect(im,foreground(im))
        event=dict(seconds=round(stamp,5),file=filename,shot=sum(k<=index for k in cuts),
                   measured=y,estimated_objects=objects,change=float(changes[index]))
        if prev is not None and not cut:
            event["motion"]=m=motion(prev,im,a.fx*im.shape[1]/src["width"] if a.fx else None)
            if "image_plane" in m and m["inlier_fraction"]>=.55:
                trajectory=np.vstack((m["image_plane"],[0,0,1]))@trajectory
            else:
                trajectory=np.eye(3)
                checklist.append(stamp)
            if abs(y["display_luma"][1]-frames[-1]["measured"]["display_luma"][1])>.12:
                event["check"]="review exposure continuity and changing scene content"
        else: trajectory=np.eye(3)
        event["image_transform_from_last_reset"]=trajectory.tolist()
        remaining=list(frames[-1]["estimated_objects"]) if frames and not cut else []
        for obj in objects:
            def distance(item):
                return math.dist(item["centroid"],obj["centroid"])/im.shape[1]+math.dist(item["color_rgb"],obj["color_rgb"])/512
            match=min(remaining,key=distance) if remaining else None
            if match and distance(match)<.26:
                obj["track"]=match["track"]
                remaining.remove(match)
            else:
                identity+=1
                obj["track"]=identity
        frames.append(event)
        prev=im
        prev_i=index
        tile=small(im,min(288,round(240*im.shape[1]/im.shape[0])))
        panel=cv.copyMakeBorder(tile,20,0,0,0,cv.BORDER_CONSTANT,value=(24,24,24))
        cv.putText(panel,f"{stamp:.3f} s / {event['shot']}",(4,14),cv.FONT_HERSHEY_SIMPLEX,.4,(255,255,255),1,cv.LINE_AA)
        strip.append(panel)
    if len(frames)<2: raise ValueError("insufficient decoded evidence")
    while len(strip)%4: strip.append(np.zeros_like(strip[0]))
    png(out/"sequence.png",np.vstack([np.hstack(strip[i:i+4]) for i in range(0,len(strip),4)]))
    return {"summary":{"frames":len(frames),"cuts_s":[a.start+i/rate for i in cuts],"scanned":len(scans),"clock_hz":rate},
            "stream":src,"frames":frames,"uncertain_times":checklist,
            "operations":["Inspect adjacent frames at cuts or uncertain times. Rerun a shorter --start/--seconds interval for fast movement. Check tracked positions before keyframing."],
            "limits":"Presentation grid times, not original PTS. Tracks are color/centroid hypotheses. 2D background motion includes object motion. Cuts may be flashes. No metric trajectory."}

def pose(a,out):
    """Calibrated perspective pose, with independent checkpoints in a common metre frame."""
    source=Path(a.input)
    if source.stat().st_size>256000:raise ValueError("oversized observation list")
    d=json.loads(source.read_text(encoding="utf-8-sig"))
    width,height,fx=d["width"],d["height"],d["fx"]
    if (not all(type(x)==int and 64<=x<=2048 for x in (width,height))
        or type(fx) not in (float,int) or not .2*width<fx<10*width):
        raise ValueError("invalid calibration")
    points=d["points"]
    if not isinstance(points,list) or not 10<=len(points)<=500:raise ValueError("need at least 8 fit and 2 check points")
    xyz=np.asarray([row["xyz_m"] for row in points],np.float64)
    uv=np.asarray([row["xy_px"] for row in points],np.float64)
    n=len(points)
    if (xyz.shape!=(n,3) or uv.shape!=(n,2) or not np.isfinite(xyz).all() or
        not np.isfinite(uv).all() or uv.min()<0 or np.any(uv>[width,height]) or
        any(type(row.get("check",False))!=bool for row in points)):
        raise ValueError("finite landmarks in metres and image bounds required")
    train=np.array([i for i,r in enumerate(points) if not r.get("check")],dtype=int)
    checks=sorted(set(range(n))-set(train))
    if (len(train)<8 or len(checks)<2 or len(np.unique(xyz,axis=0))<n or
        np.linalg.matrix_rank(xyz[train]-xyz[train].mean(axis=0))<3):
        raise ValueError("use unique noncoplanar fit points and at least two withheld landmarks")
    K=np.array([[fx,0,width/2],[0,fx,height/2],[0,0,1]],np.float64)
    ok,r,t,indices=cv.solvePnPRansac(xyz[train],uv[train],K,None,iterationsCount=300,
                                      reprojectionError=2.,confidence=.999,flags=cv.SOLVEPNP_EPNP)
    if not ok or len(indices)<max(6,.7*len(train)):raise ValueError("weak agreement, verify correspondences or intrinsics")
    idx=train[indices.ravel()]
    if np.linalg.matrix_rank(xyz[idx]-xyz[idx].mean(axis=0))<3: raise ValueError("coplanar consensus")
    r,t=cv.solvePnPRefineLM(xyz[idx],uv[idx],K,None,r,t)
    R=cv.Rodrigues(r)[0]
    if np.any((xyz@R.T+t.ravel())[:,2]<=0):raise ValueError("point behind lens")
    reproj=cv.projectPoints(xyz,r,t,K,None)[0].reshape(-1,2)
    errors=np.linalg.norm(reproj-uv,axis=1)
    matrix=np.eye(4)
    matrix[:3,:3]=R.T@np.diag([1,-1,-1])
    matrix[:3,3]=(-R.T@t).ravel()
    permitted=bool(errors[checks].max()<=3 and errors[idx].max()<=3)
    summary=dict(inliers=len(idx),total_fit=len(train),check_max_px=float(errors[checks].max()),
                 inlier_rms_px=float(np.sqrt(np.mean(errors[idx]**2))),eligible=permitted)
    if permitted:
        data=dict(width=width,height=height,fx=fx,matrix=matrix.tolist(),
                  probes=[dict(xyz_m=xyz[k].tolist(),xy_px=uv[k].tolist()) for k in checks],
                  input_sha256=hashlib.sha256(source.read_bytes()).hexdigest())
        (out/"camera.json").write_text(json.dumps(data,indent=2,allow_nan=False),encoding="utf8")
    return dict(summary=summary,operations=["native align --spec camera.json on a trusted source" if permitted
                     else "withheld error exceeds 3 px, check lens and point registration"],
                observed=points,inferred_world_from_camera=matrix.tolist(),residuals_px=errors.tolist(),
                excluded_fit=sorted(set(train.tolist())-set(idx.tolist())),checks=checks,
                limits="Centered pinhole, square pixels and known focal length. Inferred metric pose only if world scale is correct. Rectify distortion first.")
