"""Assembly.v1 engineering evidence. Bounded receipt checks are not artistic approval."""
import math
import re

_DIM_M = 0.0002
_WELL_DEPTH_M = 0.00035
_SEAT_M = 0.0002
_MAX_WELLS = 12
_MAX_FLOOR_HITS = 81
_HASH = re.compile(r"[a-f0-9]{64}\Z")


class Pending(Exception):
    """Witness was not supplied; do not turn an estimate into accepted proof."""


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _finite(x):
    return type(x) in (int, float) and math.isfinite(x)


def _vec(v, count):
    _require(isinstance(v, (list, tuple)) and len(v) == count and all(_finite(x) for x in v),
             f"Expected {count} finite coordinates.")
    return v


def _count(v, name):
    _require(type(v) is int and v >= 0, f"Expected nonnegative integer {name}.")
    return v


def _one(v, name):
    _require(_finite(v), f"Expected finite {name}.")
    return v


def _bounds(record):
    lo, hi = (_vec(v, 3) for v in record["bounds_m"])
    _require(all(a < b for a,b in zip(lo, hi)), "Evaluated bounds have nonpositive extent.")
    return lo, hi


def _id(record, expected):
    _require(record["id"] == expected, f"Wrong semantic ID: expected {expected}.")


def _metric_basis(m):
    _require(m["schema_version"] == 1 and m["units"] == "m" and m["coordinates"] == "right-handed Z-up"
             and _finite(m["scale_length"]) and abs(m["scale_length"] - 1) <= 1e-6,
             "Readback is not Assembly.v1 metric, right-handed Z-up data.")
    return {"units":"m", "basis":m["coordinates"]}


def _dimension(body, spec):
    _id(body, spec["id"])
    lo, hi = _bounds(body)
    got = [b-a for a,b in zip(lo, hi)]
    want = [_one(spec[key], key) for key in ("length_m", "width_m", "height_m")]
    _require(max(abs(a-b) for a,b in zip(got,want)) <= _DIM_M,
             "Overall evaluated tray AABB differs from the requested dimensions.")
    return {"measured_m":got, "specified_m":want, "tolerance_m":_DIM_M}


def _topology(m, spec):
    rows = []
    for role in ("body","insert"):
        record = m[role]
        _id(record, spec[role]["id"])
        open_edges = _count(record["nonmanifold_edges"], "nonmanifold edge count")
        _require(open_edges == 0, f"{role} has {open_edges} nonmanifold edges.")
        if "degenerate_faces" in record:
            _require(_count(record["degenerate_faces"], "degenerate face count") == 0,
                     f"{role} contains degenerate faces.")
        rows.append({"id":record["id"], "nonmanifold_edges":open_edges,
                     "degenerate_faces":record.get("degenerate_faces")})
    return {"meshes":rows, "scope":"Reported evaluated boundary topology; no general self-intersection test."}


def _wells(measured, spec, rim_m):
    _require(isinstance(measured, list) and 1 <= len(measured) <= _MAX_WELLS,
             "Require a bounded list of well witnesses.")
    expected = {w["id"]:w for w in spec}
    actual = {w["id"]:w for w in measured}
    _require(len(actual) == len(measured) == len(expected) and actual.keys() == expected.keys(),
             "Well IDs are missing, duplicated or unexpected.")
    depths = []
    for name, configured in expected.items():
        record = actual[name]
        depth = _one(record["measured_depth_m"], "measured depth")
        floor = record["floor_z_m"]
        _require(isinstance(floor,list) and 3 <= len(floor) <= _MAX_FLOOR_HITS
                 and all(_finite(z) and 0 < z < rim_m for z in floor),
                 f"{name}: missing or implausible evaluated floor ray hits.")
        _require(abs(rim_m-max(floor)-depth) <= _DIM_M,
                 f"{name}: measured depth disagrees with its floor samples.")
        _require(abs(configured["depth_m"]-depth) <= _WELL_DEPTH_M,
                 f"{name}: measured depth differs from specification.")
        _require(_count(record["concave_turns"], "concave turn count") > 0,
                 f"{name}: no concave contour turn was witnessed.")
        depths.append({"id":name, "depth_m":depth, "floor_ray_hits":len(floor),
                       "depth_basis":record.get("depth_basis", "adapter depth sample"),
                       "contour_basis":record.get("contour_basis", "adapter contour, not silhouette inspection")})
    return {"recesses":depths, "tolerance_m":_WELL_DEPTH_M,
            "scope":"Sampled depths and reported contour concavity; no proof of entire floor or lip finish."}


