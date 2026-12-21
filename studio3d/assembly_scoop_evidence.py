"""Audit a scoop-only native geometry derivative, never the look experiment."""
from copy import deepcopy
from pathlib import Path
import math

from .assembly_evidence import (
    Pending, _bounds, _check_states, _count, _decode_pair_pngs, _finite, _HASH,
    _one, _read_pair_stage, _renderer, _require, _vec,
)
from .base import root_dir, write

_VARIANT = "scoop_pinchtab"
_SIZE = (256, 192)
_MIN_HEADROOM = 0.0005
_MAX_EXTERIOR_WITNESS_DELTA = 0.00001
_FIT_EQUALITY_M = 0.000001


def _sha(value, name):
    _require(isinstance(value, str) and _HASH.fullmatch(value), f"Invalid {name} witness digest.")
    return value


def _feature(candidate, spec):
    f = candidate["feature"]
    _require(isinstance(f, dict) and f["id"] == _VARIANT and f["target_id"] == spec["id"]
             and f["union"] == "EXACT", "Not the approved exact-union scoop inner cue.")
    lo, hi = _bounds(f)
    long = _one(f["length_m"], "tab length")
    width = _one(f["pinch_width_m"], "tab width")
    height = _one(f["height_above_inner_floor_m"], "exposed tab height")
    floor = _one(f["inner_floor_z_m"], "inner floor")
    top = _one(f["top_z_m"], "tab top")
    head = _one(f["headroom_m"], "reported below-rim margin")
    evaluated_top = _one(f["evaluated_top_z_m"], "evaluated tab top")
    evaluated_head = _one(f["evaluated_headroom_m"], "evaluated below-rim margin")
    face = _one(f["accessible_face_height_m"], "witnessed opposed-face height")
    sides = _vec(f["short_axis_clearance_m"], 2)
    # A binned dimension/visibility cue, not a human hand/grip threshold.
    _require(.014 <= long <= .017 and .003 <= width <= .005 and .0025 <= height <= .004,
             "Feature is too thin, shallow, wide or large for the bounded tab experiment.")
    _require(.0012 <= face <= height + 1e-6 and min(sides)>0,
             "Opposed faces or their approach clearance are too limited for the local cue.")
    expected = _bounds(candidate)[1][2] - top
    _require(head >= _MIN_HEADROOM and expected >= _MIN_HEADROOM
             and abs(head-expected) <= _FIT_EQUALITY_M and abs(hi[2]-top) <= _FIT_EQUALITY_M
             and abs((top-floor)-height) <= _FIT_EQUALITY_M and lo[2] <= floor + _FIT_EQUALITY_M,
             "Cue protrudes, clears the rim by less than 0.5 mm or conflicts with its measured root/tip.")
    _require(_count(f["evaluated_sample_vertices"],"evaluated tab vertex count") >= 3
             and evaluated_head >= _MIN_HEADROOM and abs(evaluated_top-top)<=_FIT_EQUALITY_M
             and abs(_bounds(candidate)[1][2]-evaluated_top-evaluated_head)<=_FIT_EQUALITY_M,
             "Evaluated tab tip fails the measured below-rim margin.")
    dims = sorted((hi[0]-lo[0], hi[1]-lo[1]))
    _require(all(middle-.0002 <= root <= middle+.002 for root,middle in zip(dims,[width,long])),
             "Maximum root bounds do not support the stated middle pinch dimensions.")
    shell_lo,shell_hi = _bounds(candidate)
    _require(all(lo[k]>=shell_lo[k]-_FIT_EQUALITY_M and hi[k]<=shell_hi[k]+_FIT_EQUALITY_M for k in range(3)),
             "Tab leaves the approved scoop bounding envelope.")
    pad = f.get("artificial_pad_proxy")
    if pad is not None:
        _require(isinstance(pad,dict) and type(pad.get("checked")) is bool, "Malformed artificial pad proxy.")
    op=f["operand"]
    _require(op["name"]==spec["id"]+"__pinch_profile" and op["linked_to"]==spec["id"]
             and op["hidden_render"] is True and op["hidden_viewport"] is True
             and op["operation"]=="UNION" and op["solver"]=="EXACT",
             "Adapter feature does not pin its sole hidden editable union operand.")
    return {"id":_VARIANT,"bounds_m":[list(lo),list(hi)],"length_m":long,"pinch_width_m":width,
            "height_above_inner_floor_m":height,"headroom_m":evaluated_head,"planned_headroom_m":head,
            "evaluated_sample_vertices":f["evaluated_sample_vertices"],
            "accessible_face_height_m":face,"short_axis_clearance_m":list(sides),
            "artificial_pad_proxy":pad,"source_operand":op["name"],
            "scope":"Opposed faces and local clearance are bounded engineering witnesses, not a human pinch, comfort or tactile test."}


