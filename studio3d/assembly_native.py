"""Bounded Blender launcher for validated Assembly.v1 sidecars (no author code)."""
import hashlib
import json
import math
import time
from pathlib import Path

from PIL import Image, ImageStat

from .base import ROOT, Exhausted, Missing, blender, digest, invoke, parse, path, read, require, root_dir, write

# Static trusted readback only; never splice spec strings or paths into Python.
_REOPEN = """import bpy,json
s=bpy.context.scene
c={o.name:{"center_m":list(o.matrix_world.translation),"lens_mm":o.data.lens,
    "forward":list(-o.matrix_world.to_3x3().col[2].normalized())}
    for o in s.objects if o.type=="CAMERA"}
m={o.name:{"data":o.data.name,"vertices":len(o.data.vertices),"faces":len(o.data.polygons)}
    for o in s.objects if o.type=="MESH"}
print("ASSEMBLY_READBACK "+json.dumps({"version":bpy.app.version_string,"unit_system":s.unit_settings.system,
    "scale_length":s.unit_settings.scale_length,"engine":s.render.engine,"cycles_device":s.cycles.device,
    "camera_active":s.camera.name if s.camera else None,"cameras":c,"meshes":m,
    "scene_objects":sorted(o.name for o in s.objects),"scenes":sorted(bpy.data.scenes.keys())},allow_nan=False))
"""


def _verify_reopen(spec, log):
    rows = [line.removeprefix("ASSEMBLY_READBACK ") for line in log.splitlines()
            if line.startswith("ASSEMBLY_READBACK ")]
    require(len(rows) == 1, "Missing independent Blender readback")
    record = json.loads(rows[0])
    require(record["unit_system"] == "METRIC" and abs(record["scale_length"] - 1.0) <= 1e-6,
            "Reopened scale is not metric metres")
    body, insert = (record["meshes"][spec[k]["id"]] for k in ("body", "insert"))
    require(body["data"] != insert["data"] and min(body["faces"], insert["faces"]) > 0,
            "Body and insert are not separate editable meshes")
    require(set(spec["protection"]) <= set(record["scene_objects"]), "Missing protected scene objects")
    cameras = spec["cameras"]
    for role in ("hero", "alternate"):
        name = "camera_" + role
        observed = record["cameras"][name]
        expected = cameras[role + "_m"]
        require(math.dist(observed["center_m"], expected) <= 2e-6
                and math.isclose(observed["lens_mm"], cameras["lens_mm"], abs_tol=0.005),
                "Reopened camera pose or lens disagrees: " + name)
        ray = [a-b for a,b in zip(cameras["aim_m"], expected)]
        norm = math.hypot(*ray)
        require(norm > 0 and math.dist(observed["forward"], [v/norm for v in ray]) <= 2e-5,
                "Reopened camera aim disagrees: " + name)
    return record


def _verify_images(out):
    checked = {}
    for role in ("hero", "alternate"):
        item = path(out, role + ".png")
        require(item.is_file() and item.stat().st_size <= 4_000_000, "Missing bounded capture: " + role)
        with Image.open(item, formats=["PNG"]) as png:
            require(png.size == (256, 192), "Capture must be 256 × 192")
            raster = png.convert("RGB")
            variation = ImageStat.Stat(raster).stddev
            require(max(variation) > 2.0, "Effectively blank capture: " + role)
            checked[role] = {"dimensions_px": list(png.size),
                             "png_sha256": digest(item),
                             "decoded_rgb_sha256": hashlib.sha256(raster.tobytes()).hexdigest(),
                             "decoded_rgb_variation": variation}
    require(checked["hero"]["decoded_rgb_sha256"] != checked["alternate"]["decoded_rgb_sha256"],
            "Duplicate decoded captures")
    return checked


