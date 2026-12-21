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


_FINISH_VIEWS = ("hero", "alternate")
_FINISH_FILES = ("scene.json", "workshop.blend", "readback.json", "captures.json",
                 "hero.png", "alternate.png")
_FINISH_CONTROLS = {
    "camera_world_matrix", "lens_mm", "camera_clip_m", "frame", "projection",
    "sensor_mm", "sensor_fit", "sensor_shift", "key", "sky", "width", "height",
    "device", "engine", "samples", "seed", "exposure", "color_transform", "look",
    "gamma", "denoising", "adaptive_sampling", "pixel_aspect",
}


class _FinishRejected(ValueError):
    pass


def _finish_check(ok, reason):
    if not ok:
        raise _FinishRejected(reason)


def _finish_aim_matches(scene, eye, pose):
    from math import dist, hypot

    look = scene["look_m"]
    separation = dist(look, eye)
    if not separation:
        return False
    toward = [(look[i] - eye[i]) / separation for i in range(3)]
    # workshop's -Z/Y tracking aligns the camera's up with world Z projected
    # into the image plane. This bounded composition has no vertical view.
    up = [int(i == 2) - toward[2] * toward[i] for i in range(3)]
    up_length = hypot(*up)
    return (up_length > 1e-6
            and -sum(pose[i][2] * toward[i] for i in range(3)) >= 1 - 1e-7
            and sum(pose[i][1] * up[i] for i in range(3)) / up_length >= 1 - 1e-7)


def _finish_stage(directory):
    from .base import digest, path, read, root_dir
    from .production_evidence import matrix, png

    root = root_dir(directory)
    receipt_path = path(root, "receipt.json")
    receipt_sha = digest(receipt_path)
    receipt = read(receipt_path)
    if (receipt["schema_version"] != 1 or receipt.get("comparison") is not True
            or receipt["observed_backend"] != "blender-cycles-cpu"):
        raise ValueError("No verified native CPU finish-comparison stage.")
    hashes = {}
    for name in _FINISH_FILES:
        artifact = path(root, name)
        if not artifact.is_file() or not 0 < artifact.stat().st_size <= 32*1024**2:
            raise ValueError(f"Missing or oversized native artifact: {name}.")
        hashes[name] = digest(artifact)
        _finish_check(hashes[name] == receipt["hashes"][name],
                      f"Native stage artifact hash mismatch: {name}.")
    scene = validate("Scene", read(path(root, "scene.json")))
    native = read(path(root, "readback.json"))
    captures = read(path(root, "captures.json"))
    _finish_check(receipt["scene_sha256"] == hashes["scene.json"]
                  and receipt["scene_stamp"] == stamp(scene)
                  and receipt["native"] == native and receipt["captures"] == captures,
                  "Native source/readback/capture witnesses do not match this stage.")
    if (native.get("setup") != "fresh-process, autoexec disabled"
            or native.get("units") != "m" or native.get("coordinates") != "right-handed Z-up"):
        raise ValueError("Missing native reopen and metre-basis witness.")
    if set(captures) != set(_FINISH_VIEWS):
        raise ValueError("Both public views are required; no substitute or withheld view.")
    for view, eye_field in zip(_FINISH_VIEWS, ("eye_m", "alternate_m")):
        controls = captures[view]
        if not _FINISH_CONTROLS.issubset(controls):
            raise ValueError(f"Incomplete camera, light or render controls for {view}.")
        pose = controls["camera_world_matrix"]
        matrix([item for row in pose for item in row])
        _finish_check(controls["lens_mm"] == scene["lens_mm"]
                      and all(abs(pose[i][3] - scene[eye_field][i]) <= 2e-6 for i in range(3)),
                      f"{view} lens or eye conflicts with the pinned source.")
        _finish_check(_finish_aim_matches(scene, scene[eye_field], pose),
                      f"{view} aim or roll conflicts with the pinned source.")
        key = controls["key"]["position_m"]
        _finish_check(len(key) == 3 and all(finite(v) and abs(v - want) <= 2e-6
                                           for v, want in zip(key, scene["key_m"]))
                      and controls["sky"] == scene["sky"],
                      f"{view} light position or sky conflicts with the pinned source.")
        shape, _ = png(path(root, view + ".png"))
        _finish_check(shape == [controls["width"], controls["height"]],
                      f"{view} PNG dimensions conflict with capture controls.")
        policy = type(controls["samples"]) is int and (
            (controls["denoising"] is True and controls["samples"] >= 8)
            or (controls["denoising"] is False and controls["samples"] >= 64))
        if not (controls["device"] == "CPU" and controls["engine"] == "CYCLES"
                and controls["color_transform"] == "AgX"
                and policy):
            raise ValueError("No confirmed common Cycles CPU/AgX finish-preview policy.")
    _finish_check(captures["hero"]["camera_world_matrix"] != captures["alternate"]["camera_world_matrix"]
                  and hashes["hero.png"] != hashes["alternate.png"],
                  "Hero and alternate must be distinct captures.")
    return receipt, scene, native, captures, hashes, receipt_sha