def _support(body, spec):
    lo, _hi = _bounds(body)
    support = body["support"]
    plane = _one(support["plane_z_m"], "support plane Z")
    _require(abs(plane) <= _DIM_M and abs(lo[2]) <= _DIM_M,
             "Body bottom or sampled support plane is not at floor Z = 0.")
    _require(_count(support["contact_vertex_count"], "support vertex count") >= 3,
             "Fewer than three near-floor contact vertices.")
    span = _vec(support["footprint_span_m"], 2)
    _require(all(x > _DIM_M for x in span)
             and span[0] <= spec["length_m"]+_DIM_M and span[1] <= spec["width_m"]+_DIM_M,
             "Contact plane does not have a credible planar footprint.")
    area = support.get("footprint_area_m2")
    if area is None:
        raise Pending("Support span alone cannot rule out a collinear contact set; need near-floor convex-hull area.")
    _require(_one(area, "convex-hull area") > _DIM_M**2 and area <= span[0]*span[1]*(1+1e-6),
             "Support vertices do not form a credible two-dimensional patch.")
    points = support.get("points_m")
    if points is not None:
        _require(isinstance(points,list) and 3 <= len(points) <= 4096, "Expected a bounded support hull.")
        points = [_vec(p,3) for p in points]
        _require(all(abs(p[2]-plane)<=_DIM_M for p in points), "Support witness leaves the contact plane.")
        pairs = zip(points, [*points[1:],points[0]])
        checked_area = abs(sum(a[0]*b[1]-a[1]*b[0] for a,b in pairs))/2
        _require(abs(checked_area-area) <= max(1e-9, 0.01*area), "Support hull area cannot be reproduced.")
    return {"plane_z_m":plane, "footprint_span_m":list(span), "convex_hull_area_m2":area,
            "scope":"Planar-contact proxy, not a force or rocking simulation."}


def _seat(insert, spec):
    _id(insert, spec["id"])
    _require(insert["well_id"] == spec["well_id"], "Insert witness identifies the wrong recess.")
    _lo, hi = _bounds(insert)
    seat = _one(insert["seat_top_m"], "insert top height")
    _require(abs(hi[2] - seat) <= _SEAT_M and abs(seat - spec["seated_top_m"]) <= _SEAT_M,
             "Insert top is not flush at the requested seat height.")
    return {"seat_top_m":seat, "expected_top_m":spec["seated_top_m"], "tolerance_m":_SEAT_M,
            "scope":"Top height only; not proof of clearance or swept insertion."}


