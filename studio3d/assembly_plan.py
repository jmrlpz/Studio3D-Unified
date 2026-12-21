"""Bounded metric assembly sidecar; never a generic prose-to-mesh fallback."""
from copy import deepcopy
from hashlib import sha256
from itertools import combinations
import math
import re
import unicodedata

_PROTECTED = ("stage", "camera_hero", "camera_alternate", "window")
_MIN_WALL_M = .003
_MIN_FLOOR_M = .004
_ID = re.compile(r"[a-z][a-z0-9_]{0,31}")
_BRIEF = re.compile(
    r"(?:create|make|build|model) an editable (?P<size>[0-9]{1,3}(?:\.[0-9]{1,3})?)[ -]?"
    r"(?P<unit>mm|cm|m) porcelain seed-sorting tray with five offset kidney-shaped "
    r"(?:recesses|wells), a continuous rim, a flat non-rocking foot, and a separate "
    r"removable celadon scoop that nests flush without intersections\. "
    r"light it with a cloudy window; preserve the eye-level hero and overhead "
    r"alternate through material changes\.?"
)
_WELLS = (
    ((-.055, .023), (.038, .030)),
    ((-.005, .026), (.038, .030)),
    ((.048, .022), (.038, .030)),
    ((-.052, -.025), (.046, .032)),
    ((.025, -.025), (.066, .032)),
)


def _need(ok, reason):
    if not ok:
        raise ValueError(reason)


def _record(value, keys, name):
    _need(isinstance(value, dict) and set(value) == set(keys.split()), f"Unexpected or missing {name} fields.")
    return value


def _number(value, low, high, name):
    _need(type(value) in (int, float) and low <= value <= high and math.isfinite(value),
          f"{name} must be finite and in [{low}, {high}].")
    return value


def _vector(value, size, low, high, name):
    _need(isinstance(value, list) and len(value) == size, f"{name} must have {size} numeric coordinates.")
    return [_number(x, low, high, name) for x in value]


def _id(value):
    _need(isinstance(value, str) and _ID.fullmatch(value), "Use short lower-case assembly identifiers.")
    return value


def _rounded_distance(x, y, half_x, half_y, corner):
    """Signed distance to the enclosing rounded rectangle in source XY."""
    qx, qy = abs(x)-half_x+corner, abs(y)-half_y+corner
    return math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0) - corner


def _provenance(value):
    _need(isinstance(value, dict) and 1 <= len(value) <= 16, "Supply nonempty bounded assembly provenance.")
    for name, detail in value.items():
        _id(name)
        # Human provenance, not paths, commands, remote references or script snippets.
        _need(isinstance(detail, str) and 1 <= len(detail) <= 500 and detail.isprintable()
              and not any(mark in detail for mark in ("/", "\\", "<", ">", "`", "{", "}", "|"))
              and not re.search(r"(?i)\b(?:https?|file|ftp):|\.py\b|(?:import|exec|eval)\s*\(", detail),
              "Provenance takes only bounded human-readable labels.")


