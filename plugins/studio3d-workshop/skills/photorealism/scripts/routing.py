"""Small, offline dispatcher. Optional vision and native modules load on demand."""
import json, math, os, platform, shutil, subprocess, sys, tempfile
from pathlib import Path
from importlib.util import find_spec

HERE = Path(__file__).resolve().parent
SKILLS = HERE.parents[1]
AXES = ("execution","integrity","reference","physical","visual","performance","functional")
CAPS = ("execution","filesystem","vision","video","spatial","reasoning","adherence",
        "autonomy","recovery","tools","mcp","native","rendering","gpu","programming","tool_reliability","memory_ok")
def blender_path(given=None):
    if given:
        return str(Path(given).resolve()) if Path(given).is_file() else shutil.which(given)
    found = os.environ.get("STUDIO3D_BLENDER") or shutil.which("blender")
    if found:
        return found
    if sys.platform == "win32":
        base = Path(os.environ.get("ProgramFiles","C:/Program Files"))/"Blender Foundation"
        return next((str(p) for p in sorted(base.glob("Blender */blender.exe"),reverse=True)),None)
    mac = Path("/Applications/Blender.app/Contents/MacOS/Blender")
    return str(mac) if mac.is_file() else None

def inspect_host(args):
    host={"python":sys.version.split()[0],"system":platform.system(),
          "modules":{k:find_spec(k) is not None for k in ("numpy","cv2","PIL","onnxruntime")},
          "paths":{k:shutil.which(k) for k in ("node","ffmpeg","ffprobe","godot","UnrealEditor","nvidia-smi")},
          "blender":blender_path(args.blender)}
    if args.project:
        root=Path(args.project).resolve(strict=True)
        host["free_mib"]=shutil.disk_usage(root).free//1048576
        try:
            with tempfile.TemporaryFile(dir=root) as f:
                f.write(b"readback")
                f.seek(0)
                host["project_writable"]=f.read()==b"readback"
        except OSError:
            host["project_writable"]=False
    if args.probe:
        for label,exe,argv in [
                ("gpu",host["paths"]["nvidia-smi"],["--query-gpu=name,memory.total,memory.free","--format=csv,noheader,nounits"]),
                ("ffmpeg",host["paths"]["ffmpeg"],["-version"]),
                ("blender",host["blender"],["-b","--factory-startup","--disable-autoexec","--python-exit-code","3",
                 "--python-expr","import bpy; print('PDEV_READY',bpy.app.version_string,len(bpy.context.scene.objects))"])]:
            if not exe: continue
            try:
                proc=subprocess.run([exe,*argv],timeout=20,capture_output=True,text=True,errors="replace")
                lines=proc.stdout.splitlines()
                if label=="blender": lines=[l for l in lines if l.startswith("PDEV_READY")]
                host[label+"_probe"]=lines[0][:180] if not proc.returncode and lines else "failed"
            except (OSError,subprocess.SubprocessError) as exc:
                host[label+"_probe"]=str(exc)[:180]
    return host

