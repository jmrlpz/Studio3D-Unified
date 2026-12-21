"""Bounded Blender launcher for validated Assembly.v1 sidecars (no author code)."""
import hashlib
import json
import math
import time
from pathlib import Path

from PIL import Image, ImageStat

from .base import ROOT, Exhausted, Missing, blender, digest, invoke, parse, path, read, require, root_dir, write

# Static trusted readback only; never splice spec strings or paths into Python.
_REOPEN = """import bmesh,bpy,hashlib,json,struct
s=bpy.context.scene
bpy.context.view_layer.update()
deps=bpy.context.evaluated_depsgraph_get()
matrix=lambda o:[list(r) for r in o.matrix_world]
c={o.name:{"center_m":list(o.matrix_world.translation),"lens_mm":o.data.lens,
    "forward":list(-o.matrix_world.to_3x3().col[2].normalized()),"matrix_world":matrix(o),
    "sensor_mm":[o.data.sensor_width,o.data.sensor_height],"sensor_fit":o.data.sensor_fit,
    "shift":[o.data.shift_x,o.data.shift_y],"projection":o.data.type,
    "clip_m":[o.data.clip_start,o.data.clip_end]}
    for o in s.objects if o.type=="CAMERA"}
def material_readback(m):
    node=next((n for n in m.node_tree.nodes if n.type=="BSDF_PRINCIPLED"),None) if m.use_nodes and m.node_tree else None
    keys=("Roughness","IOR","Coat Weight","Coat Roughness","Metallic","Subsurface Weight","Subsurface Scale")
    return {"id":m.name,"base_color":list(node.inputs["Base Color"].default_value) if node else list(m.diffuse_color),
            "principled_values":{k:node.inputs[k].default_value for k in keys if node and k in node.inputs}}
def evaluated(o):
    e=o.evaluated_get(deps)
    mm=e.to_mesh()
    if mm is None:
        raise ValueError("No evaluated assembly mesh")
    try:
        n=len(mm.vertices)
        if n==0 or n>100000 or len(mm.polygons)>200000:
            raise ValueError("Evaluated assembly mesh outside readback limits")
        data=hashlib.sha256()
        data.update(b"assembly-evaluated-world-v1")
        data.update(struct.pack("<III",n,len(mm.edges),len(mm.polygons)))
        coords=[e.matrix_world@x.co for x in mm.vertices]
        for v in coords:
            data.update(struct.pack("<3d",*v))
        parent=list(range(n))
        def root(i):
            while parent[i]!=i:
                parent[i]=parent[parent[i]]
                i=parent[i]
            return i
        for edge in mm.edges:
            i,j=edge.vertices
            data.update(struct.pack("<II",i,j))
            a,b=root(i),root(j)
            if a!=b: parent[a]=b
        for face in mm.polygons:
            ids=tuple(face.vertices)
            data.update(struct.pack("<I"+"I"*len(ids),len(ids),*ids))
        bm=bmesh.new()
        try:
            bm.from_mesh(mm)
            return {"evaluated_geometry_sha256":data.hexdigest(),
                    "evaluated_connected_components":len({root(k) for k in range(n)}),
                    "evaluated_nonmanifold_edges":sum(not v.is_manifold for v in bm.edges),
                    "evaluated_open_edges":sum(v.is_boundary for v in bm.edges),
                    "evaluated_degenerate_faces":sum(v.calc_area()<1e-13 for v in bm.faces),
                    "evaluated_bounds_m":[[q(v[j] for v in coords) for j in range(3)] for q in (min,max)]}
        finally:
            bm.free()
    finally:
        e.to_mesh_clear()
def modifier_readback(o):
    return [{"name":m.name,"type":m.type,"operation":getattr(m,"operation",None),
             "solver":getattr(m,"solver",None),"operand":m.object.name if getattr(m,"object",None) else None,
             "show_render":m.show_render,"show_viewport":m.show_viewport} for m in o.modifiers]
m={o.name:{"data":o.data.name,"vertices":len(o.data.vertices),"faces":len(o.data.polygons),
    "modifiers":modifier_readback(o),
    "hide_render":o.hide_render,"hide_viewport":o.hide_viewport,"hidden_in_layer":o.hide_get(),
    "materials":[material_readback(x) for x in o.data.materials if x],"matrix_world":matrix(o),
    **(evaluated(o) if not (o.hide_render or o.hide_viewport or o.hide_get()) else {})}
    for o in s.objects if o.type=="MESH"}
l={o.name:{"matrix_world":matrix(o),"type":o.data.type,"energy":o.data.energy,"color":list(o.data.color),
    "shape":getattr(o.data,"shape",None),"size":getattr(o.data,"size",None),"size_y":getattr(o.data,"size_y",None)}
    for o in s.objects if o.type=="LIGHT"}
r=s.render
world=s.world.node_tree.nodes.get("Background") if s.world and s.world.use_nodes else None
ambient={"color":list(world.inputs["Color"].default_value),"strength":world.inputs["Strength"].default_value} if world else None
controls={"dimensions_px":[r.resolution_x,r.resolution_y],"percentage":r.resolution_percentage,
    "samples":s.cycles.samples,"seed":s.cycles.seed,"denoise":s.cycles.use_denoising,
    "adaptive_sampling":s.cycles.use_adaptive_sampling,"view_transform":s.view_settings.view_transform,
    "exposure_ev":s.view_settings.exposure,"threads":r.threads,"threads_mode":r.threads_mode,
    "gamma":s.view_settings.gamma,"film_transparent":r.film_transparent,"frame":s.frame_current}
print("ASSEMBLY_READBACK "+json.dumps({"version":bpy.app.version_string,"unit_system":s.unit_settings.system,
    "scale_length":s.unit_settings.scale_length,"engine":r.engine,"cycles_device":s.cycles.device,
    "camera_active":s.camera.name if s.camera else None,"cameras":c,"meshes":m,"lights":l,
    "render_controls":controls,"ambient":ambient,"scene_objects":sorted(o.name for o in s.objects),
    "saved_state":s.get("studio3d_assembly_saved_state"),"saved_insert_id":s.get("studio3d_assembly_insert_id"),
    "scenes":sorted(bpy.data.scenes.keys())},allow_nan=False))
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
    require(all(insert[k] is False for k in ("hide_render","hide_viewport","hidden_in_layer")),
            "Reopened scoop is not visible and seated in the source")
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


def _verify_images(out, include_empty=False):
    capture_files = {"hero":"hero.png", "alternate":"alternate.png"}
    if include_empty:
        capture_files["alternate_empty"] = "alternate-empty.png"
    checked = {}
    for role, filename in capture_files.items():
        item = path(out, filename)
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
    require(len({row["decoded_rgb_sha256"] for row in checked.values()}) == len(checked),
            "Duplicate decoded captures")
    return checked


def _bind_access_observation(measurement, policy, canonical_sha256):
    """Bind native samples to the frozen policy; leave trajectory grading to evidence."""
    report = measurement.get("access")
    require(isinstance(report,dict) and report.get("schema_version") == 1
            and report.get("plan_sha256") == policy["policy_sha256"]
            and report.get("policy_id") == policy["policy_id"]
            and report.get("source_sha256") == canonical_sha256,
            "Native access observation did not match the locked policy and source")
    state = report.get("status")
    samples = report.get("samples")
    require(state in ("pass","blocked") and isinstance(samples,list)
            and 0 < len(samples) <= len(policy["samples"]),
            "Native access observation has invalid status or sample count")
    first = report.get("first_block")
    require((state == "blocked" and isinstance(first,dict)) or
            (state == "pass" and first is None and len(samples) == len(policy["samples"])),
            "Native access observation lacks its obstruction or complete-clear witness")
    return {"status":state, "policy_id":policy["policy_id"],"policy_sha256":policy["policy_sha256"],
            "samples_observed":len(samples), "first_block":first,
            "relief_decision":report.get("relief_decision")}


def build_native(spec_path: Path, out: Path, *, render: bool = True,
                 experiment: str = "control", include_empty: bool = False) -> dict:
    """Execute one local adapter, reopen one editable source, verify capture files."""
    began = time.perf_counter()
    spec_path, out = root_dir(spec_path), root_dir(out)
    require(type(render) is bool and type(include_empty) is bool, "Render flags must be bools")
    require(experiment in ("control","porcelain_readability","scoop_pinchtab","scoop_access_probe"),
            "Unsupported assembly experiment")
    require(experiment != "scoop_access_probe" or not render, "Access probe must run mesh-only")
    require(render or not include_empty, "Empty state capture needs render mode")
    require(out.is_dir() and not any(out.iterdir()), "Assembly output must be an existing empty directory")
    require(spec_path.is_file() and spec_path.stat().st_size <= 65536, "Expected bounded local Assembly.v1 JSON")
    default = {"status": "unavailable", "observed_backend": None, "artifacts": {},
               "experiment":experiment, "include_empty":include_empty}
    try:
        from .assembly_plan import validate_spec
    except ImportError:
        return default | {"reason": "Assembly validator is unavailable in this checkout."}
    source = spec_path.read_bytes()
    require(len(source) <= 65536, "Oversized Assembly.v1 JSON")
    spec = validate_spec(parse(source.decode("utf-8-sig")))
    feature_eligibility = None
    access_policy = None
    if experiment in ("scoop_pinchtab","scoop_access_probe"):
        try:
            from .assembly_plan import validate_insert_feature
        except ImportError:
            return default | {"reason": "Experimental scoop validator is unavailable in this checkout."}
        feature_eligibility = validate_insert_feature(spec, "scoop_pinchtab", target_id=spec["insert"]["id"])
    if experiment == "scoop_access_probe":
        try:
            from .assembly_access import plan_access
        except ImportError:
            return default | {"reason": "Fixed scoop access planner is unavailable in this checkout."}
        access_policy = plan_access(spec)
    source_sha = hashlib.sha256(source).hexdigest()
    adapter = path(ROOT, "adapters/assembly_native.py")
    if not adapter.is_file():
        return default | {"reason": "Trusted Assembly.v1 Blender adapter is unavailable."}

    validated = out / "assembly-spec.json"
    write(validated, spec)
    mode = "render" if render else "mesh"
    prefix = [blender(), "-b", "--factory-startup", "--disable-autoexec", "-t", "3"]
    tokens = [] if experiment == "control" and not include_empty else [
        experiment, "seated_and_empty" if include_empty else "seated"]
    args = [*prefix, "--python-exit-code", "1", "--python", adapter, "--", validated, out, mode, *tokens]
    artifacts = {"spec": validated.name}
    sources = {"adapter_sha256":adapter, "look_sha256":path(ROOT,"adapters/assembly_look.py"),
               "geometry_sha256":path(ROOT,"studio3d/assembly_geometry.py")}
    if access_policy is not None:
        sources.update(access_adapter_sha256=path(ROOT,"adapters/assembly_access_probe.py"),
                       access_plan_module_sha256=path(ROOT,"studio3d/assembly_access.py"))
    fingerprints = {key:digest(p) if p.is_file() else None for key,p in sources.items()}
    record = {"schema_version": 1, "mode": mode, "input_sha256": source_sha,
              "experiment":experiment, "include_empty":include_empty,
              "feature_eligibility":feature_eligibility,
              **({"access_policy_id":access_policy["policy_id"],
                  "access_policy_sha256":access_policy["policy_sha256"]} if access_policy is not None else {}),
              "spec_sha256": digest(validated), **fingerprints, "steps_s": {}, "observed_backend": None}
    result = default | {"artifacts": artifacts}
    step = "build"
    try:
        tick = time.perf_counter()
        log = invoke(args, 100 if include_empty else 85 if render else 44)
        record["steps_s"]["build"] = time.perf_counter() - tick
        (out / "build.log").write_text(log, encoding="utf-8")
        blend, measurement = path(out,"assembly.blend"),path(out,"measurements.json")
        require(blend.is_file() and blend.stat().st_size > 0, "Adapter did not write an editable source")
        require(measurement.is_file(), "Adapter did not write measurements")
        measurement_doc = read(measurement)
        require(isinstance(measurement_doc,dict), "Measurements must be an object")
        step = "reopen"
        tick = time.perf_counter()
        log = invoke([*prefix,blend,"--python-exit-code","1","--python-expr",_REOPEN], 22)
        (out / "reopen.log").write_text(log, encoding="utf-8")
        record["reopen"] = _verify_reopen(spec, log)
        record["steps_s"]["reopen"] = time.perf_counter() - tick
        require(digest(spec_path) == source_sha and digest(validated) == record["spec_sha256"],
                "Assembly spec changed during native execution")
        require(all((digest(p) if p.is_file() else None) == fingerprints[key] for key,p in sources.items()),
                "Trusted assembly code changed during native execution")
        record["source_sha256"] = digest(blend)
        artifacts.update(source=blend.name, measurements=measurement.name)
        if experiment in ("scoop_pinchtab","scoop_access_probe"):
            step = "experimental scoop topology"
            reopened = record["reopen"]
            witness = reopened["meshes"][spec["insert"]["id"]]
            require(measurement_doc.get("experiment") == experiment
                    and isinstance(measurement_doc.get("insert",{}).get("feature"),dict),
                    "Adapter did not bind the experimental scoop feature")
            require(reopened["saved_state"] == "seated" and reopened["saved_insert_id"] == spec["insert"]["id"],
                    "Experimental source did not reopen as the seated state")
            require(witness["evaluated_connected_components"] == 1
                    and all(witness[k] == 0 for k in ("evaluated_open_edges",
                            "evaluated_nonmanifold_edges","evaluated_degenerate_faces")),
                    "Experimental scoop is not one closed evaluated mesh")
        if access_policy is not None:
            step = "bind sampled access proof"
            access = _bind_access_observation(measurement_doc, access_policy, record["spec_sha256"])
            record["access"] = result["access"] = access
        if render:
            step = "captures"
            saved = record["reopen"]
            controls = saved["render_controls"]
            require(saved["engine"] == "CYCLES" and saved["cycles_device"] == "CPU"
                    and controls["dimensions_px"] == [256,192] and controls["percentage"] == 100
                    and 1 <= controls["samples"] <= 64 and 1 <= controls["threads"] <= 3,
                    "Reopened renderer is outside native CPU capture limits")
            if include_empty:
                require(measurement_doc.get("views",{}).get("alternate_empty") == "alternate-empty.png",
                        "Adapter did not bind the empty capture")
            record["images"] = _verify_images(out, include_empty)
            for name in record["images"]:
                artifacts[name] = name.replace("_","-") + ".png"
            result.update(status="rendered", observed_backend="blender-cycles-cpu",
                          reason="Native captures passed image readback; editable seated source reopened.")
            record["observed_backend"] = result["observed_backend"]
        else:
            detail = ("Editable source reopened; mesh-only, no rendered imagery requested."
                      if access_policy is None else
                      ("Editable source reopened; locked sampled approach was blocked. No imagery rendered."
                       if result["access"]["status"] == "blocked" else
                       "Editable source reopened; locked approach cleared sampled poses. No imagery rendered."))
            result.update(status="built", reason=detail)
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