def validate_spec(spec: dict) -> dict:
    """Validate a detached sidecar; do not read paths or invoke any tool.

    Wells must stay inside their size_m AABBs. A conservative AABB wall
    check can refuse safe authored profiles; it cannot certify actual mesh
    support, insertion path or collision.
    """
    _record(spec, "schema_version kind units body wells insert cameras protection provenance", "assembly")
    _need(type(spec["schema_version"]) is int and spec["schema_version"] == 1
          and spec["kind"] == "recessed_plate" and spec["units"] == "m",
          "Expected recessed_plate sidecar v1 in metres.")
    body = _record(spec["body"], "id length_m width_m height_m corner_m", "body")
    length = _number(body["length_m"], .09, .40, "body length")
    width = _number(body["width_m"], .065, .32, "body width")
    height = _number(body["height_m"], .010, .038, "body height")
    corner = _number(body["corner_m"], .003, min(.04, min(length, width) / 2 - _MIN_WALL_M), "body corner")
    protection = spec["protection"]
    _need(isinstance(protection, list) and len(protection) == len(_PROTECTED)
          and all(isinstance(x, str) for x in protection) and set(protection) == set(_PROTECTED),
          "Protect stage, hero camera, alternate camera and window.")
    ids = set(_PROTECTED) | {_id(body["id"])}
    _need(body["id"] not in _PROTECTED, "Body ID is protected.")

    wells = spec["wells"]
    _need(isinstance(wells, list) and 1 <= len(wells) <= 8, "Support one to eight wells.")
    extents, by_id = [], {}
    for well in wells:
        _record(well, "id center_m size_m depth_m indent", "well")
        name = _id(well["id"])
        _need(name not in ids, f"Duplicated or protected ID: {name}.")
        ids.add(name)
        x, y = _vector(well["center_m"], 2, -.20, .20, "well centre")
        w, d = _vector(well["size_m"], 2, .015, .14, "well width and depth")
        _need(.35 <= w/d <= 3.0, "Well shape elongation exceeds the supported kidney profile.")
        _number(well["indent"], .08, .30, "kidney indentation")
        _number(well["depth_m"], .003, min(.018, height - _MIN_FLOOR_M), "well depth")
        _need(all(_rounded_distance(x + a*w/2, y + b*d/2, length/2, width/2, corner)
                  <= -_MIN_WALL_M + 1e-10 for a in (-1, 1) for b in (-1, 1)),
              f"{name} violates the 3 mm outer wall margin.")
        extents.append((name, x, y, w, d))
        by_id[name] = well

    for (a, x, y, w, d), (b, u, v, s, t) in combinations(extents, 2):
        distance = math.hypot(max(0, abs(x-u)-(w+s)/2), max(0, abs(y-v)-(d+t)/2))
        _need(distance >= _MIN_WALL_M - 1e-10, f"{a} and {b} overlap or leave less than 3 mm solid wall.")

    insert = _record(spec["insert"], "id well_id clearance_m seated_top_m", "insert")
    _need(_id(insert["id"]) not in ids and _id(insert["well_id"]) in by_id,
          "Insert needs a distinct ID and an existing destination well.")
    destination = by_id[insert["well_id"]]
    clearance = _number(insert["clearance_m"], .0004, .004, "nominal insert clearance")
    _need(min(destination["size_m"]) - 2*clearance >= .012, "Insert clearance leaves no useful scoop width.")
    seat = _number(insert["seated_top_m"], height - .0004, height + .0004, "flush seat height")
    _need(destination["depth_m"] - (height - seat) >= .0024, "Insufficient cavity depth for the seated insert.")

    cams = _record(spec["cameras"], "hero_m alternate_m aim_m lens_mm", "cameras")
    hero = _vector(cams["hero_m"], 3, -1, 1, "hero camera")
    alternate = _vector(cams["alternate_m"], 3, -1, 1, "alternate camera")
    aim = _vector(cams["aim_m"], 3, -.12, .12, "camera aim")
    _need(hero[2] > height and alternate[2] > height and math.dist(hero, alternate) >= .02
          and min(math.dist(hero, aim), math.dist(alternate, aim)) >= .05,
          "Need two distinct above-stage camera poses separated from the aim.")
    _number(cams["lens_mm"], 24, 100, "camera focal length")
    _provenance(spec["provenance"])
    return deepcopy(spec)


SCOOP_PINCHTAB = "scoop_pinchtab"
_PINCH_MIN_LENGTH_M, _PINCH_MAX_LENGTH_M = .014, .0166
_PINCH_ROOT_WIDTH_M = .005
_PINCH_FACE_WIDTH_M = .004
_PINCH_APPROACH_EACH_M = .007
_PINCH_MIN_RISE_M, _PINCH_MAX_RISE_M = .0025, .0034
_PINCH_RIM_MARGIN_M = .0005