def _nest(insert, spec, rim_m):
    seated = _count(insert["mesh_overlap_pairs"], "seated evaluated surface overlap count")
    _require(seated == 0, f"Evaluated seated meshes overlap ({seated} surface pairs).")
    swept = insert["swept_overlap_pairs"]
    _require(isinstance(swept, (list, int)) and type(swept) is not bool, "Malformed swept overlap witness.")
    checks = [_count(n, "swept overlap count") for n in swept] if isinstance(swept, list) else [_count(swept, "swept overlap count")]
    samples = _count(insert["sweep_samples"], "sweep samples")
    _require(3 <= samples <= 256 and (not isinstance(swept,list) or len(checks) == samples),
             "Need at least three discrete, counted insertion-path poses.")
    _require(not any(checks), "One or more evaluated insertion samples reported surface overlap.")
    trace = insert["sweep"]
    _require(isinstance(trace,list) and len(trace) == samples,
             "Sweep trace does not match the declared sample count.")
    translations = [_one(row["dz_m"], "insertion pose Z") for row in trace]
    pairs = [_count(row["triangle_overlap_pairs"], "per-pose overlap count") for row in trace]
    bottom = _bounds(insert)[0][2]
    _require(abs(translations[0]) <= 1e-8 and all(a < b for a,b in zip(translations,translations[1:]))
             and bottom + translations[-1] >= rim_m and sum(pairs) == sum(checks) and pairs[0] == seated,
             "Sweep samples do not trace a clear seated-to-above-rim lift.")
    clearance = insert["profile_sample_clearance_m"]
    if clearance is None:
        raise Pending("Surface-order samples are clear; no positive analytic clearance sample supplied.")
    nominal = _one(insert["nominal_clearance_m"], "nominal insert clearance")
    _require(abs(nominal-spec["clearance_m"]) <= 1e-7, "Nominal clearance does not match the spec.")
    _require(_one(clearance, "sampled planar profile clearance") > 0
             and abs(clearance-nominal) <= _DIM_M,
             "Sampled profile clearance differs from the requested lateral clearance.")
    return {"seated_surface_pairs":seated, "sampled_poses":samples, "sampled_surface_pairs":sum(checks),
            "nominal_clearance_m":nominal, "profile_sample_clearance_m":clearance,
            "vertical_floor_gap_m":insert.get("vertical_floor_gap_m"),
            "sampled_lift_m":translations[-1],
            "scope":"Evaluated surfaces at discrete poses plus analytic lateral section samples; no continuous sweep or volumetric guarantee."}


def _receipt(m, spec):
    runtime = m["runtime_receipt"]
    _require(runtime["source_reopened"] is True, "No independently reopened editable source.")
    reopen = runtime["reopen"]
    protected = set(spec["protection"])
    _require(protected <= set(reopen["scene_objects"]), "Specified protected scene objects missing in reopen witness.")
    for role in ("hero","alternate"):
        observed = reopen["cameras"]["camera_"+role]
        expected = _vec(spec["cameras"][role+"_m"], 3)
        aimed = _vec(spec["cameras"]["aim_m"], 3)
        ray = [a-b for a,b in zip(aimed, expected)]
        norm = math.hypot(*ray)
        _require(norm > 0 and math.dist(_vec(observed["center_m"],3), expected) <= 2e-6
                 and abs(_one(observed["lens_mm"],"lens") - spec["cameras"]["lens_mm"]) <= .005
                 and math.dist(_vec(observed["forward"],3), [v/norm for v in ray]) <= 2e-5,
                 f"Reopened {role} view changed position, aim or lens.")
    hashes = runtime["hashes"]
    for role in ("spec","source","measurements"):
        _require(isinstance(hashes[role],str) and _HASH.fullmatch(hashes[role]),
                 f"Missing runtime hash for {role}.")
    _require(runtime["source_sha256"] == hashes["source"] and runtime["spec_sha256"] == hashes["spec"],
             "Source or spec digest differs within the runtime receipt.")
    images = runtime["images"]
    png = []
    for key in ("hero","alternate"):
        observed = images[key]
        digest = observed["png_sha256"]
        _require(observed["dimensions_px"] == [256,192]
                 and isinstance(digest,str) and _HASH.fullmatch(digest)
                 and hashes[key] == digest, f"Missing or inconsistent {key} capture witness.")
        png.append(digest)
    _require(png[0] != png[1], "Hero and alternate have identical capture bytes.")
    return {"source_sha256":hashes["source"], "capture_sha256":dict(zip(("hero","alternate"),png)),
            "scope":"Reported native reopen and raster binding only; caller verifies file bytes. Does not attest subject visibility, preservation across edits or art."}


