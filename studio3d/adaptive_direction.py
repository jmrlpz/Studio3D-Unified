"""Propose one evidence-bound repair for the public bench-stand diagnostic."""

from pathlib import Path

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


def _changed_paths(before, after, prefix=""):
    """Find all source changes, including order and unknown fields."""
    if isinstance(before, dict) and isinstance(after, dict):
        for key in sorted(before.keys() | after.keys()):
            here = f"{prefix}.{key}" if prefix else key
            if key not in before or key not in after:
                yield here
            else:
                yield from _changed_paths(before[key], after[key], here)
    elif isinstance(before, list) and isinstance(after, list):
        if len(before) != len(after):
            yield prefix
        else:
            for index, (a, b) in enumerate(zip(before, after)):
                yield from _changed_paths(a, b, f"{prefix}[{index}]")
    elif before != after:
        yield prefix


def _inspect_scope(before, after, edit):
    """Compare exact source records; allow only roundoff at the authorized Z."""
    from copy import deepcopy
    from math import isclose

    validate("Scene", after)
    expected = deepcopy(before)
    target = next(i for i, row in enumerate(expected["objects"])
                  if row["id"] == edit["asset_id"])
    expected_z = expected["objects"][target]["center_m"][2] + edit["delta_m"][2]
    expected["objects"][target]["center_m"][2] = expected_z
    actual = deepcopy(after)
    if target < len(actual["objects"]):
        z = actual["objects"][target]["center_m"][2]
        if isclose(z, expected_z, rel_tol=0, abs_tol=1e-12):
            actual["objects"][target]["center_m"][2] = expected_z
    return list(_changed_paths(expected, actual))


def apply_proposal(scene_path: Path, plan: dict, observations: list[dict],
                   out: Path) -> dict:
    """Write a scoped Scene.v1 sibling, without changing any accepted pointer."""
    from tempfile import TemporaryDirectory

    from . import workshop
    from .adaptive_craft import measure_contact
    from .base import digest, encode, root_dir
    from .contracts import record

    def result(status, reason, artifacts=None, evidence=None):
        return dict(status=status, artifacts=artifacts or {}, reason=reason,
                    observations=evidence or [])

    def write_new(path, data):
        with path.open("x", encoding="utf-8") as handle:
            handle.write(encode(data) + "\n")

    try:
        out = root_dir(out)
        source = root_dir(scene_path)
        if not out.is_dir() or any(out.iterdir()):
            return result("rejected", "Use a precreated empty output directory.")
    except (ValueError, OSError) as exc:
        return result("rejected", "Invalid source or output path: " + str(exc))

    raw_sha = None
    edit = None
    before_measure = None
    after_measure = None
    unexpected_paths = []
    source_preserved = None
    receipt_name = "receipt.json"

    def finish(status, reason, candidate_sha=None):
        artifacts = {}
        if status == "candidate":
            artifacts = dict(scene="scene.json", edit="edit.json")
        decision = None
        if status == "rejected":
            # A held revision is identifiable without implying it was built,
            # shown or accepted. It has its own evidence record, never A/B.
            token = stamp({"source": raw_sha, "edit": edit, "reason": reason})[:16]
            decision = record("Decision", revision="rejected-" + token,
                              parent="scene-" + raw_sha[:16] if raw_sha else "unknown",
                              disposition="rejected", reason=reason[:2000],
                              mode="local", evidence=[receipt_name])
        receipt = dict(schema_version=1, status=status, reason=reason,
                       source_sha256=raw_sha, candidate_sha256=candidate_sha,
                       edit=edit, before=before_measure, after=after_measure,
                       unexpected_source_paths=unexpected_paths,
                       baseline_bytes_unchanged=source_preserved,
                       protected_source_unchanged=(not unexpected_paths if
                                                   status == "candidate" or unexpected_paths else None),
                       source_reopened=(status == "candidate"),
                       runtime_verified=False, matched_imagery_verified=False,
                       artistic_review="pending", accepted_state="unchanged",
                       decision=decision)
        try:
            write_new(out / receipt_name, receipt)
        except OSError as exc:
            return result("rejected", "Unable to persist the scope receipt: " + str(exc))
        artifacts["receipt"] = receipt_name
        return result(status, reason, artifacts, [after_measure] if after_measure else [])

    try:
        raw_sha = digest(source)
        baseline = workshop.prepare(source)
        source_preserved = digest(source) == raw_sha
        if not source_preserved:
            return finish("rejected", "Source changed during the initial read.")
        answer = propose(plan, baseline, observations)
        before_measure = answer.get("measurement")
        if answer["status"] == "none":
            return finish("none", answer["reason"])
        if answer["status"] != "proposed":
            return finish("rejected", answer["reason"])

        proposal = answer["proposal"]
        edit = record("Edit", **proposal, base_sha256=raw_sha)
        with TemporaryDirectory(dir=out, prefix=".scope-") as temp:
            staging = Path(temp)
            write_new(staging / "edit.json", edit)
            candidate = workshop.prepare(source, staging / "edit.json")
            unexpected_paths = _inspect_scope(baseline, candidate, edit)
            if unexpected_paths:
                after_measure = measure_contact(candidate)
                source_preserved = digest(source) == raw_sha
                return finish("rejected", "Candidate changes protected source fields or fails to apply the exact authorized edit.")
            write_new(staging / "scene.json", candidate)
            reopened = workshop.prepare(staging / "scene.json")
            unexpected_paths = _inspect_scope(baseline, reopened, edit)
            if unexpected_paths:
                return finish("rejected", "Reopened source is outside the authorized edit.")
            after_measure = measure_contact(reopened)
            if (after_measure.get("status") != "measured"
                    or after_measure.get("coverage") != "complete"
                    or after_measure.get("contact_pass") is not True
                    or not finite(after_measure.get("abs_residual_m"))
                    or after_measure["abs_residual_m"] > .0002
                    or after_measure["abs_residual_m"] >= before_measure["abs_residual_m"]):
                return finish("rejected", "Reopened source lacks verified contact improvement within 0.2 mm.")
            source_preserved = digest(source) == raw_sha
            if not source_preserved:
                return finish("rejected", "Protected source changed while preparing the candidate.")
            candidate_sha = digest(staging / "scene.json")
            # Both files are created exclusively in the caller's isolated
            # stage. Never overwrite even if another writer appears.
            write_new(out / "scene.json", reopened)
            write_new(out / "edit.json", edit)
            if digest(out / "scene.json") != candidate_sha:
                return finish("rejected", "Published sibling differs from the reopened source.")
            source_preserved = digest(source) == raw_sha
            if not source_preserved:
                return finish("rejected", "Protected source changed before the candidate receipt.")
        return finish("candidate", "Saved separate Scene.v1 with verified analytic contact and unchanged protected source fields. Native/runtime and art acceptance remain pending.",
                      candidate_sha)
    except (OSError, TypeError, ValueError, RecursionError) as exc:
        return finish("rejected", "Unable to apply or verify the scoped candidate: " + str(exc))