def route(a):
    if a.challenge:
        return {"instruction":"Return a JSON object containing only span, support and retry. Use numbers for the first two. Use a boolean for retry.",
                "task":"A 2 m tall object centered at z=3 is scaled 1.5x about its center. Give its new height (span), the z shift to rest it on z=0 (support), and whether to blindly retry an identical failed edit twice (retry).",
                "scope":"A tiny calibration of this response only. Supply it to --answers."}
    host=inspect_host(a)
    caps=dict.fromkeys(CAPS)
    caps["execution"]=True
    caps["filesystem"]=host.get("project_writable")
    caps["native"]=True if str(host.get("blender_probe")).startswith("PDEV_READY") else None
    if "gpu_probe" in host:
        try:
            host["free_gpu_mib"]=int(host["gpu_probe"].split(",")[-1])
            caps["gpu"]=True
        except ValueError: pass
    supplied=load(a.capabilities) if a.capabilities else {}
    if not isinstance(supplied,dict) or set(supplied)-set(CAPS)-{"context_tokens"}:
        raise ValueError("unknown capability, see --help")
    if any(v is not None and type(v)!=bool for k,v in supplied.items() if k!="context_tokens"):
        raise ValueError("capabilities must be boolean or null")
    context=supplied.get("context_tokens")
    if context is not None and (type(context)!=int or context<1): raise ValueError("invalid context_tokens")
    caps.update(supplied)
    if a.answers:
        r=load(a.answers)
        caps.update(adherence=isinstance(r,dict) and set(r)=={"span","support","retry"} and
                    all(type(r[k]) in (int,float) for k in ("span","support")) and type(r["retry"])==bool,
                    spatial=isinstance(r,dict) and r.get("support")==-1.5,
                    reasoning=isinstance(r,dict) and r.get("span")==3,recovery=isinstance(r,dict) and r.get("retry") is False)
    tier=(4 if caps["video"] and caps["vision"] and caps["autonomy"] and caps["reasoning"] else
          3 if caps["vision"] else 2) if caps["execution"] else int(bool(caps["vision"] or caps["video"]))
    catalog=load(HERE.parent/"references"/"routes.json")
    import re
    terms=a.goal.casefold()
    words=set(re.findall(r'[a-z0-9]+',terms))
    identity=catalog.get('studio3d-identity',{})
    motion=catalog.get('studio3d-movement',{}).pop('continuity',None)
    if motion and words.intersection(motion['terms']):
        catalog['studio3d-movement']=motion
    surface=catalog.get('studio3d-surfaces',{})
    finish=surface.pop('finish',None)
    if finish and words.intersection(finish['terms']):
        catalog['studio3d-surfaces']=finish
    photo=identity.pop('photo',None)
    if photo and words.intersection(photo['terms']) and not words.intersection({'fit','registered','calibrated','mask'}):
        catalog['studio3d-identity']=photo
    active=[(name,row) for name,row in catalog.items() if any(t in terms for t in row["terms"])]
    active.sort(key=lambda pair:(pair[1] is not motion,pair[1] is not finish,-sum(t in terms for t in pair[1]["terms"])))
    if tier<2:
        active=[("universal-prompting",catalog["universal-prompting"])]
        steps=["describe the subject in physical terms" if not tier else "compare a wide view and native crops, list corrections"]
    else:
        active=[item for item in active if item[0]!="universal-prompting"]
        steps=["preserve native project and lock one view"]
        if caps["programming"] is False or caps["tool_reliability"] is False: steps.append("use one validated JSON request and check its output before the next operation")
        if caps["filesystem"] is False: steps.append("handoff to a writable native host before editing")
        if not caps["spatial"]: steps+=["measure dimensions, support plane and projected bounds with native audit"]
        if not caps["adherence"] or not caps["reasoning"]: steps+=["verify one change against one criterion"]
        if not caps["recovery"]: steps+=["use bounded cycle and retain the best verified copy"]
        if not caps["vision"]: steps+=["use inspect or clip, send actual frames to an independent visual reviewer"]
        elif not caps["video"] and any(t in terms for t in ["motion","animation","video"]): steps+=["clip then inspect adjacent frames"]
        steps+=["assess each required axis separately"]
    limit=1 if context and context<8192 else 4
    selected=[]
    for name,row in active[:limit]:
        selected.append(dict(skill=name,installed=(SKILLS/name/"SKILL.md").is_file(),**{k:v for k,v in row.items() if k!="terms"}))
    return {"tier":tier,"goal":a.goal,"capabilities":caps,"declared":list(supplied),"calibrated":bool(a.answers),
            "host":host,"skills":selected,"steps":steps,"entry":str(HERE/"pdev.py"),
            "preview":dict(width=480 if host.get("free_gpu_mib",0)<2048 or caps["memory_ok"] is False else 800,samples=12),
            "note":"Unknown is null. Local tool availability does not prove model ability. Hints never restrict native work."}