def _planned_cameras(m, spec):
    configured = spec["cameras"]
    cameras = m["controls"]["cameras"]
    observed_matrices = []
    for name in ("hero","alternate"):
        observed = cameras["camera_"+name]
        eye = _vec(configured[name+"_m"],3)
        aim = _vec(configured["aim_m"],3)
        mtx = [_vec(row,4) for row in observed["matrix_world"]]
        _require(len(mtx)==4 and math.dist(mtx[3],[0,0,0,1]) <= 1e-6,
                 f"{name}: malformed camera matrix.")
        direction = [a-b for a,b in zip(aim, eye)]
        norm = math.hypot(*direction)
        _require(norm > 0 and observed["projection"] == "PERSP"
                 and math.dist(_vec(observed["position_m"],3), eye) <= 2e-6
                 and math.dist(_vec(observed["aim_m"],3), aim) <= 2e-6
                 and abs(_one(observed["lens_mm"],"camera lens")-configured["lens_mm"]) <= .005
                 and math.dist([row[3] for row in mtx[:3]], eye) <= 2e-6
                 and math.dist([-row[2] for row in mtx[:3]], [v/norm for v in direction]) <= 2e-5,
                 f"{name}: reported camera pose, aim or lens differs from spec.")
        observed_matrices.append(mtx)
    _require(observed_matrices[0] != observed_matrices[1], "Hero and alternate are not distinct.")
    return {"views":["hero","alternate"],"scope":"Adapter capture controls versus the spec; independent source reopen is separate."}


def inspect_mesh(spec: dict, measurements: dict) -> dict:
    """Check finite bounded evidence from an Assembly.v1 engineering fixture.

    This pure function opens no files. Integrator joins only a trusted local
    runtime receipt after verifying bytes; a written JSON claim is not proof.
    """
    m=measurements
    checks={}
    def check(key, fn):
        try:
            checks[key]={"status":"pass", "measurements":fn()}
        except (KeyError, Pending) as exc:
            checks[key]={"status":"pending", "reason":f"Missing or limited witness: {exc}"}
        except (ValueError, TypeError, OverflowError, AttributeError) as exc:
            checks[key]={"status":"failed", "reason":str(exc)}
    check("metric_basis", lambda: _metric_basis(m))
    check("body_dimensions", lambda: _dimension(m["body"],spec["body"]))
    check("topology", lambda: _topology(m,spec))
    check("recesses", lambda: _wells(m["wells"],spec["wells"],spec["body"]["height_m"]))
    check("planar_support", lambda: _support(m["body"],spec["body"]))
    check("flush_seat", lambda: _seat(m["insert"],spec["insert"]))
    check("sampled_nest", lambda: _nest(m["insert"],spec["insert"],spec["body"]["height_m"]))
    check("planned_camera_controls", lambda: _planned_cameras(m,spec))
    check("reported_capture_binding", lambda: _receipt(m,spec))
    states={item["status"] for item in checks.values()}
    status="failed" if "failed" in states else "partial" if "pending" in states else "pass"
    return {"schema_version":1,"status":status,"checks":checks,
            "reason":"Engineering witness checks only; editable source and visual review are separate.",
            "visual_review":"pending","accepted_state":"unchanged",
            "limitations":["No general self-intersection or continuous-motion guarantee.",
                           "Planar contact is not a force-based stability simulation.",
                           "No subjective evaluation, no approval and no rewrite of the source."]}


_PAIR_FILES = {"spec":"assembly-spec.json", "source":"assembly.blend",
               "measurements":"measurements.json", "hero":"hero.png",
               "alternate":"alternate.png", "alternate_empty":"alternate-empty.png"}
_SIZE = (256,192)
# Frozen on Stage 1 overhead tray (mark coordinates from metric well-2 projection).
# Crop interior lies around its vertical center ray; lip crop is the adjacent
# high deck above the recess, not a photographic surface truth or a mask.
_CROPS = {"well2_floor":(116,57,126,64), "well2_lip":(116,34,126,39)}


