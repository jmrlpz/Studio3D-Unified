"""Blender child job. Inputs are JSON, never expressions. Original file is never saved."""
import bpy, json, sys, math, time, hashlib, os
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import studio, geometry

op, folder, *cfg=sys.argv[sys.argv.index("--")+1:]
out=Path(folder)
spec=json.loads(Path(cfg[0]).read_text(encoding="utf-8-sig")) if cfg else {}
if op in ("build","swatch"): bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
begin=time.monotonic()
def write(path,data):
    tmp=out/(path+".tmp")
    tmp.write_text(json.dumps(data,indent=2,allow_nan=False)+"\n",encoding="utf8")
    tmp.replace(out/path)

def save(name):
    bpy.ops.wm.save_as_mainfile(filepath=str(out/(name+".blend")),copy=True,relative_remap=True)

def prepare():
    if scene.camera is None: raise ValueError("set an active camera")
    scene.render.engine="CYCLES"
    scene.render.use_compositing=False
    scene.render.use_sequencer=False
    scene.cycles.samples=min(256,max(1,int(spec.get("samples",8))))
    scene.cycles.use_denoising=True
    scene.cycles.use_adaptive_sampling=False
    scene.cycles.seed=18
    scene.cycles.device="CPU"
    device=spec.get("device","CPU")
    if device!="CPU":
        prefs=bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type=device
        prefs.refresh_devices()
        for item in prefs.devices: item.use=item.type==device
        if not any(item.use for item in prefs.devices): raise ValueError("no "+device+" device. Retry with CPU")
        scene.cycles.device="GPU"
    r=scene.render
    r.resolution_percentage=100
    r.resolution_x=min(2048,max(64,int(spec.get("width",480))))
    r.resolution_y=min(2048,max(64,int(spec.get("height",360))))
    r.image_settings.file_format="PNG"
    r.image_settings.color_mode="RGB"
    r.image_settings.color_depth="8"
    r.use_border=False
    r.use_file_extension=True

def measure(path):
    im=bpy.data.images.load(str(path),check_existing=False)
    try:
        buf=np.empty(len(im.pixels),dtype=np.float32)
        im.pixels.foreach_get(buf)
        rgb=buf.reshape((-1,4))[:,:3]
        y=rgb@np.array([.2126,.7152,.0722],dtype=np.float32)
        return dict(mean=float(y.mean()),p95=float(np.percentile(y,95)),
                    clip=float(np.mean(np.max(rgb,axis=1)>=.991)),dark=float(np.mean(y<.002)))
    finally: bpy.data.images.remove(im)

def render(name):
    start=time.monotonic()
    path=out/(name+".png")
    scene.render.filepath=str(path)
    bpy.ops.render.render(write_still=True)
    return {"file":path.name,"seconds":round(time.monotonic()-start,3),"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
            "ev":scene.view_settings.exposure,"image":measure(path)}

def swatch():
    kind=spec.get("kind","ceramic")
    rough=spec.get("roughness",[.18,.36,.6])
    if not 1<=len(rough)<=6: raise ValueError("choose 1-6 variants")
    bpy.ops.mesh.primitive_cube_add(size=1,location=(0,0,-.01))
    base=bpy.context.object
    base.dimensions=(3,3,.02)
    base.data.materials.append(studio.material("ceramic",(.18,.18,.18),relief=0))
    for i,r in enumerate(rough):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=80,ring_count=48,radius=.045,location=((i-(len(rough)-1)/2)*.109,0,.045))
        bpy.ops.object.shade_smooth()
        item=bpy.context.object
        item.name=f"{kind} r={r}"
        item.data.materials.append(studio.material(kind,roughness=float(r),color=spec.get("color")))
    scene.world=bpy.data.worlds.new("Neutral")
    scene.world.color=(.22,.22,.22)
    studio.camera((0,-.21*max(2,len(rough)),.08+.04*len(rough)),(0,0,.048),56)
    lamp=studio.area("Test source",(-.18,-.22,.35),(0,0,.04),8,.23,height=.28)
    prepare()
    first=render("broad")
    save("broad")
    lamp.location=(-.42,.07,.12)
    lamp.data.size=.055
    studio.aim(lamp,(0,0,.04))
    second=render("grazing")
    save("grazing")
    return {"summary":{"kind":kind,"left_to_right":rough},"renders":[first,second]}