def _geometry_pair(a,b,spec):
    """Build-stage exterior and fit witnesses; independent reopen is checked separately."""
    for key in ("body","wells","controls","look"):
        _require(a[key] == b[key], f"Protected assembly {key} changed.")
    _sha(a["body"]["geometry_sha256"],"evaluated body")
    x,y = a["insert"],b["insert"]
    _require(x["id"]==y["id"]==spec["insert"]["id"] and x["feature"] is None,
             "Control is not an untouched insert under the same semantic target.")
    _require(_bounds(x)==_bounds(y) and x["seat_top_m"]==y["seat_top_m"]
             and x["original_geometry_sha256"]==y["original_geometry_sha256"],
             "Scoop original source mesh, evaluated silhouette or seated rim changed.")
    _sha(x["original_geometry_sha256"],"unchanged original insert geometry")
    exterior = x["exterior"],y["exterior"]
    left,right = exterior
    _sha(left["sample_sha256"],"sampled exterior")
    _require(all(left[k]==right[k] for k in ("sample_sha256","sample_count","method"))
             and 32 <= _count(left["sample_count"],"exterior samples") <= 65536
             and bool(left["method"]), "Sampled exterior sleeve differs or has inadequate coverage.")
    for ex in exterior:
        _require(0 <= _one(ex["max_distance_m"],"exterior witness residual")<=_MAX_EXTERIOR_WITNESS_DELTA,
                 "Evaluated exterior witness has a deviation greater than 10 µm.")
    for item in (x,y):
        _require(_count(item["components"],"evaluated insert components")==1
                 and all(_count(item[k],k)==0 for k in ("nonmanifold_edges","open_edges","degenerate_faces")),
                 "Insert is not a single closed nondegenerate evaluated shell.")
        _require(item["sweep_samples"]==13 and item["mesh_overlap_pairs"]==item["swept_overlap_pairs"]==0
                 and len(item["sweep"])==13 and not any(p["triangle_overlap_pairs"] for p in item["sweep"]),
                 "Insert has a collision or lacks all 13 sampled lift poses.")
    _require(x["sweep"]==y["sweep"] and x["nominal_clearance_m"]==y["nominal_clearance_m"],
             "Nominal sleeve specification or sampled lift path changed.")
    before, after = [_one(i["profile_sample_clearance_m"],"profile clearance") for i in (x,y)]
    _require(after>=before-_FIT_EQUALITY_M and before>0 and after>0
             and abs(x["vertical_floor_gap_m"]-y["vertical_floor_gap_m"])<=_FIT_EQUALITY_M,
             "Candidate has worse sampled lateral sleeve clearance or a changed floor gap.")
    return {"feature":_feature(y,spec["insert"]),
            "fit":{"control_profile_clearance_m":before,"candidate_profile_clearance_m":after,
                   "seated_rim_m":y["seat_top_m"],"vertical_floor_gap_m":y["vertical_floor_gap_m"],
                   "sampled_lift_poses":13,"seated_surface_overlaps":0,"sampled_surface_overlaps":0,
                   "exterior":right,"body_geometry_sha256":a["body"]["geometry_sha256"],
                   "scope":"Quantized sampled exterior plus discrete surface overlaps and analytic clearance; not a continuous signed, containment or hand-fit test."}}