def _read_pair_stage(root, experiment):
    from .base import digest, path, read

    receipt_path=path(root,"receipt.json")
    r=read(receipt_path)
    _require(r["schema_version"]==1 and r["status"]=="rendered" and r["mode"]=="render"
             and r["observed_backend"]=="blender-cycles-cpu" and r["experiment"]==experiment
             and type(r["include_empty"]) is bool,
             "Not an admissible matched CPU rendered receipt.")
    keys=set(_PAIR_FILES)-({"alternate_empty"} if not r["include_empty"] else set())
    _require(set(r["hashes"])==keys, "Runtime artifacts do not match its stated visibility/render mode.")
    files={}
    for key in keys:
        p=path(root,_PAIR_FILES[key])
        if not p.is_file():
            raise Pending(f"Missing archived artifact: {key}.")
        _require(0<p.stat().st_size<=32*1024**2 and digest(p)==r["hashes"][key],
                 f"Stale or altered artifact: {key}.")
        files[key]=p
    _require(r["source_sha256"]==r["hashes"]["source"] and r["spec_sha256"]==r["hashes"]["spec"],
             "Runtime source/spec SHA is not bound to the archived files.")
    for key in ("input_sha256","adapter_sha256","look_sha256","geometry_sha256"):
        _require(isinstance(r[key],str) and _HASH.fullmatch(r[key]), f"Missing runtime {key}.")
    spec=read(files["spec"])
    measures=read(files["measurements"])
    _require(measures["experiment"]==experiment and set(measures["views"])==keys-{"spec","source","measurements"},
             "Adapter capture roles do not match runtime receipt.")
    for view in ("hero","alternate","alternate_empty"):
        if view in measures["views"]:
            _require(measures["views"][view]==_PAIR_FILES[view], "Unexpected adapter capture artifact path.")
    mechanical=inspect_mesh(spec,measures | {"runtime_receipt":r})
    _require(mechanical["status"]=="pass",
             "Individual assembly evidence did not pass: "+", ".join(k for k,v in mechanical["checks"].items() if v["status"]!="pass"))
    return dict(spec=spec,m=measures,r=r,files=files,receipt_sha256=digest(receipt_path))


def _pin_pose(spec, name, seen, saved):
    eye=_vec(spec["cameras"][name+"_m"],3)
    aim=_vec(spec["cameras"]["aim_m"],3)
    direction=[a-b for a,b in zip(aim,eye)]
    length=math.hypot(*direction)
    _require(length>0, "Camera has no pinned look direction.")
    f=[v/length for v in direction]
    right=[f[1],-f[0],0]
    span=math.hypot(*right)
    right=[v/span for v in right] if span>1e-8 else [1,0,0]
    up=[right[1]*f[2]-right[2]*f[1],right[2]*f[0]-right[0]*f[2],right[0]*f[1]-right[1]*f[0]]
    want=[[right[i],up[i],-f[i],eye[i]] for i in range(3)]+[[0,0,0,1]]
    for key, record in (("matrix_world",seen),("matrix_world",saved)):
        m=record[key]
        _require(isinstance(m,list) and len(m)==4 and all(math.dist(_vec(a,4),b)<=3e-5 for a,b in zip(m,want)),
                 f"{name}: full camera pose (including roll) conflicts with the pinned spec.")
        _require(record["sensor_mm"]==[36,24] and record["sensor_fit"]=="AUTO"
                 and record["shift"]==[0,0] and record["projection"]=="PERSP",
                 f"{name}: sensor fit, shift or projection violates the pinned lens model.")


