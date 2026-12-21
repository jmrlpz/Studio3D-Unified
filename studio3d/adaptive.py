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


def execute(args):
    from .adaptive_plan import plan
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
        return {"command": "adaptive", "dry_run": True, "writes": 0, "plan": production_plan}

    from .adaptive_craft import build
    from .adaptive_direction import propose
    from .adaptive_evidence import observe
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
        preview_dir.mkdir()
        result["preview"] = preview(scene_path, preview_dir, engine=args.engine)
        _check_artifacts(result["preview"], preview_dir)
        if digest(scene_path) != result["scene"]["sha256"]:
            raise ValueError("Preview changed the protected scene input")
        write(manifest_path, result)
        hero = result["preview"].get("artifacts", {}).get("hero")
        if not clip and hero:
            clip = _artifact(preview_dir, hero)
        result["correction"] = propose(production_plan, scene, result["observations"])
    else:
        result["handoff"] = {"status": built["status"], "observations": built.get("observations", [])}
    if clip:
        evidence_dir = out / "evidence"
        evidence_dir.mkdir()
        result["evidence"] = observe(clip, profile, evidence_dir)
        _check_artifacts(result["evidence"], evidence_dir)
    if result["scene"]:
        require(digest(out / result["scene"]["path"]) == result["scene"]["sha256"], "Protected scene changed")
    result["status"] = "completed" if result["scene"] else "planning_only"
    result["manifest"] = "manifest.json"
    write(manifest_path, result)
    return result
