"""Offline production evidence bundles. A receipt authenticates bytes, not artistic quality."""
from __future__ import annotations
import argparse
import hashlib
import json
import math
import re
import struct
import sys
from pathlib import Path, PureWindowsPath

FORMAT = "studio3d.production-evidence/1"
ROLES = {"editable", "runtime", "native_readback", "render", "capture", "geometry", "motion", "measurement", "material", "environment", "verification", "reference", "interaction", "film"}
KEYS = ("camera_to_world", "horizontal_fov_deg", "size_px", "exposure_ev", "lighting_id", "renderer_id", "samples", "seed", "time_seconds")
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}\Z")


class Hold(ValueError):
    """The supplied evidence is insufficient to admit the bundle."""


def demand(ok, msg):
    if not ok:
        raise Hold(msg)


def named(v):
    return isinstance(v, str) and ID.fullmatch(v) is not None


def read_json(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            demand(key not in result, f"Duplicate JSON field {key!r}; fix the source, not the lock.")
            result[key] = value
        return result
    with path.open(encoding="utf-8-sig") as f:
        return json.load(f, object_pairs_hook=unique, parse_constant=lambda s: (_ for _ in ()).throw(Hold(f"Non-finite number: {s}")))


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def inside(root, rel):
    demand(isinstance(rel, str) and rel and "\\" not in rel and ":" not in rel, "Use a relative slash-delimited artifact path.")
    p = Path(rel)
    demand(not p.is_absolute() and not PureWindowsPath(rel).drive and ".." not in p.parts and "." != rel, f"Path outside the bundle: {rel}.")
    f = (root / p).resolve()
    demand(f.is_relative_to(root) and f.is_file(), f"Missing artifact or outside root: {rel}.")
    return f


def finite(v):
    return type(v) in (int, float) and math.isfinite(v)


def matrix(m):
    demand(isinstance(m, list) and len(m)==16 and all(finite(x) for x in m), "Provide a row-major camera-to-world 4x4 matrix.")
    demand(all(abs(a-b)<1e-5 for a,b in zip(m[12:], [0,0,0,1])), "Invalid homogeneous camera transform.")
    axes=[m[i:i+3] for i in (0,4,8)]
    for i in range(3):
        for j in range(3):
            demand(abs(sum(a*b for a,b in zip(axes[i],axes[j]))-int(i==j))<1e-4, "Camera basis is scaled or skewed; export a rigid camera transform.")
    a,b,c=axes
    det=a[0]*(b[1]*c[2]-b[2]*c[1])-a[1]*(b[0]*c[2]-b[2]*c[0])+a[2]*(b[0]*c[1]-b[1]*c[0])
    demand(det>0, "Camera is mirrored, not a right-handed Blender camera.")


def png(path):
    from PIL import Image
    with Image.open(path) as im:
        demand(im.format=="PNG", f"Expected native PNG, got {im.format}: {path.name}")
        size=list(im.size)
        im.verify()
    # Code-value extrema on a diagnostic RGB8 conversion are a warning witness,
    # not exposure metering, segmentation or a universal artistic acceptance gate.
    with Image.open(path) as im:
        rgb=im.convert("RGB")
        hist=rgb.histogram()
    n=size[0]*size[1]
    return size, {"pixels":n,"fraction_rgb8_min":[round(hist[256*c]/n,6) for c in range(3)],"fraction_rgb8_max":[round(hist[256*c+255]/n,6) for c in range(3)]}


def validate_controls(v, scene, render, renderer_fingerprint, actual_size):
    demand(isinstance(v, dict) and v.get("scene_id")==scene and v.get("render_id")==render, f"Capture must identify scene and render '{render}'.")
    demand(v.get("png_sha256")==renderer_fingerprint, f"{render}: capture was not issued for these PNG bytes. Regenerate the witness at capture time.")
    matrix(v.get("camera_to_world"))
    demand(v.get("size_px")==actual_size, f"{render}: actual PNG dimensions do not match the capture.")
    demand(finite(v.get("horizontal_fov_deg")) and 0<v["horizontal_fov_deg"]<180, f"{render}: invalid field of view.")
    for k in ("exposure_ev","time_seconds"):
        demand(finite(v.get(k)), f"{render}: missing numeric {k}.")
    for k in ("lighting_id","renderer_id"):
        demand(named(v.get(k)), f"{render}: missing {k}.")
    for k in ("samples","seed"):
        demand(type(v.get(k)) is int and v[k]>=(1 if k=="samples" else 0), f"{render}: invalid {k}.")


def glb(path):
    with path.open("rb") as f:
        h=f.read(20)
        demand(len(h)==20 and h[:4]==b'glTF', f"{path.name}: not a GLB.")
        ver,size,ln=struct.unpack("<3I",h[4:16])
        demand(ver==2 and size==path.stat().st_size and h[16:20]==b"JSON" and 1<=ln<=min(size-20,32*1024*1024), f"{path.name}: bad GLB length/version.")
        doc=json.loads(f.read(ln).decode("utf8").strip())
        demand(doc.get("asset",{}).get("version")=="2.0" and len(doc.get("meshes",[]))>0, f"{path.name}: no runtime mesh.")


def validate(plan, root, seal=False):
    root=Path(root).resolve(strict=True)
    demand(isinstance(plan,dict) and plan.get("format")==FORMAT and named(plan.get("scene_id")), "Expected production-evidence/1 and a stable scene_id.")
    demand(plan.get("units")=="m" and plan.get("up")=="Z" and plan.get("camera_axes")=="blender:-Z-forward,+Y-up", "Declare native meters, Z up and Blender camera coordinates.")
    items=plan.get("artifacts"); demand(isinstance(items,list) and 0<len(items)<=2000,"Provide 1..2000 artifacts.")
    records,paths,hashes,seen_paths={},{},{},set()
    for a in items:
        demand(isinstance(a,dict) and named(a.get("id")) and a.get("role") in ROLES, "Each artifact needs a unique id and supported role.")
        k=a["id"]; demand(k not in records, f"Duplicate artifact id: {k}.")
        p=inside(root,a.get("path")); demand(p not in seen_paths, f"Duplicate physical artifact: {p.name}.")
        seen_paths.add(p); h=digest(p)
        if seal and "sha256" not in a: a["sha256"]=h
        demand(a.get("sha256")==h, f"{k}: bytes changed or digest missing; recover the original or seal a distinct derivative.")
        records[k]=a;paths[k]=p;hashes[k]=h
    deps={}
    for k,a in records.items():
        d=a.get("uses",[]);demand(isinstance(d,list) and all(isinstance(x,str) and x in records for x in d) and len(set(d))==len(d), f"{k}: undeclared or duplicate dependency.")
        deps[k]=set(d)
        if a["role"]=="runtime": glb(paths[k])
        if a["role"]=="editable": demand(paths[k].suffix.lower()==".blend", f"{k}: editable master must be a native .blend.")
        if a["role"]=="native_readback":
            v=read_json(paths[k]); demand(isinstance(v,dict) and v.get("scene_id")==plan["scene_id"] and v.get("native_reopen") is True and v.get("autoexec_enabled") is False, f"{k}: expected script-disabled native reopen witness.")
            master=v.get("editable_id")
            demand(isinstance(master,str) and master in deps[k] and records[master]["role"]=="editable" and v.get("editable_sha256")==hashes[master], f"{k}: native readback is not bound to the declared editable master.")
            demand(type(v.get("mesh_objects")) is int and v["mesh_objects"]>0, f"{k}: reopened scene has no measured mesh objects.")
    remaining=set(deps)
    while remaining:
        ready={k for k in remaining if not deps[k]&remaining}
        demand(ready,"Cyclic dependency graph: separate inputs, derivatives, and verification.");remaining-=ready
    pairs=plan.get("comparisons",[]);demand(isinstance(pairs,list), "Expected a list of rendered comparisons.")
    pids=set();dimensions=[]
    for q in pairs:
        demand(isinstance(q,dict) and named(q.get("id")) and q["id"] not in pids, "Every comparison needs a unique id.")
        pids.add(q["id"]);controls=[];image_stats={}
        for side in ("before","after"):
            k,clk=q.get(side),q.get(side+"_capture")
            demand(isinstance(k,str) and k in records and records[k]["role"]=="render" and isinstance(clk,str) and clk in records and records[clk]["role"]=="capture" and k in deps[clk], f"{q['id']}: declare the {side} PNG, capture JSON, and its uses link.")
            v=read_json(paths[clk]); sz,image_stats[side]=png(paths[k]);validate_controls(v,plan["scene_id"],k,hashes[k],sz)
            master_hashes={hashes[m] for m in deps[k] if records[m]["role"]=="editable"}
            if master_hashes:
                demand(v.get("editable_sha256") in master_hashes, f"{k}: capture cannot be traced to its declared editable master.")
            controls.append(v)
        demand(q["before"]!=q["after"], f"{q['id']}: before and after must be distinct submissions.")
        changes=[k for k in KEYS if controls[0][k]!=controls[1][k]]
        allowed=q.get("intervention",[])
        demand(isinstance(allowed,list) and all(k in ("lighting_id","exposure_ev") for k in allowed) and len(allowed)==len(set(allowed)), "Only an explicitly named light or exposure study may unlock those controls.")
        demand(set(changes)==set(allowed), f"{q['id']}: observed changed controls {changes}; declared {allowed}. Re-render or label the changed intervention.")
        dimensions.append({"id":q["id"],"size_px":controls[0]["size_px"],"changed_controls":changes,"identical_png":hashes[q["before"]]==hashes[q["after"]],"encoded_extrema":image_stats})
    roles={a["role"] for a in records.values()}
    return {"status":"verified","scope":"artifact bytes, relationships and recorded capture controls only; artistic quality and physical correctness require inspection","scene_id":plan["scene_id"],"artifacts":len(items),"roles":sorted(roles),"native_readback_present":"native_readback" in roles,"runtime_present":"runtime" in roles,"comparisons":dimensions}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    sp=p.add_subparsers(dest="cmd",required=True)
    s=sp.add_parser("seal",help="verify an evidence plan; write a NEW lock only");s.add_argument("plan",type=Path);s.add_argument("lock",type=Path)
    v=sp.add_parser("verify",help="recheck original hashes, controls and native/runtime evidence");v.add_argument("lock",type=Path)
    for a in (s,v):a.add_argument("--root",type=Path,help="bundle root; defaults to the input JSON parent")
    args=p.parse_args(argv);source=args.plan if args.cmd=="seal" else args.lock
    try:
        plan=read_json(source)
        report=validate(plan,args.root or source.parent,seal=args.cmd=="seal")
        if args.cmd=="seal":
            with args.lock.open("x",encoding="utf8") as f:json.dump(plan,f,indent=2,allow_nan=False);f.write("\n")
        print(json.dumps(report));return 0
    except (OSError,ValueError,TypeError,KeyError) as exc:
        print(json.dumps({"status":"hold","reason":str(exc),"source":str(source)}));return 2

if __name__=="__main__":
    sys.exit(main())