def _check_states(stage):
    m,r=stage["m"],stage["r"]
    captures=m["capture_states"]
    _require(set(captures)==set(m["views"]), "Capture controls do not cover every reported view.")
    scoop=stage["spec"]["insert"]["id"]
    mesh=r["reopen"]["meshes"][scoop]
    _require(mesh["hide_render"] is False and mesh["hide_viewport"] is False and mesh["hidden_in_layer"] is False,
             "Scoop is not visible in the independently reopened seated source.")
    for role in ("hero","alternate"):
        c=captures[role]
        cam="camera_"+role
        _require(c["state"]=="seated" and c["camera_id"]==cam and c["camera"]==m["controls"]["cameras"][cam]
                 and c["scoop_hide_render"] is False and c["frame"]==m["renderer"]["frame"],
                 f"Invalid seated {role} capture controls.")
        _pin_pose(stage["spec"],role,c["camera"],r["reopen"]["cameras"][cam])
    if not r["include_empty"]:
        return False
    base=captures["alternate"]
    empty=captures["alternate_empty"]
    state=m["states"]["empty_well"]
    _require(empty["state"]=="empty_well" and base["camera_id"]==empty["camera_id"] and base["camera"]==empty["camera"]
             and base["frame"]==empty["frame"] and empty["scoop_hide_render"] is True
             and state["scoop_id"]==scoop and state["source_saved"] is False
             and state["only_changed_property"]=="scoop.hide_render" and state["restored_scoop_visible"] is True
             and state["capture"]=="alternate_empty" and state["matched_to"]=="alternate",
             "Empty-well witness is not an isolated same-view scoop visibility change.")
    _require(r["hashes"]["alternate_empty"]!=r["hashes"]["alternate"],
             "Empty-well bytes duplicate the seated view.")
    return True


def _look_pair(c,b,name):
    from copy import deepcopy
    a,d=deepcopy(c),deepcopy(b)
    _require(a.pop("experiment")=="control" and d.pop("experiment")=="porcelain_readability",
             "Mismatched finish experiment IDs.")
    _require(a.pop("controlled_change") is None, "Control unexpectedly contains an intervention.")
    change=d.pop("controlled_change")
    _require(change["asset_id"]==name and change["physical_field"]=="base_color_linear"
             and change["scale"]==.76, "Incorrect experiment target, physical field or fixed scale.")
    x,y=a["surfaces"][name],d["surfaces"][name]
    orig,modified=x.pop("color_linear"),y.pop("color_linear")
    _require(x["role"]=="porcelain" and x["material_id"]==y["material_id"]
             and math.dist(_vec(orig,3),_vec(change["original"],3))<=1e-9
             and math.dist(_vec(modified,3),_vec(change["candidate"],3))<=1e-9
             and math.dist(modified,[v*.76 for v in orig])<=1e-9,
             "Measured recipe does not show precisely the permitted diffuse change.")
    assigned_old,assigned_new=x.pop("assigned_base_color_linear"),y.pop("assigned_base_color_linear")
    _require(math.dist(_vec(assigned_old,3),orig)<=2e-6 and math.dist(_vec(assigned_new,3),modified)<=2e-6,
             "Assigned native shader values differ from the proposed physical delta.")
    _require(a==d, "A protected look field changed in addition to diffuse porcelain albedo.")
    return {"target":name,"original_linear_rgb":orig,"experimental_linear_rgb":modified,
            "scope":"Adapter recipe and assigned shader-value snapshots; not an artistic vote."}


def _renderer(stage):
    r,m=stage["r"],stage["m"]
    got=m["renderer"]
    saved=r["reopen"]["render_controls"]
    for field in ("denoising","adaptive_sampling","color_transform","exposure","gamma",
                  "film_transparent","pixel_aspect","frame"):
        _require(field in got, "Missing actual capture renderer setting: "+field)
    _require(got["engine"]=="CYCLES" and got["device"]=="CPU"
             and (got["width"],got["height"])==_SIZE and got["seed"]==37
             and type(got["samples"]) is int and 24<=got["samples"]<=128
             and got["denoising"] is False and got["adaptive_sampling"] is False
             and got["pixel_aspect"]==[1,1] and got["color_transform"]=="AgX",
             "Renderer does not meet the bounded paired CPU policy.")
    mapping={"samples":"samples","seed":"seed","denoising":"denoise",
             "adaptive_sampling":"adaptive_sampling","color_transform":"view_transform","exposure":"exposure_ev"}
    _require(saved["dimensions_px"]==list(_SIZE) and saved["percentage"]==100
             and all(got[k]==saved[v] for k,v in mapping.items()),
             "Adapter raster controls disagree with the independent reopen.")
    return got,saved


