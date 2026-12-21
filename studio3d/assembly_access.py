"""Preregister one fixed sampled jaw test of the existing below-rim saddle."""
import hashlib
import json
import math

from .assembly_geometry import plan_pinchtab
from .assembly_plan import SCOOP_PINCHTAB, _rounded_distance, validate_insert_feature

_POLICY_ID = "scoop_access_jaws_v1"
_PAD_ACROSS_M = .009
_PAD_ALONG_M = .006
_PAD_HEIGHT_M = .0016
_PAD_XY_RADIUS_M = .00065
_GUARD_M = .000125
_HOVER_M = .0002
_OUTWARD_M, _FINAL_M = .0077, .0067
_STEP_M = .00025
_START_MARGIN_M = .00025
_CUT_FLOOR_GUARD_M = .0011
_LIGAMENT_M = .0025


def _seal(value):
    wire = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(wire.encode("utf-8")).hexdigest()


def _segments(distance):
    return max(1, math.ceil(distance / _STEP_M - 1e-12))


def _shoulder_screen(spec, well, center, major, pinch):
    # Entire sideways pad envelope, more conservative than exact shape or
    # the volume the cutter would remove. Geometric readback is still required.
    bounds = [0., 0.]
    bounds[major] = _PAD_ALONG_M/2 + _GUARD_M
    bounds[pinch] = _OUTWARD_M + _PAD_ACROSS_M/2 + _GUARD_M
    body = spec["body"]
    outer = min(-_rounded_distance(center[0]+a*bounds[0], center[1]+b*bounds[1],
                                   body["length_m"]/2, body["width_m"]/2, body["corner_m"])
                for a in (-1, 1) for b in (-1, 1))
    others = [
        (w["id"], math.hypot(*(max(0, abs(w["center_m"][i]-center[i])-w["size_m"][i]/2-bounds[i])
                              for i in range(2))))
        for w in spec["wells"] if w["id"] != well["id"]
    ]
    nearest = min(others, key=lambda row: row[1]) if others else None
    return {
        "status": "eligible_site_screen" if outer >= _LIGAMENT_M and (nearest is None or nearest[1] >= _LIGAMENT_M)
                  else "cut_not_authorized_by_screen",
        "bounds_xy_m": [[center[i]-bounds[i] for i in range(2)],
                        [center[i]+bounds[i] for i in range(2)]],
        "nominal_outer_wall_distance_m": outer,
        "nearest_other_well_id": nearest[0] if nearest else None,
        "nominal_nearest_other_well_distance_m": nearest[1] if nearest else None,
        "basis": "Full rectangular gauge envelope vs rounded outer plan and other well AABBs; not measured cut overlap.",
    }


def plan_access(spec: dict, *, target_id: str | None = None) -> dict:
    """Return a fresh deterministic metric contract; no runtime/mesh result input.

    The poses are tied to the original saddle formula and this policy's
    constants. Replaying the contract at identical source spec must not
    choose a different target, height, gauge, offset or response to collision.
    """
    eligibility = validate_insert_feature(spec, SCOOP_PINCHTAB, target_id=target_id)
    insert = spec["insert"]
    well = next(w for w in spec["wells"] if w["id"] == eligibility["well_id"])
    _, _, _, tab = plan_pinchtab(insert, well, spec["body"]["height_m"])
    major = "xy".index(tab["major_axis"])
    pinch = 1-major
    center = list(tab["center_m"])
    inner_floor = tab["inner_floor_z_m"]
    rim = insert["seated_top_m"]
    hover = _FINAL_M - _PAD_ACROSS_M/2 - tab["pinch_width_m"]/2
    margin = (tab["accessible_face_height_m"] - _PAD_HEIGHT_M)/2
    if (not math.isclose(hover, _HOVER_M, rel_tol=0., abs_tol=1e-10)
            or margin < _GUARD_M-1e-10):
        raise ValueError("The original saddle cannot admit the fixed jaw size and margins on its usable face.")
    face_z = (inner_floor + tab["top_z_m"])/2
    start_z = rim + _PAD_HEIGHT_M/2 + _START_MARGIN_M
    descent = start_z-face_z
    closing = _OUTWARD_M-_FINAL_M
    if descent <= 0 or closing <= 0:
        raise ValueError("Invalid above-rim or closing segment for the fixed gauge.")

    def row(index, phase, travel, z, offset):
        left = [*center, z]
        right = [*center, z]
        left[pinch] -= offset
        right[pinch] += offset
        return {"index": index, "phase": phase, "left_center_m": left, "right_center_m": right,
                "path_distance_m": travel}

    n = _segments(descent)
    samples = [row(i, "descent", descent*i/n, start_z-descent*i/n, _OUTWARD_M) for i in range(n+1)]
    m = _segments(closing)
    for i in range(1, m+1):
        travel = closing*i/m
        samples.append(row(len(samples), "closing", descent+travel, face_z, _OUTWARD_M-travel))
    size = [0., 0., _PAD_HEIGHT_M]
    size[major], size[pinch] = _PAD_ALONG_M, _PAD_ACROSS_M
    contract = {
        "policy_id": _POLICY_ID,
        "target_id": insert["id"], "well_id": well["id"], "units": "m",
        "major_axis": tab["major_axis"], "pinch_axis": "xy"[pinch],
        "saddle_center_m": center, "face_center_z_m": face_z, "rim_z_m": rim,
        "pad": {"size_m": size, "span_along_m": _PAD_ALONG_M, "span_across_m": _PAD_ACROSS_M,
                "height_m": _PAD_HEIGHT_M, "xy_corner_radius_m": _PAD_XY_RADIUS_M,
                "shape": "round-corner XY extrusion, flat top and bottom; not anatomy"},
        "policy": {"minimum_clearance_m": _GUARD_M, "final_hover_m": _HOVER_M,
                   "outward_offset_m": _OUTWARD_M, "final_offset_m": _FINAL_M,
                   "max_step_m": _STEP_M, "start_above_rim_m": _START_MARGIN_M},
        "samples": samples,
        "retreat_sample_indices": list(range(len(samples)-1, -1, -1)),
        "section_preflight": {
            "inner_floor_z_m": inner_floor, "usable_face_height_m": tab["accessible_face_height_m"],
            "pad_to_face_end_margin_m": margin, "pad_bottom_to_inner_floor_at_stop_m": face_z-_PAD_HEIGHT_M/2-inner_floor,
            "nominal_pad_to_tab_face_gap_at_stop_m": hover,
            "shoulder_site": _shoulder_screen(spec, well, center, major, pinch),
        },
        "relief_limits": {"min_cut_z_m": inner_floor+_CUT_FLOOR_GUARD_M,
                          "min_outer_or_other_well_ligament_m": _LIGAMENT_M, "max_local_sides": 2,
                          "condition": "Only actual obstruction on a nominated rim or socket shoulder can authorize a local trial."},
        "assessment": "Sampled rigid proxy only. Reverse repeats static poses, not a dynamic test. No clearance, human grip or continuous-sweep claim from this plan.",
    }
    contract["policy_sha256"] = _seal(contract)
    return contract
