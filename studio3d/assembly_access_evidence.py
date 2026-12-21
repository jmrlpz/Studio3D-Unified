"""Independent bounded moving-gauge checks. No edits and no continuous/hand claim."""
import math
from pathlib import Path

from .assembly_evidence import _count, _finite, _one, _require, _vec, inspect_mesh
from .base import digest, path, read, root_dir, stamp

_TOL_M = 1e-7
_POLICY = {"minimum_clearance_m":.000125, "final_hover_m":.0002, "outward_offset_m":.0077,
           "final_offset_m":.0067, "max_step_m":.00025, "start_above_rim_m":.00025}
_EXTENT = (.009,.006,.0016)  # across pinch, along saddle, vertical
_OWNERS = ("tray","scoop","paired_gauges")
_LIMITS = [
    "Actual rigid gauge volumes at discrete native poses only; unsampled intervals can still intersect.",
    "Triangle overlaps show sampled surface contact, not guaranteed volumetric depth. A zero surface count alone cannot disprove containment.",
    "Any clearance is a bounded native sample estimate, not a continuous signed minimum.",
    "No human grip, force, tactile comfort, manufacturability or artistic approval.",
]


def _near(x,y):
    return _finite(x) and _finite(y) and abs(x-y)<=_TOL_M


def _xy_axis(axis):
    _require(axis in ("x","y") or type(axis) is int and axis in (0,1), "Need a fixed planar saddle axis.")
    return "xy".index(axis) if isinstance(axis,str) else axis


def _lock_rows(lock):
    """Check the lock itself, not just equality between two claimed paths."""
    _require(lock["policy_id"]=="scoop_access_jaws_v1", "Unexpected gauge policy ID.")
    _require(stamp({k:v for k,v in lock.items() if k!="policy_sha256"})==lock["policy_sha256"],
             "Independently sealed path digest does not match its content.")
    p=lock["policy"]
    _require(all(_near(p.get(key),v) for key,v in _POLICY.items()), "Preregistered gauge margins or stops changed.")
    a,b=_xy_axis(lock["major_axis"]),_xy_axis(lock["pinch_axis"])
    _require(a!=b, "Pinch and saddle axes are not orthogonal.")
    center=_vec(lock["saddle_center_m"],2)
    pad=lock["pad"]
    _require(all(_near(pad[key],want) for key,want in zip(
        ("span_across_m","span_along_m","height_m"),_EXTENT,strict=True))
        and _near(pad["xy_corner_radius_m"],.00065),
        "Rigid gauge dimensions or rounded corner differ from the frozen policy.")
    sz=_vec(pad["size_m"],3)
    _require(_near(sz[a],_EXTENT[1]) and _near(sz[b],_EXTENT[0]) and _near(sz[2],_EXTENT[2]),
             "Rigid gauge world dimensions disagree with the oriented lock.")
    start_z=_one(lock["rim_z_m"],"rim Z")+_EXTENT[2]/2+_POLICY["start_above_rim_m"]
    final_z=_one(lock["face_center_z_m"],"final face center Z")
    _require(start_z>final_z and final_z+_EXTENT[2]/2<lock["rim_z_m"], "Approach is not a below-rim descent.")
    rows=lock["samples"]
    _require(isinstance(rows,list) and 3<=len(rows)<=256, "Expected bounded deterministic forward samples.")
    prior=None
    seen=set()
    for i,row in enumerate(rows):
        phase=row["phase"]
        _require(row["index"]==i and phase in ("descent","closing")
                 and not (phase=="descent" and "closing" in seen),"Forward phase/index order changed.")
        seen.add(phase)
        left,right=(_vec(row[k],3) for k in ("left_center_m","right_center_m"))
        _require(_near(left[a],center[a]) and _near(right[a],center[a]) and _near(left[2],right[2])
                 and _near((left[b]+right[b])/2,center[b]) and left[b]<right[b],
                 "Paired gauge centers no longer follow the mirrored saddle corridor.")
        offset=right[b]-center[b]
        if phase=="descent":
            _require(_near(offset,_POLICY["outward_offset_m"]) and final_z-_TOL_M<=left[2]<=start_z+_TOL_M,
                     "Descent changed its constant outside stop or Z limits.")
            along=start_z-left[2]
        else:
            _require(_near(left[2],final_z) and _POLICY["final_offset_m"]-_TOL_M<=offset<=_POLICY["outward_offset_m"]+_TOL_M,
                     "Closing changed height or its mirrored side stops.")
            along=start_z-final_z+_POLICY["outward_offset_m"]-offset
        _require(_near(row["path_distance_m"],along), "Path distance is not the locked physical travel.")
        if prior is not None:
            step=max(math.dist(left,prior["left_center_m"]),math.dist(right,prior["right_center_m"]))
            _require(step<=_POLICY["max_step_m"]+_TOL_M and
                     row["path_distance_m"]+_TOL_M>=prior["path_distance_m"],
                     "Forward gauge steps have a gap or reverse unexpectedly.")
        prior=row
    _require(seen=={"descent","closing"} and _near(rows[0]["left_center_m"][2],start_z)
             and _near(rows[0]["path_distance_m"],0)
             and _near([r for r in rows if r["phase"]=="descent"][-1]["left_center_m"][2],final_z)
             and _near([r for r in rows if r["phase"]=="closing"][0]["left_center_m"][2],final_z)
             and _near(rows[-1]["right_center_m"][b]-center[b],_POLICY["final_offset_m"]),
             "Forward trajectory does not span the full frozen start-to-hover approach.")
    return rows