def _saved_scope(control,candidate,change):
    from copy import deepcopy
    a=deepcopy(control["r"]["reopen"])
    b=deepcopy(candidate["r"]["reopen"])
    target=change["target"]
    av=a["meshes"][target]["materials"]
    bv=b["meshes"][target]["materials"]
    _require(len(av)==len(bv)==1,"Porcelain target must have one unambiguous saved material.")
    old=_vec(av[0].pop("base_color"),4)
    new=_vec(bv[0].pop("base_color"),4)
    _require(math.dist(old[:3],change["original_linear_rgb"])<=2e-6
             and math.dist(new[:3],change["experimental_linear_rgb"])<=2e-6
             and old[3]==new[3],"Independently reopened Principled base color does not match the proposed delta.")
    _require(a==b,"Independent reopen found a protected state change outside porcelain RGB.")
    return {"status":"bound","base_color_linear_before":list(old),"base_color_linear_after":list(new),
            "scope":"Reopened state as reported by runtime; only the porcelain base color differs in this receipt."}


def _decode_pair_pngs(stage):
    import numpy as np
    from PIL import Image
    from .base import digest
    import hashlib

    arrays={}
    for role in stage["m"]["views"]:
        path=stage["files"][role]
        attestation=stage["r"]["images"][role]
        with Image.open(path,formats=["PNG"]) as image:
            _require(image.size==_SIZE and not getattr(image,"is_animated",False),
                     "Unexpected image size or multi-frame PNG.")
            array=np.asarray(image.convert("RGB")).copy()
        actual=hashlib.sha256(array.tobytes()).hexdigest()
        _require(actual==attestation["decoded_rgb_sha256"] and digest(path)==attestation["png_sha256"]
                 and attestation["png_sha256"]==stage["r"]["hashes"][role]
                 and float(array.std(axis=(0,1)).max())>2,
                 f"Actual raster readback differs from receipt: {role}.")
        arrays[role]=array
    if "alternate_empty" in arrays:
        _require(not np.array_equal(arrays["alternate_empty"],arrays["alternate"]),
                 "Empty-well view did not change decoded pixels.")
    return arrays


def _display_crops(spec,a,b,out):
    from PIL import Image,ImageDraw
    import numpy as np
    match = any(w["center_m"]==[-.005,.026] and w["size_m"]==[.038,.030]
                for w in spec["wells"])
    if not (match and spec["cameras"]["alternate_m"]==[0,0,.30]
            and spec["cameras"]["lens_mm"]==55 and spec["body"]["height_m"]==.018):
        return {"status":"not_sampled","reason":"Documented Stage 1 pixel crop cannot transfer to this framing."}, {}
    images = a["alternate"],b["alternate"]
    patches = {}
    board=Image.new("RGB",(290,190),"#17212c")
    pen=ImageDraw.Draw(board)
    pen.text((110,9),"Control",fill="white")
    pen.text((200,9),"Experiment",fill="white")
    for j,(label,rect) in enumerate(_CROPS.items()):
        x0,y0,x1,y1=rect
        pair=[]
        pen.text((5,27+78*j),label,fill="white")
        for i,img in enumerate(images):
            crop=img[y0:y1,x0:x1]
            luma=crop @ np.array([.2126,.7152,.0722])
            pair.append({"median_luma_code":round(float(np.median(luma)),3),
                         "fraction_any_channel_ge_254":round(float((crop>=254).any(axis=-1).mean()),6)})
            patch=Image.fromarray(crop)
            board.paste(patch.resize((patch.width*8,patch.height*8),Image.Resampling.NEAREST),(110+i*90,27+78*j))
        patches[label]={"bbox_xyxy_px":list(rect),"control":pair[0],"candidate":pair[1]}
    board.save(out/"porcelain-crops.png")
    gap={role: round(patches["well2_lip"][role]["median_luma_code"] - patches["well2_floor"][role]["median_luma_code"],3)
         for role in ("control","candidate")}
    return {"status":"measured","patches":patches,"lip_minus_floor_code":gap,
            "scope":"Selected well-2 lip/floor samples in native overhead PNGs, display RGB8 top-left half-open; not physical luminance, perception or artistic proof."}, {"crop_board":"porcelain-crops.png"}