def diagnose(report,sample,target):
    rows=[]
    name=spec.get("subject","scene")
    def issue(where,key,observation,cause,confidence,action,params,gain,risk):
        rows.append(dict(subject=where,parameter=key,observed=observation,hypothesis=cause,confidence=confidence,
                         operation=action,parameters=params,expected=gain,risk=risk,evidence=sample["file"]))
    gap=report.get("gap_m",0)
    if abs(gap)>spec.get("gap_tolerance",.0001):
        issue(name,"matrix_world.translation.z",gap,"visible mesh offset from declared support plane","high for flat support",
              "translate vertically",{"dz_m":-gap},"reduce ground clearance error","may bury sloped or intentionally suspended geometry")
    diff=target-sample["image"]["mean"]
    if abs(diff)>spec.get("luma_tolerance",.02):
        ev=max(-2,min(2,math.log2(max(.0001,target)/max(.0001,sample["image"]["mean"]))))
        issue("frame","view_settings.exposure",sample["image"],"scene exposure or different light distribution","medium",
              "test display exposure bracket",{"delta_ev":ev},"match target mean","highlight clipping or lost mood")
    obj=report["objects"].get(name,{})
    if obj.get("mixed_winding") or obj.get("signed_volume_m3",1)<0:
        issue(name,"mesh.polygons",{"mixed":obj["mixed_winding"],"signed_volume":obj.get("signed_volume_m3")},
              "inconsistent or inward normals","high for closed solids","recalculate outside on a copy",{},
              "remove inverted faces","open or nested shells need manual review")
    return rows

def cycle():
    prepare()
    start=scene.view_settings.exposure
    obj=bpy.data.objects.get(spec.get("subject",""))
    before=geometry.audit(spec)
    first=render("baseline")
    target=float(spec.get("target_luma",first["image"]["mean"]))
    if "reference" in spec:
        target=measure((Path(cfg[0]).parent/spec["reference"]).resolve(strict=True))["mean"]
    if not 0<=target<=1: raise ValueError("target_luma in [0,1]")
    diag=diagnose(before,first,target)
    gap_tol=max(1e-7,float(spec.get("gap_tolerance",.0001)))
    tol=max(.001,float(spec.get("luma_tolerance",.02)))
    def cost(geo,img):
        m=img["image"]
        return [abs(geo.get("gap_m",0))/gap_tol,abs(m["mean"]-target)/tol,
                max(0,m["clip"]-max(first["image"]["clip"],spec.get("clip_limit",.005)))*1000]
    best=cost(before,first)
    chosen="baseline"
    history=[dict(first,cost=best)]
    save(chosen)
    journal={"diagnoses":diag,"trials":history,"target":target,"before":before,"selected":chosen,
             "acceptance":"Technical targets only. Send chosen and baseline frames for visual review."}
    write("journal.json",journal)
    move=abs(before.get("gap_m",0))>gap_tol
    if move:
        if obj.parent or obj.constraints or obj.rigid_body or obj.animation_data or obj.library:
            raise ValueError("auto-contact requires editable unparented, static mesh. Inspect journal.json")
        if abs(before["gap_m"])>float(spec.get("max_move_m",.2)): raise ValueError("gap exceeds move budget")
        studio.settle(obj,before["support_z"]/before["units_m_per_bu"])
    revised=geometry.audit(spec)
    delta=next((d["parameters"]["delta_ev"] for d in diag if "delta_ev" in d["parameters"]),0)
    trials=([0] if move else [])+list(spec.get("bracket",[delta,delta*.5,delta*1.5] if delta else []))
    stalls=0
    for i,ev in enumerate(dict.fromkeys(trials)):
        if i>=min(10,int(spec.get("max_trials",4))) or time.monotonic()-begin>float(spec.get("seconds",300)): break
        if not math.isfinite(ev) or abs(ev)>4: raise ValueError("EV deltas limited to four stops")
        scene.view_settings.exposure=start+ev
        label="try-%02d"%i
        trial=render(label)
        score=cost(revised,trial)
        keep=score[2]<=best[2] and score[0]<=best[0]+.001 and score[1]<=best[1]+(.25 if score[0]<best[0] else .02) and sum(score)<sum(best)-.001
        history.append(dict(trial,cost=score,kept=keep))
        if keep:
            best=score
            chosen=label
            save(label)
            stalls=0
        else: stalls+=1
        journal.update(selected=chosen,after_geometry=revised)
        write("journal.json",journal)
        if all(x<=1 for x in best): break
        if stalls>=2 and not any(v*delta>0 for v in list(dict.fromkeys(trials))[i+1:]): break
    chosen_scene=out/(chosen+".blend")
    import shutil
    shutil.copyfile(chosen_scene,out/"selected.blend")
    journal["summary"]={"selected":chosen,"met_targets":max(best)<=1,"renders":len(history),
                        "technical_cost":best,"stop":"criteria" if max(best)<=1 else "reassess lighting, geometry or budget"}
    return journal