def _reopened_scope(a,b):
    active = a["spec"]["insert"]["id"]
    body = a["spec"]["body"]["id"]
    operand = active + "__pinch_profile"
    x,y = [deepcopy(s["r"]["reopen"]) for s in (a,b)]
    read_old,read_new = [v["meshes"][active] for v in (x,y)]
    for row in (read_old,read_new):
        _require(row["evaluated_connected_components"]==1
                 and all(row[k]==0 for k in ("evaluated_nonmanifold_edges","evaluated_open_edges","evaluated_degenerate_faces")),
                 "Independently reopened insert is not a single closed shell.")
    old,new = [_sha(v["evaluated_geometry_sha256"],"reopened insert geometry") for v in (read_old,read_new)]
    _require(old!=new and read_old["evaluated_bounds_m"]==read_new["evaluated_bounds_m"],
             "Reopened refined shell did not change internally or exceeded its old outer bounds.")
    body_sha = [_sha(v["meshes"][body]["evaluated_geometry_sha256"],"reopened tray geometry") for v in (x,y)]
    _require(body_sha[0]==body_sha[1], "Independently reopened tray geometry changed.")
    op = y["meshes"].pop(operand)
    _require(operand not in x["meshes"] and op["hide_render"] is True and op["hidden_in_layer"] is True,
             "Unapproved or visible editable Boolean helper.")
    old_mods,new_mods = read_old.pop("modifiers"),read_new.pop("modifiers")
    _require(len(new_mods)==len(old_mods)+1 and new_mods[:-1]==old_mods,
             "Independent source contains more than the approved modifier edit.")
    permit=new_mods[-1]
    _require(permit["type"]=="BOOLEAN" and permit["operation"]=="UNION" and permit["solver"]=="EXACT"
             and permit["operand"]==operand and permit["show_render"] is True and permit["show_viewport"] is True,
             "Independently reopened exact union does not point at the sole hidden helper.")
    _require(operand not in x["scene_objects"] and operand in y["scene_objects"],
             "Hidden source operand not bound to protected object inventory.")
    y["scene_objects"].remove(operand)
    # Only the named evaluated geometry digest is allowed to differ inside
    # the source snapshot; the union has not replaced its original mesh.
    read_new["evaluated_geometry_sha256"]=old
    _require(x==y, "Independently reopened protected mesh, material, camera, scene, light or world changed.")
    return {"old_insert_evaluated_sha256":old,"new_insert_evaluated_sha256":new,
            "protected_tray_evaluated_sha256":body_sha[0],"only_extra_hidden_operand":operand,
            "allowed_modifier":"exact Boolean union","evaluated_connected_components":1}


def _project_control(camera, pos):
    m=camera["matrix_world"]
    d=[c-r[3] for c,r in zip(pos,m[:3])]
    q=[sum(r[k]*v for r,v in zip(m[:3],d)) for k in range(3)]
    if q[2]>=-.001:
        raise Pending("Tab diagnostic projection is behind one locked camera.")
    scale=camera["lens_mm"]/camera["sensor_mm"][0]*_SIZE[0]/-q[2]
    return [_SIZE[0]/2 + q[0]*scale, _SIZE[1]/2 - q[1]*scale]


