"""Public workflow wiring; planning is not rendering or artistic acceptance."""
from pathlib import Path
from .base import digest, read, require, write


def _input(value, label, *, limit):
    require(value is not None and "://" not in str(value), f"{label} must be a local file")
    path = Path(value).resolve(strict=True)
    require(path.is_file() and 0 < path.stat().st_size <= limit, f"{label} is not a bounded regular file")
    return path


def _artifact(root, child):
    require(isinstance(child, str), "Expected relative artifact path")
    path = Path(child)
    require(not path.is_absolute() and ".." not in path.parts, "Invalid artifact path")
    resolved = (root / path).resolve(strict=True)
    require(resolved.is_relative_to(root.resolve()) and resolved.is_file(), "Artifact outside its stage")
    return resolved


def _check_artifacts(stage, folder):
    refs = stage.get("artifacts", {})
    require(isinstance(refs, dict), "Invalid stage artifacts")
    for value in refs.values():
        _artifact(folder, value)


def _stage(folder, function, *args, **kwargs):
    folder.mkdir()
    result = function(*args, out=folder, **kwargs)
    _check_artifacts(result, folder)
    return result


def execute(args):
    from .adaptive_plan import after_preview, plan
    brief_path = _input(args.brief, "Brief", limit=64 * 1024)
    brief = brief_path.read_text(encoding="utf-8-sig").strip()
    require(bool(brief), "Brief is empty")
    profile = None
    if args.profile is not None:
        profile = read(_input(args.profile, "Profile", limit=64 * 1024))
        require(isinstance(profile, dict), "Profile must be a JSON object")
    clip = _input(args.clip, "Clip", limit=256 * 1024 * 1024) if args.clip else None
    out = Path(args.out)
    require(not (out.exists() or out.is_symlink()), "Choose a new output directory")
    out = out.resolve()
    production_plan = plan(brief, profile=profile, engine=args.engine)
    if args.dry_run:
        return {"command": "adaptive", "dry_run": True, "writes": 0, "plan": production_plan,
                "requested_options": {"apply_scoped": args.apply_scoped,
                                      "evidence_input": "clip" if clip else "preview_if_available"}}

    from .adaptive_craft import build
    from .adaptive_direction import apply_proposal, propose
    from .adaptive_evidence import observe
    from .adaptive_native import build_native
    from .adaptive_runtime import preview

    out.mkdir(parents=True, exist_ok=False)
    manifest_path = out / "manifest.json"
    result = {
        "schema_version": 1,
        "status": "partial",
        "plan": production_plan,
        "scene": None,
        "preview": {"status": "skipped", "reason": "No supported scene was built."},
        "evidence": {"status": "skipped", "reason": "No media evidence was available."},
        "correction": {"status": "none", "proposal": None, "reason": "No measured scene correction."},
        "accepted_state": "unchanged",
        "candidate": {"status": "not_requested"} if not args.apply_scoped else {"status": "pending"},
    }
    write(manifest_path, result)
    built = build(production_plan)
    if built["status"] == "built":
        from .contracts import validate

        scene = built["scene"]
        validate("Scene", scene)
        scene_path = out / "scene.json"
        write(scene_path, scene)
        result["scene"] = {"path": scene_path.name, "sha256": digest(scene_path)}
        result["observations"] = built.get("observations", [])
        write(manifest_path, result)

        preview_dir = out / "preview"
        if args.engine == "blender":
            result["preview"] = _stage(preview_dir, build_native, scene_path)
            result["preview"]["requested_engine"] = "blender"
        else:
            result["preview"] = _stage(preview_dir, preview, scene_path, engine=args.engine)
        preview_folder = preview_dir
        attempted = "blender" if args.engine == "blender" else "three"
        result["plan"] = after_preview(production_plan, {**result["preview"], "attempted_engine": attempted})
        fallback = result["plan"].get("realized_preview", {}).get("fallback") or {}
        if args.engine == "auto" and fallback.get("engine") == "blender":
            native_dir = out / "native"
            native_receipt = _stage(native_dir, build_native, scene_path)
            result["fallback"] = native_receipt
            result["plan"] = after_preview(result["plan"], {**native_receipt, "attempted_engine": "blender"})
            if native_receipt["status"] == "rendered":
                result["three_attempt"] = result["preview"]
                result["preview"] = {**native_receipt, "requested_engine": "auto"}
                preview_folder = native_dir
        result["preview"]["artifact_root"] = preview_folder.name
        if digest(scene_path) != result["scene"]["sha256"]:
            raise ValueError("Preview changed the protected scene input")
        write(manifest_path, result)
        hero = result["preview"].get("artifacts", {}).get("hero")
        if not clip and hero:
            clip = _artifact(preview_folder, hero)
        result["correction"] = propose(production_plan, scene, result["observations"])
        if args.apply_scoped:
            candidate_dir = out / "candidate"
            candidate = _stage(candidate_dir, apply_proposal, scene_path, production_plan, result["observations"])
            result["candidate"] = {**candidate, "artifact_root": candidate_dir.name}
            write(manifest_path, result)
            if candidate["status"] == "candidate":
                corrected_path = _artifact(candidate_dir, candidate["artifacts"]["scene"])
                result["candidate"]["scene_sha256"] = digest(corrected_path)
                if args.engine != "three":
                    baseline = result.get("fallback", result["preview"])
                    if args.engine == "auto" and "fallback" not in result:
                        matched_base_dir = out / "baseline-native"
                        baseline = _stage(matched_base_dir, build_native, scene_path)
                        result["baseline_native"] = baseline
                    if baseline.get("status") == "rendered":
                        candidate_render_dir = out / "candidate-native"
                        result["candidate_native"] = _stage(candidate_render_dir, build_native, corrected_path)
                        require(digest(corrected_path) == result["candidate"]["scene_sha256"],
                                "Candidate preview changed its scene input")
                    else:
                        result["candidate_native"] = {
                            "status": "skipped",
                            "reason": "A matched baseline could not render; no duplicate native attempt.",
                        }
    else:
        result["handoff"] = {"status": built["status"], "observations": built.get("observations", [])}
        if args.apply_scoped:
            result["candidate"] = {"status": "none", "reason": "No supported scene was built."}
    if clip:
        evidence_dir = out / "evidence"
        evidence_dir.mkdir()
        result["evidence"] = observe(clip, profile, evidence_dir)
        _check_artifacts(result["evidence"], evidence_dir)
    if result["scene"]:
        require(digest(out / result["scene"]["path"]) == result["scene"]["sha256"], "Protected scene changed")
    result["status"] = "completed" if result["scene"] else "planning_only"
    if args.apply_scoped and result["scene"]:
        incomplete = []
        if result["preview"]["status"] != "rendered":
            incomplete.append("No requested or permitted fallback preview rendered.")
        candidate_status = result["candidate"]["status"]
        if candidate_status not in {"candidate", "none"}:
            incomplete.append("The scoped correction did not yield a verified sibling scene.")
        if candidate_status == "candidate" and args.engine != "three":
            native_baseline = result.get("baseline_native", result["preview"])
            if (native_baseline.get("observed_backend") != "blender-cycles-cpu" or
                native_baseline.get("status") != "rendered" or
                result.get("candidate_native", {}).get("status") != "rendered"):
                incomplete.append("Matched native baseline and candidate previews are not both verified.")
        if incomplete:
            result["status"] = "partial"
            result["status_details"] = incomplete
    result["manifest"] = "manifest.json"
    write(manifest_path, result)
    return result