def align():
    from mathutils import Matrix, Vector
    from bpy_extras.object_utils import world_to_camera_view
    if scene.unit_settings.scale_length!=1:raise ValueError("use metre units")
    w,h=spec["width"],spec["height"]
    fx=spec["fx"]
    mat=np.asarray(spec["matrix"],dtype=float)
    if (mat.shape!=(4,4) or not np.isfinite(mat).all() or
        not np.allclose(mat[3],[0,0,0,1]) or not np.allclose(mat[:3,:3].T@mat[:3,:3],np.eye(3),atol=1e-6)
        or np.linalg.det(mat[:3,:3])<.999 or not .2*w<fx<10*w or not (64<=w<=2048 and 64<=h<=2048)):
        raise ValueError("invalid pose")
    cam=studio.camera((0,-1,1),(0,0,0),lens=36*fx/w)
    cam.name="Studio3D calibrated"
    cam.matrix_world=Matrix(mat.tolist())
    scene.render.pixel_aspect_x=scene.render.pixel_aspect_y=1
    scene.render.resolution_x=w
    scene.render.resolution_y=h
    scene.render.resolution_percentage=100
    bpy.context.view_layer.update()
    errors=[]
    for row in spec["probes"]:
        x,y,z=world_to_camera_view(scene,cam,Vector(row["xyz_m"]))
        if z<=0:raise ValueError("non-positive depth")
        errors.append(math.dist((w*x,h*(1-y)),row["xy_px"]))
    if len(errors)<2 or max(errors)>3.01 or not all(math.isfinite(x) for x in errors):
        raise ValueError("camera failed independent Blender projection")
    save("aligned")
    prepare()
    return {"summary":{"camera":cam.name,"max_error_px":max(errors)},"check_errors_px":errors,"render":render("aligned")}

write("request.json",spec)
if op=="build":
    import construct
    objects=construct.build(spec)
    prepare()
    data={"summary":{"built":list(objects)}}
    if spec.get("preview",True): data["render"]=render("preview")
    save("scene")
elif op=="align": data=align()
elif op=="swatch": data=swatch()
elif op=="cycle": data=cycle()
elif op=="capture":
    prepare()
    frames=spec.get("frames",[scene.frame_current])
    if not 1<=len(frames)<=96: raise ValueError("capture budget is 1-96 frames")
    results=[]
    for i,frame in enumerate(frames):
        scene.frame_set(int(frame))
        results.append(dict(render("view-%03d"%i),frame=frame))
        write("journal.json",results)
    data={"summary":{"frames":len(results)},"captures":results}
else:
    data=geometry.audit(spec)
    data["summary"]={"objects":len(data["objects"]),"warnings":len(data["warnings"]),"gap_m":data.get("gap_m")}
data.update(seconds=time.monotonic()-begin,blender=bpy.app.version_string)
write("report.json",data)
