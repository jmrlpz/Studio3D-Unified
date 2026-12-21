"""Propose one evidence-bound repair for the public bench-stand diagnostic."""

from .base import stamp
from .contracts import validate
from .production_evidence import finite


def propose(plan: dict, scene: dict, observations: list[dict]) -> dict:
    """Keep the original untouched. A proposal is not a decision or a render."""
    def result(status, reason, proposal=None, measurement=None):
        return dict(status=status, proposal=proposal, reason=reason,
                    measurement=measurement)

    route = plan.get("route") if isinstance(plan, dict) else None
    if not isinstance(route, dict) or route.get("kind") != "bench_stand":
        return result("none", "No scoped automatic repair for this route.")
    try:
        validate("Scene", scene)
    except (TypeError, ValueError, RecursionError) as exc:
        return result("blocked", "Invalid Scene.v1: " + str(exc)[:180])

    # This is a single-joint, flat-box diagnostic, not a generic contact solver.
    joint = {"above": "upright", "below": "base", "tolerance_m": .0002}
    ids = [obj["id"] for obj in scene["objects"]]
    if (scene["contacts"] != [joint] or len(ids) != len(set(ids))
            or not {"upright", "base"}.issubset(ids)
            or "upright" in scene["protect"] or "base" not in scene["protect"]
            or not set(scene["protect"]).issubset(ids)):
        return result("blocked", "Scene does not authorize only the expected upright-to-base joint repair.")

    if not isinstance(observations, list):
        return result("blocked", "Missing independently measurable joint observation.")
    witnesses = [item for item in observations if isinstance(item, dict)
                 and item.get("kind") == "contact"
                 and item.get("above") == "upright" and item.get("below") == "base"]
    if len(witnesses) != 1:
        return result("blocked", "Expected exactly one source-bound upright-to-base observation.")
    observed = witnesses[0]
    if observed.get("evaluated_scene_sha256") != stamp(scene):
        return result("blocked", "Joint observation was not measured on this Scene.v1.")
    if observed.get("status") != "measured" or observed.get("coverage") != "complete":
        return result("blocked", "Joint lacks a supported, complete footprint measurement.")

    # Reuse craft's real measurement; arbitrary observations are not authority.
    from .adaptive_craft import measure_contact

    checked = measure_contact(scene, "upright", "base")
    fields = ("min_gap_m", "max_gap_m", "abs_residual_m", "tolerance_m", "footprint_m2")
    if (checked.get("status") != "measured" or checked.get("coverage") != "complete"
            or checked.get("evaluated_scene_sha256") != observed["evaluated_scene_sha256"]
            or type(checked.get("contact_pass")) is not bool
            or observed.get("contact_pass") is not checked["contact_pass"]
            or not all(finite(checked.get(k)) and finite(observed.get(k))
                       and checked[k] == observed[k] for k in fields)):
        return result("blocked", "Joint measurement contradicts the source or observation.")

    lo, hi = checked["min_gap_m"], checked["max_gap_m"]
    tolerance = joint["tolerance_m"]
    if checked["contact_pass"]:
        return result("none", "Complete footprint is already within contact tolerance.",
                      measurement=checked)

    # Only remove a small, uniform positive gap. Do not infer a solution for
    # penetration, tilted supports, an incomplete footprint, or a large move.
    if not tolerance < lo <= hi <= .005 or hi - lo > 1e-9:
        return result("blocked", "Gap is not a small, uniformly positive supported separation.",
                      measurement=checked)

    correction = {"operation": "translate", "asset_id": "upright",
                  "delta_m": [0, 0, -round((lo + hi) / 2, 9)]}
    return result("proposed", "Lower only the upright by the measured gap. "
                  "Reopen the candidate, remeasure contact and check protected features "
                  "before any acceptance.", correction, checked)