def compare_assembly_pair(control_dir, candidate_dir, out, *, expected_spec_sha256=None):
    """Require documented matched technical controls before observing appearance."""
    from .base import root_dir, write
    out=root_dir(out)
    _require(out.is_dir() and not any(out.iterdir()), "Pair evidence output must already exist and be empty.")
    default={"schema_version":1,"visual_review":"pending","accepted_state":"unchanged","artifacts":{}}
    try:
        a,b=root_dir(control_dir),root_dir(candidate_dir)
        _require(a!=b, "Need distinct archived control and candidate stages.")
        control=_read_pair_stage(a,"control")
        candidate=_read_pair_stage(b,"porcelain_readability")
        c,d=control["r"],candidate["r"]
        _require(c["spec_sha256"]==d["spec_sha256"] and c["input_sha256"]==d["input_sha256"]
                 and control["spec"]==candidate["spec"], "Source or validated spec changed across the pair.")
        if expected_spec_sha256 is not None:
            _require(c["spec_sha256"]==expected_spec_sha256, "Pair does not bind the independently pinned spec.")
        _require(all(c[k]==d[k] for k in ("adapter_sha256","look_sha256","geometry_sha256")),
                 "Native adapter, geometry or look source revisions differ.")
        _require(c["reopen"]["version"]==d["reopen"]["version"], "Blender versions differ.")
        am,bm=control["m"],candidate["m"]
        for k in ("body","wells","insert","controls"):
            _require(am[k]==bm[k], f"Protected {k} changed across the pair.")
        _require(_renderer(control)==_renderer(candidate), "Matched sampling or native render controls changed.")
        empties=[_check_states(s) for s in (control,candidate)]
        if not any(empties):
            raise Pending("Neither admitted stage includes a same-view empty-well witness.")
        change=_look_pair(am["look"],bm["look"],control["spec"]["body"]["id"])
        independent_scope=_saved_scope(control,candidate,change)
        x,y=_decode_pair_pngs(control),_decode_pair_pngs(candidate)
        display,artifacts=_display_crops(control["spec"],x,y,out)
    except (Pending,OSError,ImportError) as exc:
        return default | {"status":"inconclusive","reason":str(exc)}
    except (ValueError,KeyError,TypeError,AttributeError,OverflowError) as exc:
        return default | {"status":"rejected","reason":str(exc)}
    result=default | {
        "status":"eligible","reason":"Technical compare controls held for the isolated experiment; artistic acceptance remains open.",
        "material_change":change | {"reopened":independent_scope},
        "display":display,"empty_well":{"control":empties[0],"candidate":empties[1]},
        "bindings":{"control_receipt_sha256":control["receipt_sha256"],
                    "candidate_receipt_sha256":candidate["receipt_sha256"],
                    "spec_sha256":c["spec_sha256"],"control":c["hashes"],"candidate":d["hashes"]},
        "artifacts":artifacts | {"report":"comparison.json"},
    }
    write(out/"comparison.json",result)
    return result