def review_finish(control: Path, candidate: Path, observations: dict, *,
                  expected_scene_sha256: str | None = None) -> dict:
    """Read-only native finish gate. The caller pins the corrected R3 Scene byte SHA."""
    def verdict(status, reason, **extra):
        return dict(status=status, reason=reason, accepted_state="unchanged",
                    accepted_scene_sha256=expected_scene_sha256, artistic_review="pending",
                    aligned_score=None, **extra)

    if (not isinstance(expected_scene_sha256, str) or len(expected_scene_sha256) != 64
            or any(c not in "0123456789abcdef" for c in expected_scene_sha256)):
        return verdict("inconclusive", "Missing pinned SHA of the prior corrected comparison source.")
    try:
        a, scene, base, base_caps, base_hashes, base_sha = _finish_stage(control)
        b, next_scene, trial, trial_caps, trial_hashes, trial_sha = _finish_stage(candidate)
        _finish_check(base_hashes["scene.json"] == trial_hashes["scene.json"] == expected_scene_sha256
                      and scene == next_scene, "Both stages must use the exact pinned corrected Scene.v1.")
        _finish_check(base_caps == trial_caps, "Camera/lens/frame/light/render controls differ; no aligned comparison.")
        _finish_check(a["finish"] is None and base["finish"] is None,
                      "Control already contains a finish intervention.")
        recipe = b["finish"]
        proof = trial["finish"]
        if not isinstance(recipe, dict) or not isinstance(proof, dict):
            raise ValueError("Expected a reopened native finish witness.")
        target = "upright"
        _finish_check(recipe.get("kind") == "brushed_metal" and recipe.get("asset_id") == target
                      and recipe.get("axis") == "z" and finite(recipe.get("spacing_m"))
                      and .00007 <= recipe["spacing_m"] <= .001
                      and all(proof.get(key) == recipe[key]
                              for key in ("kind", "asset_id", "axis", "spacing_m"))
                      and proof.get("verified") is True
                      and proof.get("texture_basis") == "applied local object metres"
                      and proof.get("characteristic_spacing_m") == recipe["spacing_m"]
                      and proof.get("consumers") == [target] and target not in scene["protect"],
                      "Reopened finish did not match the scoped, metre-scaled upright recipe.")
        base_graph, trial_graph = base["material_graphs"], trial["material_graphs"]
        ids = {obj["id"] for obj in scene["objects"]}
        if set(base_graph) != ids or set(trial_graph) != ids:
            raise ValueError("Incomplete native material graphs or unknown material consumer.")
        _finish_check(all(base_graph[k] == trial_graph[k] for k in ids - {target}),
                      "Protected or non-target native material graphs changed.")
        _finish_check(base_graph[target] != trial_graph[target], "Target material graph did not change.")
        scope = {"finish", "material_graphs"}
        _finish_check({k: v for k, v in base.items() if k not in scope}
                      == {k: v for k, v in trial.items() if k not in scope},
                      "Native geometry, transforms, contact or protected editable controls changed.")
        contact = [j for j in trial["contacts"] if j["above"] == target and j["below"] == "base"]
        _finish_check(len(contact) == 1 and contact[0]["coverage"] == "complete"
                      and contact[0]["contact_pass"] is True
                      and all(finite(contact[0][bound]) and abs(contact[0][bound]) <= .0002
                              for bound in ("min_gap_m", "max_gap_m")),
                      "Reopened upright requires complete footprint support within 0.2 mm.")

        if not isinstance(observations, dict) or observations.get("status") != "measured":
            if isinstance(observations, dict) and observations.get("status") == "rejected":
                return verdict("rejected", "Independent paired-crop evidence rejected the captures.")
            return verdict("inconclusive", "Native scope passed; paired public crop observations are unavailable.")
        expected_bindings = dict(scene_sha256=expected_scene_sha256,
                                 control_receipt_sha256=base_sha, candidate_receipt_sha256=trial_sha,
                                 views={view: dict(control_png_sha256=base_hashes[view+".png"],
                                                   candidate_png_sha256=trial_hashes[view+".png"])
                                        for view in _FINISH_VIEWS})
        _finish_check(observations["bindings"] == expected_bindings,
                      "Paired crop observations are bound to a different receipt or PNG.")
        if set(observations["views"]) != set(_FINISH_VIEWS):
            return verdict("inconclusive", "Paired crop observations do not cover both public views.")
        deltas = [observations["views"][v]["upright"]["mean_abs_rgb8_code_delta"]
                  for v in _FINISH_VIEWS]
        if not all(finite(delta) and 0 <= delta <= 255 for delta in deltas):
            return verdict("inconclusive", "Missing bounded image observations in the target region.")
        if max(deltas) == 0 or all(base_hashes[v+".png"] == trial_hashes[v+".png"] for v in _FINISH_VIEWS):
            return verdict("inconclusive", "Scoped shader changed but the paired target crops did not.")
        return verdict("eligible_for_review",
                       "Same pinned geometry, protected materials and capture controls. "
                       "Compare both crops for coherent directional reflection, not noise or coarse banding; "
                       "pixel changes and contact do not establish artistic gain.",
                       finish=recipe, bindings=expected_bindings, contact=contact[0],
                       observations=observations["views"],
                       portable_material_parity="not_assessed",
                       rollback="Keep the prior corrected Scene.v1/native stage; discard no originals.")
    except _FinishRejected as exc:
        return verdict("rejected", str(exc))
    except (KeyError, OSError, TypeError, ValueError, IndexError, AttributeError) as exc:
        return verdict("inconclusive", "Missing or invalid finish evidence: " + str(exc)[:230])