def validate_insert_feature(spec: dict, feature_id: str, *, target_id: str | None = None) -> dict:
    """Explicit lab-only eligibility for one feature; never an Assembly.v1 field.

    A nominal vertical/footprint screen is not an evaluated mesh or hand
    access test. The authoring and reopened-mesh gates must independently
    check the sampled section, sealed root, exterior and insertion envelope.
    """
    _need(type(feature_id) is str and feature_id == SCOOP_PINCHTAB,
          "Unknown insert feature; only the explicit scoop_pinchtab lab proposal is supported.")
    data = validate_spec(spec)
    insert = data["insert"]
    target = insert["id"] if target_id is None else _id(target_id)
    _need(target == insert["id"] and target not in data["protection"],
          "The pinch cue may target only the separate seated insert; body, wells and protected roles are out of scope.")
    well = next(w for w in data["wells"] if w["id"] == insert["well_id"])
    depth = well["depth_m"]
    rim = insert["seated_top_m"]
    # These are the existing hollow insert recipe's nominal floor/stock,
    # not measurements of a modified or reopened mesh.
    pocket_bottom = data["body"]["height_m"] - depth
    scoop_bottom = pocket_bottom + .00022
    floor_stock = min(.0012, (rim - scoop_bottom) * .30)
    inner_floor = scoop_bottom + floor_stock
    usable_rise = rim - inner_floor - _PINCH_RIM_MARGIN_M
    _need(usable_rise >= _PINCH_MIN_RISE_M,
          "The insert is too shallow for a 2.5 mm rise while staying 0.5 mm below its rim.")

    wall_stock = min(.00125, depth * .21)
    inset = insert["clearance_m"] + wall_stock * 1.45
    # Optimistic cross-section AABB: real floor taper, the concave notch
    # and tip placement can reduce free space. A pass grants no fit claim.
    footprint = [span - 2 * inset for span in well["size_m"]]
    _need(footprint[0] >= _PINCH_MIN_LENGTH_M
          and footprint[1] >= _PINCH_ROOT_WIDTH_M + 2 * _PINCH_APPROACH_EACH_M,
          "The insert footprint is too narrow or short for the pinch cue and its short-axis approach corridors.")
    return {
        "feature_id": SCOOP_PINCHTAB, "status": "eligible_preflight",
        "target_id": target, "well_id": well["id"], "units": "m",
        "purpose": "A recessed lift cue with opposed faces and a rounded root, not an ergonomic approval.",
        "bounds": {
            "long_axis_m": [_PINCH_MIN_LENGTH_M, min(_PINCH_MAX_LENGTH_M, footprint[0])],
            "short_axis_root_m": _PINCH_ROOT_WIDTH_M, "short_axis_crest_m": _PINCH_FACE_WIDTH_M,
            "rise_above_inner_floor_m": [_PINCH_MIN_RISE_M, min(_PINCH_MAX_RISE_M, usable_rise)],
            "min_rim_margin_m": _PINCH_RIM_MARGIN_M, "nominal_approach_each_side_m": _PINCH_APPROACH_EACH_M,
        },
        "nominal": {"inner_floor_m": inner_floor, "rim_m": rim,
                    "optimistic_inner_aabb_span_m": footprint},
        "preserves": ["source sidecar bytes", "insert exterior/profile/rim", "body/socket",
                      "materials", "protected controls"],
        "limitations": "Only a preflight screen. Require measured section, connected evaluated shell, unchanged fit and review of lift accessibility; human grip is unverified.",
        "acceptance": "experimental_not_adopted",
    }


def plan(brief: str) -> dict:
    """Map a supported positive contract to parameters, or preserve native scope."""
    _need(isinstance(brief, str) and brief.strip() and len(brief.encode("utf-8")) <= 16384,
          "Use a nonempty UTF-8 brief of at most 16 KiB.")
    normalized = unicodedata.normalize("NFKC", brief).casefold().replace("‐", "-").replace("‑", "-")
    match = _BRIEF.fullmatch(" ".join(normalized.split()))
    native = {
        "status": "native", "spec": None, "observations": [],
        "reason": "No supported recessed-plate language contract matched; preserve the brief and use native authoring.",
        "brief": brief,
    }
    if not match:
        return native
    length = round(float(match["size"]) * {"mm": .001, "cm": .01, "m": 1.0}[match["unit"]], 9)
    if not .15 <= length <= .23:
        return native | {"reason": "Requested length falls outside the bounded five-well layout (150–230 mm)."}
    ratio = length / .18

    def scaled(x):
        return round(x*ratio, 9)

    spec = {
        "schema_version": 1, "kind": "recessed_plate", "units": "m",
        "body": {"id": "tray", "length_m": length, "width_m": scaled(.112), "height_m": .018,
                 "corner_m": scaled(.012)},
        "wells": [{"id": f"well_{i}", "center_m": [scaled(v) for v in center],
                   "size_m": [scaled(v) for v in size], "depth_m": .007, "indent": .17}
                  for i, (center, size) in enumerate(_WELLS, 1)],
        "insert": {"id": "scoop", "well_id": "well_5", "clearance_m": .0012, "seated_top_m": .018},
        "cameras": {"hero_m": [.20, -.25, .089], "alternate_m": [0, 0, .30], "aim_m": [0, 0, .015], "lens_mm": 55},
        "protection": list(_PROTECTED),
        "provenance": {
            "brief": "Caller requests five offset kidney-shaped wells, a continuous rim, flat foot and removable flush scoop.",
            "brief_sha256": sha256(brief.encode("utf-8")).hexdigest(),
            "length_m": f"Caller specified {match['size']} {match['unit']}; stored in metres.",
            "other_dimensions": "Production assumptions: scaled plate width, well layout, stock, recess depth and nominal clearance; insert seats in the fifth well.",
            "material_intent": "Caller asks for porcelain and celadon; numerical shading and render evidence are not part of this sidecar.",
            "cameras": "Fixed named development poses; the caller requested eye-level and overhead roles, not exact poses.",
        },
    }
    return {
        "status": "supported", "spec": validate_spec(spec), "brief": brief,
        "reason": "Bounded five-well tray with explicit metric length; physical assumptions remain editable.",
        "observations": [
            {"kind": "construction_scope", "note": "Floor is Z=0 in a right-handed Z-up source. The fifth well seats the separate scoop."},
            {"kind": "validation_scope", "note": "Plan reserves conservative solid walls. Actual support, insertion clearance and rendering are unverified."},
        ],
    }
