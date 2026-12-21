"""Optional public Assembly.v1 lab command. Never promotes or edits existing sources."""
import hashlib
from pathlib import Path

from .base import digest, parse, path, read, require, root_dir, write
from .assembly_plan import plan, validate_spec


def _source(raw):
    require("://" not in str(raw), "Assembly input must be a local regular file")
    resolved = root_dir(raw)
    require(resolved.is_file() and resolved.stat().st_size <= 65536, "Expected a bounded local input file")
    data = resolved.read_bytes()
    require(0 < len(data) <= 65536, "Assembly input is empty or too large")
    return resolved, hashlib.sha256(data).hexdigest(), data.decode("utf-8-sig")


def execute(args):
    src, checksum, data = _source(args.brief if args.brief is not None else args.spec)
    out = root_dir(args.out)
    require(not out.exists(), "Choose a new assembly output directory")
    spec_case = args.spec is not None
    planned = ({"status": "supported", "spec": validate_spec(parse(data)),
                "reason": "Explicit locally supplied and validated metric assembly."}
               if spec_case else plan(data))
    supported = planned["status"] == "supported"
    result = {"schema_version": 1, "command": "assembly", "dry_run": bool(args.dry_run),
              "status": "planned" if supported else "planning_only", "plan": planned,
              "input": {"kind": "spec" if spec_case else "brief", "sha256": checksum},
              "mesh_only": bool(args.mesh_only), "accepted_state": "unchanged",
              "visual_review": "pending"}
    if args.dry_run:
        return result | {"writes": 0}
    out.mkdir(parents=True, exist_ok=False)
    manifest = out / "manifest.json"
    result["manifest"] = manifest.name
    write(manifest, result)
    if not supported:
        return result

    from .assembly_evidence import inspect_mesh
    from .assembly_native import build_native
    stage = out / "native"
    stage.mkdir()
    spec = planned["spec"]
    normalized = out / "assembly-spec.json"
    write(normalized, spec)
    native = build_native(normalized, stage, render=not args.mesh_only)
    result["native"] = native | {"artifact_root": stage.name}
    result["status"] = "partial"
    write(manifest, result)

    artifacts = {}
    for role, name in native.get("artifacts", {}).items():
        member = path(stage, name)
        require(member.is_file(), f"Missing assembly artifact: {role}")
        artifacts[role] = member
    if "receipt" in artifacts and "measurements" in artifacts:
        receipt = read(artifacts["receipt"])
        recorded = receipt.get("hashes", {})
        require(set(recorded) == set(artifacts) - {"receipt"} and
                all(digest(artifacts[role]) == h for role, h in recorded.items()),
                "Assembly stage artifact digest failed")
        require(receipt.get("input_sha256") == digest(normalized), "Native receipt not bound to this spec")
        evidence = inspect_mesh(spec, read(artifacts["measurements"]) | {"runtime_receipt": receipt})
        result["verification"] = evidence
        if native["status"] == "rendered" and evidence["status"] == "pass":
            result["status"] = "geometry_verified"
        elif evidence["status"] == "failed":
            result["status"] = "blocked"
        elif args.mesh_only and native["status"] == "built":
            result["status"] = "editable_unrendered"
    require(digest(src) == checksum, "Original assembly input changed while building")
    write(manifest, result)
    return result
