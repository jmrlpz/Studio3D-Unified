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