def _contacts(row):
    statuses={}
    for key in _OWNERS:
        x=row["pairs"][key]
        surface=_count(x["surface_pairs"],f"{key} surface pairs")
        inside=x.get("containment_hits")
        if inside is not None:
            inside=_count(inside,f"{key} containment hits")
        guard=_count(x["guard_surface_pairs"],f"{key} clearance guard pairs")
        if surface or inside or guard:
            statuses[key]={"surface_pairs":surface,"containment_hits":inside,"guard_surface_pairs":guard}
    return statuses


def _actual_contact(row,hits):
    if not hits:
        return None
    return {"index":row["index"],"phase":row["phase"],"travel_m":row["travel_m"],
            "centers_m":row["centers_m"],"owners":hits}


def _below_cut(row,hits,cut_floor):
    witnesses=[]
    for w in row.get("witnesses",[]):
        owner=w.get("owner")
        if owner not in hits:
            continue
        stats=hits[owner]
        side=w.get("side")
        if side not in ("left","right"):
            continue
        z=row["centers_m"][("left","right").index(side)][2]
        if stats["surface_pairs"] and w.get("collision_kind")=="surface_bvh":
            low,high=_vec(w["overlapping_gauge_triangle_z_m"],2)
            _require(z-_EXTENT[2]/2-_TOL_M<=low<=high<=z+_EXTENT[2]/2+_TOL_M,
                     "Overlapping gauge triangle witness exceeds the locked pad volume.")
            if high<cut_floor-_TOL_M:
                witnesses.append(w | {"proof_basis":"entire overlapping gauge triangle lies below locked cut floor",
                                      "triangle_top_m":high})
        if stats["containment_hits"] and w.get("collision_kind")=="sampled_containment":
            point=_vec(w["point_m"],3)
            if abs(point[2]-z)<=_EXTENT[2]/2+_TOL_M and point[2]<cut_floor-_TOL_M:
                witnesses.append(w | {"proof_basis":"sampled containment point lies below locked cut floor"})
    return [w | {"index":row["index"],"phase":row["phase"],"travel_m":row["travel_m"],
                 "centers_m":row["centers_m"],"locked_cut_floor_m":cut_floor} for w in witnesses]