def assess(a):
    project=Path(a.project).resolve(strict=True)
    doc=load(a.manifest)
    required=doc.get("required",list(AXES[:-1]))
    if doc.get("interactive") is True and isinstance(required,list): required=list(dict.fromkeys(required+["functional"]))
    if not isinstance(required,list) or not required or set(required)-set(AXES): raise ValueError("invalid required axes")
    if doc.get("photographic",True):
        required=list(dict.fromkeys(required+["execution","integrity","physical","visual"]))
    outcomes={}
    for axis in AXES:
        row=doc.get(axis,{})
        reasons=[]
        claim=row.get("status","unverified")
        if claim not in ("pass","fail","unverified","blocked","na"): raise ValueError("invalid status")
        if claim=="pass":
            for k in ("method","notes"):
                if not isinstance(row.get(k),str) or not row[k].strip(): reasons.append("missing "+k)
            artifacts=row.get("evidence",[])
            if not artifacts: reasons.append("supply hashed evidence")
            images=set()
            for art in artifacts:
                try:
                    f=safe(project,art["path"])
                    if not f.is_file() or not f.stat().st_size or digest(f)!=art["sha256"]:
                        reasons.append("absent or changed: "+art["path"])
                        continue
                    if f.suffix.lower() in (".png",".jpg",".jpeg",".webp",".tiff",".tif"):
                        from PIL import Image
                        with Image.open(f) as pic: pic.verify()
                        with Image.open(f) as pic: pic.load()
                        images.add(art["sha256"])
                except (ValueError,OSError,ImportError,KeyError,TypeError) as exc:
                    reasons.append("evidence error: "+str(exc)[:140])
            if axis in ("visual","reference"):
                if len(images)<(2 if axis=="reference" else 1): reasons.append("supply decoded view(s)")
                reviewer=row.get("reviewer","")
                if not isinstance(reviewer,str) or not reviewer.strip() or not doc.get("producer") or reviewer.strip().casefold()==doc["producer"].strip().casefold() or row.get("vision") is not True or row.get("independent") is not True:
                    reasons.append("route original renders to a different visual evaluator")
            if axis=="performance" and not row.get("device"): reasons.append("identify measured device")
        outcomes[axis]={"status":"unverified" if reasons else claim,"issues":reasons}
    ok=all(outcomes[k]["status"]=="pass" for k in required) and not any(r["status"]=="fail" for r in outcomes.values())
    return {"required":required,"axes":outcomes,"review_record_complete":ok,
            "note":"Hashes and review declarations checked. Identity, observations and artistic quality require external judgment."}

def native(a):
    exe=blender_path(a.blender)
    if not exe: raise ValueError("Blender not found. Supply --blender PATH.")
    dest=Path(a.out).resolve()
    if dest.exists() and (dest.is_file() or any(dest.iterdir())): raise ValueError("use a fresh output folder")
    cmd=[exe,"-b","--factory-startup","--disable-autoexec"]
    if a.scene:
        scene=Path(a.scene).resolve(strict=True)
        if scene.suffix.lower()!=".blend": raise ValueError("supply a trusted .blend")
        cmd.append(str(scene))
    elif a.action not in ("swatch","build"): raise ValueError("provide --scene")
    cmd+=["--python-exit-code","3","-P",str(HERE/"cycles_lab.py"),"--",a.action,str(dest)]
    if a.spec: cmd.append(str(Path(a.spec).resolve(strict=True)))
    dest.mkdir(exist_ok=True,parents=True)
    try:
        with (dest/"blender.log").open("xb") as log:
            proc=subprocess.run(cmd,timeout=a.timeout,stdout=log,stderr=subprocess.STDOUT)
    except subprocess.TimeoutExpired:
        raise ValueError("budget exceeded, partial results retained in "+str(dest))
    report=dest/"report.json"
    if proc.returncode or not report.exists(): raise ValueError("see "+str(dest/"blender.log"))
    data=load(report)
    return {"report":str(report),**data.get("summary",{})}