def build_native(spec_path: Path, out: Path, *, render: bool = True) -> dict:
    """Execute one local adapter, reopen one editable source, verify capture files."""
    began = time.perf_counter()
    spec_path, out = root_dir(spec_path), root_dir(out)
    require(type(render) is bool, "render must be a bool")
    require(out.is_dir() and not any(out.iterdir()), "Assembly output must be an existing empty directory")
    require(spec_path.is_file() and spec_path.stat().st_size <= 65536, "Expected bounded local Assembly.v1 JSON")
    default = {"status": "unavailable", "observed_backend": None, "artifacts": {}}
    try:
        from .assembly_plan import validate_spec
    except ImportError:
        return default | {"reason": "Assembly validator is unavailable in this checkout."}
    source = spec_path.read_bytes()
    require(len(source) <= 65536, "Oversized Assembly.v1 JSON")
    spec = validate_spec(parse(source.decode("utf-8-sig")))
    source_sha = hashlib.sha256(source).hexdigest()
    adapter = path(ROOT, "adapters/assembly_native.py")
    if not adapter.is_file():
        return default | {"reason": "Trusted Assembly.v1 Blender adapter is unavailable."}

    validated = out / "assembly-spec.json"
    write(validated, spec)
    mode = "render" if render else "mesh"
    prefix = [blender(), "-b", "--factory-startup", "--disable-autoexec", "-t", "3"]
    args = [*prefix, "--python-exit-code", "1", "--python", adapter, "--", validated, out, mode]
    artifacts = {"spec": validated.name}
    record = {"schema_version": 1, "mode": mode, "input_sha256": source_sha,
              "spec_sha256": digest(validated), "adapter_sha256": digest(adapter),
              "steps_s": {}, "observed_backend": None}
    result = default | {"artifacts": artifacts}
    step = "build"
    try:
        tick = time.perf_counter()
        log = invoke(args, 85 if render else 44)
        record["steps_s"]["build"] = time.perf_counter() - tick
        (out / "build.log").write_text(log, encoding="utf-8")
        blend, measurement = path(out,"assembly.blend"),path(out,"measurements.json")
        require(blend.is_file() and blend.stat().st_size > 0, "Adapter did not write an editable source")
        require(measurement.is_file() and isinstance(read(measurement),dict), "Adapter did not write measurements")
        step = "reopen"
        tick = time.perf_counter()
        log = invoke([*prefix,blend,"--python-exit-code","1","--python-expr",_REOPEN], 22)
        (out / "reopen.log").write_text(log, encoding="utf-8")
        record["reopen"] = _verify_reopen(spec, log)
        record["steps_s"]["reopen"] = time.perf_counter() - tick
        require(digest(spec_path) == source_sha and digest(validated) == record["spec_sha256"],
                "Assembly spec changed during native execution")
        record["source_sha256"] = digest(blend)
        artifacts.update(source=blend.name, measurements=measurement.name)
        if render:
            step = "captures"
            record["images"] = _verify_images(out)
            for name in record["images"]:
                artifacts[name] = name + ".png"
            saved = record["reopen"]
            backend = ("blender-cycles-cpu" if saved["engine"] == "CYCLES" and saved["cycles_device"] == "CPU"
                       else "blender-render-device-unverified")
            result.update(status="rendered", observed_backend=backend,
                          reason="Two matched-config native views passed image readback; editable source reopened.")
            record["observed_backend"] = backend
        else:
            result.update(status="built", reason="Editable source reopened; mesh-only, no rendered imagery requested.")
    except (Missing, Exhausted, RuntimeError, OSError, ValueError, KeyError, TypeError) as exc:
        msg = str(exc)
        (out / "launcher-error.log").write_text(msg[:2400], encoding="utf-8")
        state = "partial" if "source" in artifacts else ("unavailable" if isinstance(exc,Missing) else "failed")
        result.update(status=state, reason=f"Assembly {step} did not complete its proof; see stage log.")
        record.update(failed_step=step, failure_type=type(exc).__name__)
    record.update(elapsed_s=time.perf_counter()-began, source_reopened="reopen" in record,
                  status=result["status"], hashes={k:digest(out/v) for k,v in artifacts.items()})
    write(out / "receipt.json", record)
    artifacts["receipt"] = "receipt.json"
    return result