def inspect_access_trace(trace: dict, locked: dict) -> dict:
    """Audit archived evaluated gauge samples against the independently frozen lock.

    Forward-prefix evidence can disprove an approach once an actual block is
    witnessed; it cannot certify anything about the unexecuted remainder.
    """
    base={"schema_version":1,"first_block":None,"metrics":{},"accepted_state":"unchanged",
          "candidate_authorized":False,"limitations":list(_LIMITS)}
    try:
        expected=_lock_rows(locked)
        _require(trace["schema_version"]==1 and trace["plan_sha256"]==locked["policy_sha256"]
                 and trace["policy"]==locked["policy"],
                 "Access samples are not bound to the sealed path.")
        _require(all(_near(x,y) for x,y in zip(_vec(trace["proxy_extent_m"],3),_EXTENT,strict=True)),
                 "Evaluated proxy bounding dimensions differ from the locked gauge.")
        observed=trace["samples"]
        _require(isinstance(observed,list) and 0<len(observed)<=len(expected),
                 "Observed forward samples are absent or exceed the locked plan.")
        first=physical=None
        below=[]
        cut=_one(locked["relief_limits"]["min_cut_z_m"],"locked cut-floor elevation")
        floor=_one(locked["section_preflight"]["inner_floor_z_m"],"locked bowl floor")
        _require(_near(cut-floor,.0011),"Access stock guards differ from the independently locked cut floor.")
        mins=[]
        complete_containment=True
        for i,row in enumerate(observed):
            fixed=expected[i]
            centers=row["centers_m"]
            _require(isinstance(centers,list) and len(centers)==2
                     and row["index"]==i and row["phase"]==fixed["phase"]
                     and _near(row["travel_m"],fixed["path_distance_m"])
                     and all(math.dist(_vec(actual,3),fixed[key])<=_TOL_M
                             for actual,key in zip(centers,("left_center_m","right_center_m"),strict=True)),
                     "Computed native samples do not follow the exact locked pose order/spacing.")
            hits=_contacts(row)
            actual={k:v for k,v in hits.items() if v["surface_pairs"] or v["containment_hits"]}
            if hits and first is None:
                first=_actual_contact(row,hits)
            if actual and physical is None:
                physical=_actual_contact(row,actual)
                physical["spatial_witnesses"]=[w for w in row.get("witnesses",[])
                                               if w.get("owner") in actual and
                                               w.get("collision_kind") in ("surface_bvh","sampled_containment")]
            if "pass_proxy" in row:
                _require(row["pass_proxy"] is (not hits),"Native pass flag conflicts with sampled overlap counters.")
            below.extend(_below_cut(row,hits,cut))
            complete_containment &= all(row["pairs"][k].get("containment_hits") is not None for k in _OWNERS)
            gap=row.get("clearance_m")
            if gap is not None:
                mins.append(_one(gap,"sampled native clearance estimate"))
        full=len(observed)==len(expected)
        if "retreat_sample_indices" in trace:
            _require(trace["retreat_sample_indices"]==list(range(len(expected)-1,-1,-1)),
                     "Retreat is not the exact reverse of the locked static poses.")
        metrics={"observed_forward_samples":len(observed),"locked_forward_samples":len(expected),
                 "full_forward_record":full,"locked_max_step_m":_POLICY["max_step_m"],
                 "clearance_samples":len(mins),
                 "minimum_reported_clearance_m":min(mins) if mins else None,
                 "sampled_containment_complete":complete_containment,
                 "first_physical_block":physical,"below_cut_witness_count":len(below)}
        claimed=trace.get("first_block")
        if first is not None:
            _require(isinstance(claimed,dict) and claimed["index"]==first["index"]
                     and claimed["phase"]==first["phase"] and _near(claimed["travel_m"],first["travel_m"])
                     and claimed["owner"] in first["owners"],"Reported first block conflicts with native sample order/counts.")
            owned=first["owners"][claimed["owner"]]
            if "has_triangle_overlap" in claimed:
                _require(claimed["has_triangle_overlap"] is bool(owned["surface_pairs"]),
                         "First block signed/surface basis conflicts with native counts.")
            point=claimed.get("point_m")
            if point is not None:
                _vec(point,3)
            first.update(owner=claimed["owner"], object_id=claimed.get("object_id"),
                         region=claimed.get("region"),point_m=point,
                         spatial_basis=claimed.get("point_basis","source-linked witness; exact contact point not certified"),
                         event_kind="physical_sample" if owned["surface_pairs"] or owned["containment_hits"] else "guard_only")
            reason=("An actual sampled overlap lies below the permissible relief floor; no in-scope cut can clear this locked path."
                    if below else "An evaluated proxy intersects or fails its expanded clearance guard along the locked sampled path.")
            return base | {"status":"blocked","first_block":first,"metrics":metrics,
                           "cut_disposition":"prohibited_below_permissible_floor" if below else "unproved_site; do not machine",
                           "decisive_below_cut_witness":below[0] if below else None,"reason":reason}
        _require(claimed in (None,{}),"Receipt claims a first block but its individual native samples do not show one.")
        containment=trace.get("containment_method")
        good_gap=len(mins)==len(observed) and min(mins)>=_POLICY["minimum_clearance_m"]-_TOL_M
        if not (full and complete_containment and isinstance(containment,str) and containment.strip() and good_gap):
            return base | {"status":"inconclusive","metrics":metrics,
                           "reason":"No sampled overlap was reported, but full path, sampled containment or numerical clearance evidence is missing or insufficient."}
        return base | {"status":"clear_sampled","metrics":metrics,
                       "reason":"All locked forward sampled poses report no overlap and clearance estimates meet the gauge limit; continuous and hand-fit claims remain untested."}
    except KeyError as exc:
        return base | {"status":"inconclusive","reason":f"Access archive lacks mandatory evidence: {exc}."}
    except (ValueError,TypeError,AttributeError,OverflowError) as exc:
        return base | {"status":"rejected","reason":str(exc)}