def milestone(a):
    from datetime import datetime,timezone
    root=Path(a.project).resolve(strict=True)
    ledger=safe(root,".photorealism/history.jsonl")
    rows=[]
    if ledger.exists():
        for i,line in enumerate(ledger.read_text(encoding="utf8").splitlines(),1):
            try: rows.append(json.loads(line))
            except ValueError: raise ValueError(f"partial history row {i}. Preserve a copy and restore the last complete line")
    if a.result:
        if not a.step or not a.next: raise ValueError("supply --step and --next")
        if a.seconds<0 or not math.isfinite(a.seconds): raise ValueError("invalid elapsed seconds")
        evidence={}
        for path in a.include:
            f=safe(root,path)
            if not f.is_file() or f.resolve()==ledger.resolve(): raise ValueError("supply evidence files, not the ledger")
            evidence[path]=digest(f)
        row=dict(utc=datetime.now(timezone.utc).isoformat(),step=a.step,result=a.result,
                 next=a.next,seconds=a.seconds,evidence=evidence)
        ledger.parent.mkdir(exist_ok=True)
        with ledger.open("a",encoding="utf8") as stream:
            stream.write(json.dumps(row)+"\n")
            stream.flush()
            os.fsync(stream.fileno())
        rows.append(row)
    used=sum(r["seconds"] for r in rows)
    repeat=len(rows)>1 and rows[-1]["step"]==rows[-2]["step"] and all(r["result"]=="fail" for r in rows[-2:])
    stale=[]
    if rows:
        for p,h in rows[-1]["evidence"].items():
            f=safe(root,p)
            if not f.is_file() or digest(f)!=h: stale.append(p)
    return {"rows":len(rows),"last":rows[-1] if rows else None,"changed":stale,"recorded_seconds":used,
            "reassess":repeat,"remaining_seconds":a.budget-used if a.budget is not None else None,
            "advice":"change strategy and preserve last working copy" if repeat else "verify changed inputs before reuse"}

def run(a):
    if a.op=="route": result=route(a)
    elif a.op=="assess": result=assess(a)
    elif a.op=="log": result=milestone(a)
    elif a.op=="native": result=native(a)
    else:
        try: import sight
        except ImportError as exc: raise ValueError("Vision requires NumPy and OpenCV. "+str(exc))
        result=sight.run(a)
    output(result,getattr(a,"json",None))
    return 2 if a.op=="assess" and not result["review_record_complete"] else 0

def register(sub,emit,reader,contain,checksum):
    global output,load,safe,digest
    output,load,safe,digest=emit,reader,contain,checksum
    def parser(name,description):
        c=sub.add_parser(name,help=description,description=description)
        c.set_defaults(func=run,op=name)
        return c
    r=parser("route","Probe available tools and plan a task. Capability keys: "+", ".join(CAPS)+", context_tokens")
    r.add_argument("goal",nargs="?",default="3D scene")
    r.add_argument("--capabilities",help="local JSON of observed or declared abilities")
    for opt in ("answers","project","blender","json"): r.add_argument("--"+opt)
    for opt in ("challenge","probe"): r.add_argument("--"+opt,action="store_true")
    r=parser("assess","Check independent review records and separate acceptance axes")
    for opt in ("project","manifest"): r.add_argument("--"+opt,required=True)
    r.add_argument("--json")
    r=parser("log","Append or resume a project milestone with optional elapsed-time budget")
    r.add_argument("--project",required=True)
    r.add_argument("--step")
    r.add_argument("--result",choices=["fail","pass","blocked","partial"])
    r.add_argument("--next")
    r.add_argument("--seconds",type=float,default=0)
    r.add_argument("--budget",type=float)
    r.add_argument("--include",action="append",default=[])
    r=parser("native","Audit, render and optimize a trusted Blender project in a fresh output directory")
    r.add_argument("action",choices=["build","audit","cycle","swatch","capture","align"])
    for opt in ("scene","blender","spec","out"): r.add_argument("--"+opt,required=opt=="out")
    r.add_argument("--timeout",type=int,default=600)
    for op,desc in [("pose","Solve a pinhole camera from measured landmarks"),("inspect","Measure a frame, subject mask, reference or local relative depth"),
                    ("clip","Extract ordered frames, motion, tracks and shot changes"),
                    ("stereo","Measure calibrated rectified depth and reconstruct sparse points")]:
        r=parser(op,desc)
        r.add_argument("input")
        r.add_argument("--out",required=True)
        if op=="inspect":
            for opt in ("reference","mask","reference-mask","depth","sha256","landmarks"): r.add_argument("--"+opt)
            r.add_argument("--roi",type=int,nargs=4,metavar=("X","Y","W","H"))
        if op=="clip":
            r.add_argument("--budget",type=int,default=16)
            r.add_argument("--seconds",type=float,default=15)
            r.add_argument("--start",type=float,default=0)
            r.add_argument("--fx",type=float,help="calibrated horizontal focal length in pixels of original video")
        if op=="stereo":
            r.add_argument("right")
            for opt in ("fx","baseline-m"): r.add_argument("--"+opt,required=True,type=float)