def _appearance(control,candidate,kit,x,y,out):
    import numpy as np
    from PIL import Image, ImageDraw
    from itertools import product

    lo,hi=kit["feature"]["bounds_m"]
    board=Image.new("RGB",(540,258),"#17212c")
    pen=ImageDraw.Draw(board)
    pen.text((125,8),"Control",fill="white")
    pen.text((335,8),"Experimental scoop",fill="white")
    stats={}
    for j,role in enumerate(("hero","alternate")):
        cam=candidate["m"]["controls"]["cameras"]["camera_"+role]
        points=[_project_control(cam,p) for p in product(*zip(lo,hi))]
        a,b=zip(*points)
        x0,y0=max(0,math.floor(min(a))-6),max(0,math.floor(min(b))-6)
        x1,y1=min(_SIZE[0],math.ceil(max(a))+6),min(_SIZE[1],math.ceil(max(b))+6)
        _require(3<=x1-x0<=68 and 3<=y1-y0<=40,"Tab ROI absent or outside bounded crop.")
        crops=[d[role][y0:y1,x0:x1] for d in (x,y)]
        diff=np.abs(crops[1].astype(np.float32)-crops[0])
        stats[role]={"bbox_xyxy_px":[x0,y0,x1,y1],"mean_abs_rgb8_code_delta":round(float(diff.mean()),4),
                     "fraction_any_change_gt_2":round(float((diff>2).any(axis=2).mean()),6)}
        pen.text((8,37+111*j),role,fill="white")
        for i,crop in enumerate(crops):
            im=Image.fromarray(crop)
            factor = 2 if im.width>50 else 3
            board.paste(im.resize((im.width*factor,im.height*factor),Image.Resampling.NEAREST),(125+i*210,28+111*j))
    board.save(out/"scoop-cue-crops.png")
    empty_delta=None
    if "alternate_empty" in x and "alternate_empty" in y:
        empty_delta=round(float(np.abs(y["alternate_empty"].astype(np.float32)-x["alternate_empty"]).mean()),6)
    return {"views":stats,"empty_mean_abs_rgb8_code_delta":empty_delta,
            "scope":"Projected tab bounding-region RGB8 diagnostics, not proof of visible opposed faces, grip, or an artistic win."}


def compare_scoop_pair(control_dir: Path, candidate_dir: Path, out: Path, *, expected_spec_sha256=None):
    """Guard the sole lab scoop variant without accepting or rewriting either source."""
    out=root_dir(out)
    _require(out.is_dir() and not any(out.iterdir()), "Scoop comparison output must already exist and be empty.")
    shell={"schema_version":1,"visual_review":"pending","accepted_state":"unchanged","artifacts":{}}
    try:
        a,b=root_dir(control_dir),root_dir(candidate_dir)
        _require(a!=b,"Use separate archives for the baseline and experimental scope.")
        control=_read_pair_stage(a,"control")
        candidate=_read_pair_stage(b,_VARIANT)
        c,d=control["r"],candidate["r"]
        _require(control["spec"]==candidate["spec"] and all(c[k]==d[k] for k in (
            "input_sha256","spec_sha256","adapter_sha256","look_sha256","geometry_sha256")),
            "Source spec, Blender adapter, geometry or look code differs across the comparison.")
        if expected_spec_sha256 is not None:
            _require(c["spec_sha256"]==expected_spec_sha256,"Archives are not bound to the independent pinned spec.")
        _require(c["reopen"]["version"]==d["reopen"]["version"] and _renderer(control)==_renderer(candidate),
                 "Renderer/verifiable sampling settings changed.")
        empty=tuple(_check_states(s) for s in (control,candidate))
        if not any(empty):
            raise Pending("No matched empty-nest render witness was admitted.")
        kit=_geometry_pair(control["m"],candidate["m"],control["spec"])
        saved=_reopened_scope(control,candidate)
        x,y=_decode_pair_pngs(control),_decode_pair_pngs(candidate)
    except (Pending,OSError,ImportError,KeyError) as exc:
        return shell | {"status":"inconclusive","reason":f"No complete independent scoop proof: {exc}"}
    except (ValueError,TypeError,AttributeError,OverflowError) as exc:
        return shell | {"status":"rejected","reason":str(exc)}
    try:
        display=_appearance(control,candidate,kit,x,y,out)
        charts={"cue_crops":"scoop-cue-crops.png"}
    except (Pending,ValueError,ImportError) as exc:
        display={"status":"not_sampled","reason":str(exc)}
        charts={}
    result=shell | {"status":"eligible",
                     "reason":"Scoped engineering comparison only; appearance and practical usability remain pending.",
                     "scope":"Sole below-rim scoop geometry derivative; tray/settings protected, no default promotion.",
                     **kit,"reopened_geometry":saved,"display":display,
                     "empty_nest":{"control":empty[0],"candidate":empty[1]},
                     "bindings":{"control_receipt_sha256":control["receipt_sha256"],
                                 "candidate_receipt_sha256":candidate["receipt_sha256"],
                                 "spec_sha256":c["spec_sha256"],"control":c["hashes"],"candidate":d["hashes"]},
                     "artifacts":charts | {"report":"comparison.json"}}
    write(out/"comparison.json",result)
    return result