def check_access_archive(stage_dir: Path, locked: dict, *, baseline_dir: Path | None=None,
                         expected_spec_sha256: str | None=None) -> dict:
    """Bind native mesh-only source and receipt before classifying its motion trace."""
    try:
        stage=root_dir(stage_dir)
        source=path(stage,"assembly.blend")
        measures=path(stage,"measurements.json")
        spec=path(stage,"assembly-spec.json")
        receipt_path=path(stage,"receipt.json")
        receipt=read(receipt_path)
        _require(receipt["status"]=="built" and receipt["source_reopened"] is True
                 and receipt["mode"]=="mesh" and receipt["experiment"]=="scoop_access_probe",
                 "The actual access source did not independently reopen.")
        actual={k:digest(v) for k,v in (("source",source),("spec",spec),("measurements",measures))}
        _require(all(receipt["hashes"][k]==v for k,v in actual.items())
                 and receipt["source_sha256"]==actual["source"] and receipt["spec_sha256"]==actual["spec"],
                 "Source/spec/evaluated access measurement digests do not match the runtime seal.")
        _require(receipt["access_policy_id"]==locked["policy_id"] and
                 receipt["access_policy_sha256"]==locked["policy_sha256"],
                 "Runtime did not use the independent locked gauge policy.")
        if expected_spec_sha256 is not None:
            _require(expected_spec_sha256==actual["spec"],"The access source does not bind the independently pinned metric spec.")
        m,s=read(measures),read(spec)
        _require(m["access"]["source_sha256"]==actual["spec"],"Motion readback was measured against a different staged spec.")
        checks=inspect_mesh(s,m)
        required=set(checks["checks"])-{"reported_capture_binding"}
        _require(all(checks["checks"][k]["status"]=="pass" for k in required),
                 "Underlying seated/sampled-lift geometry or camera control is not technically witnessed.")
        bodies=receipt["reopen"]["meshes"]
        for obj in (s["body"]["id"],s["insert"]["id"]):
            mesh=bodies[obj]
            _require(mesh["evaluated_connected_components"]==1 and
                     all(mesh[k]==0 for k in ("evaluated_nonmanifold_edges","evaluated_open_edges","evaluated_degenerate_faces")),
                     "Independent reopened geometry has topology defects.")
        result=inspect_access_trace(m["access"],locked)
        first=result["first_block"]
        if first and first["owner"] in ("tray","scoop"):
            role="body" if first["owner"]=="tray" else "insert"
            _require(first["object_id"]==s[role]["id"],"The obstruction is not linked to the protected assembly's physical ID.")
        baseline=None
        if baseline_dir is not None:
            old=root_dir(baseline_dir)
            old_receipt=read(path(old,"receipt.json"))
            archives={k:path(old,f) for k,f in (("source","assembly.blend"),("spec","assembly-spec.json"),("measurements","measurements.json"))}
            _require(all(digest(f)==old_receipt["hashes"][k] for k,f in archives.items())
                     and old_receipt["spec_sha256"]==actual["spec"] and old_receipt["source_reopened"] is True,
                     "Prior saddle archive has not stayed bound to the same unchanged spec and receipt.")
            old_m=read(archives["measurements"])
            equivalent=("body","wells","insert","controls","look","renderer")
            _require(all(old_m[k]==m[k] for k in equivalent)
                     and old_receipt["reopen"]==receipt["reopen"],
                     "Fresh access control differs from the preserved saddle geometry or protected settings.")
            baseline={"source":old_receipt["hashes"]["source"],"runtime_receipt":digest(path(old,"receipt.json")),
                      "unchanged_geometry_and_controls":True}
        return result | {"bindings":actual | {"runtime_receipt":digest(receipt_path)},
                         "preserved_baseline":baseline,
                         "seated_and_lift_checks":{k:checks["checks"][k]["status"] for k in sorted(required)}}
    except (OSError,KeyError) as exc:
        return {"status":"inconclusive","reason":str(exc),"first_block":None,"accepted_state":"unchanged","candidate_authorized":False,
                "limitations":list(_LIMITS)}
    except (ValueError,TypeError,AttributeError) as exc:
        return {"status":"rejected","reason":str(exc),"first_block":None,"accepted_state":"unchanged","candidate_authorized":False,
                "limitations":list(_LIMITS)}
