"""Opt-in preview adapter. CPU diagnostics are never reported as rendered frames."""
import base64
import io
import itertools
import math
import os
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw

from .base import ROOT, atomic, encode, parse, require, root_dir, stamp, write
from .workshop import prepare


def _local_env():
    blocked = ("TOKEN", "SECRET", "PASSWORD", "_KEY", "NODE_OPTIONS", "NODE_PATH")
    return {k: v for k, v in os.environ.items() if not any(term in k.upper() for term in blocked)}


def _probe(doc):
    node = shutil.which("node")
    if node is None:
        return {"failure": "Node not available"}
    try:
        run = subprocess.run(
            [node, str(ROOT / "web" / "adaptive-probe.mjs")], input=encode(doc),
            capture_output=True, cwd=ROOT, env=_local_env(), timeout=12, encoding="utf-8",
            errors="replace", check=False, shell=False,
        )
        if run.returncode:
            return {"failure": "Local Three scene adapter failed; check pinned npm dependencies."}
        if len(run.stdout) > 2_000_000:
            return {"failure": "Oversized local Three evidence"}
        return parse(run.stdout)
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return {"failure": "Local Three probe could not complete within its execution contract."}


def _box_points(row):
    """Source coordinates, Blender's XYZ Euler (rotation X, then Y, then Z)."""
    angles = [(math.sin(a), math.cos(a)) for a in map(math.radians, row["rotation_deg"])]
    for signs in itertools.product((-0.5, 0.5), repeat=3):
        x, y, z = [side * size for side, size in zip(signs, row["size_m"])]
        (sx, cx), (sy, cy), (sz, cz) = angles
        y, z = cx * y - sx * z, sx * y + cx * z
        x, z = cy * x + sy * z, -sy * x + cy * z
        x, y = cz * x - sz * y, sz * x + cz * y
        yield [c + d for c, d in zip(row["center_m"], (x, y, z))]


def _schematic(doc, out):
    image = Image.new("RGB", (512, 256), "#151b24")
    draw = ImageDraw.Draw(image)
    draw.text((14, 10), "CPU SCHEMATIC | BOX EXTENTS | NOT A RENDER", fill="#e7edf5")
    boxes = [(row["id"], list(_box_points(row))) for row in doc["objects"]]
    all_points = [p for _, points in boxes for p in points]
    for pad, v, label in ((12, 2, "Front: X / Z"), (263, 1, "Plan: X / Y")):
        w, h = 236, 170
        draw.text((pad, 34), label, fill="#b8c9dc")
        draw.rectangle((pad, 55, pad + w, 55 + h), outline="#566477")
        u0, u1 = min(p[0] for p in all_points), max(p[0] for p in all_points)
        v0, v1 = min(p[v] for p in all_points), max(p[v] for p in all_points)
        scale = min((w - 30) / max(u1 - u0, 1e-12), (h - 30) / max(v1 - v0, 1e-12))
        def project(p):
            return (pad + w / 2 + (p[0] - (u0 + u1) / 2) * scale,
                    55 + h / 2 - (p[v] - (v0 + v1) / 2) * scale)
        for name, vertices in boxes:
            xy = [project(p) for p in vertices]
            tint = "#8fb1d6" if name in doc["protect"] else "#efc27a"
            for i in range(8):
                for bit in (1, 2, 4):
                    if not (i & bit):
                        draw.line((xy[i], xy[i | bit]), fill=tint, width=1)
    draw.text((14, 233), "Protected in blue | Editable in amber | Bevel/light/material not pictured", fill="#b8c9dc")
    data = io.BytesIO()
    image.save(data, format="PNG")
    atomic(out / "schematic.png", data.getvalue())


def _frames(browser):
    """Both views need renderer readback and independent PNG sanity checks."""
    result = {}
    for view in ("hero", "alternate"):
        row = browser["frames"][view]
        if row["sampled_colors_lower_bound"] < 4 or not row["png"].startswith("data:image/png;base64,"):
            raise ValueError("Insufficient renderer readback")
        buffer = base64.b64decode(row["png"].split(",", 1)[1], validate=True)
        with Image.open(io.BytesIO(buffer), formats=["PNG"]) as image:
            if image.size != (256, 192):
                raise ValueError("Mismatched preview image dimensions")
            image.verify()
        with Image.open(io.BytesIO(buffer), formats=["PNG"]) as image:
            if image.convert("RGB").getcolors(maxcolors=3) is not None:
                raise ValueError("Blank preview image")
        result[view] = buffer
    return result


def preview(scene_path: Path, out: Path, engine: str = "auto") -> dict:
    require(engine in ("auto", "three", "blender"), "Unknown preview engine")
    out = root_dir(out)
    require(out.is_dir() and not any(out.iterdir()), "Preview output must be an existing empty directory")
    result = {"status": "unavailable", "requested_engine": engine, "observed_backend": None, "artifacts": {}}
    if engine == "blender":
        return result | {"reason": "Adaptive Blender preview not exercised; use native compose on the saved Scene.v1. No engine substitution."}
    doc = prepare(scene_path)
    unsupported = sorted({row["shape"] for row in doc["objects"]} - {"box"})
    if unsupported:
        return result | {"reason": "This preview supports only box scenes; use native compose for " + ", ".join(unsupported)}
    probe = _probe(doc)
    browser = probe.get("browser")
    proof = {"schema_version": 1, "scene_value_sha256": stamp(doc), "requested_engine": engine,
             "graph": probe.get("graph"), "browser": None, "reason": probe.get("failure")}
    if browser:
        try:
            frames = _frames(browser)
        except (ValueError, KeyError, OSError, TypeError) as error:
            proof["reason"] = "Invalid browser readback: " + str(error)
        else:
            for view, data in frames.items():
                atomic(out / (view + ".png"), data)
            proof["browser"] = {key: browser[key] for key in ("adapter", "software", "browser_version", "origin")}
            proof["browser"]["readback"] = {name: row["sampled_colors_lower_bound"] for name, row in browser["frames"].items()}
            write(out / "receipt.json", proof)
            device = "software adapter" if browser["software"] else "device acceleration not verified"
            return result | {"status": "rendered", "observed_backend": "three-webgl2",
                             "artifacts": {"hero": "hero.png", "alternate": "alternate.png", "receipt": "receipt.json"},
                             "reason": "Both Three.js WebGL2 views passed framebuffer readback (" + device +
                                       "); diagnostic light rig. WebGPU, live deployment and artistic fidelity not verified."}
    _schematic(doc, out)
    write(out / "receipt.json", proof)
    detail = "A Three.js scene graph was constructed, but no browser frame was verified." if proof["graph"] else "No Three.js frame or scene graph was verified."
    return result | {"status": "diagnostic", "artifacts": {"schematic": "schematic.png", "receipt": "receipt.json"},
                     "reason": detail + " CPU schematic only. " + (proof["reason"] or "Browser not exercised")}


def compare_glb_replacement(baseline_glb: Path, candidate_glb: Path, out: Path) -> dict:
    """Bounded named-object graph swap; no renderer, write-back, or acceptance."""
    out = root_dir(out)
    require(out.is_dir() and not any(out.iterdir()), "Replacement output must be an existing empty directory")
    baseline_glb, candidate_glb = root_dir(baseline_glb), root_dir(candidate_glb)
    require(baseline_glb.is_file() and candidate_glb.is_file(), "Expected two local GLB files")
    node = shutil.which("node")
    result = {"status": "unavailable", "reason": "Local Three.js GLB comparator unavailable"}
    if node:
        try:
            run = subprocess.run(
                [node, str(ROOT / "web" / "adaptive-glb.mjs"), str(baseline_glb), str(candidate_glb)],
                stdin=subprocess.DEVNULL, capture_output=True, cwd=ROOT, env=_local_env(),
                timeout=25, encoding="utf-8", errors="replace", check=False, shell=False,
            )
            if not run.returncode and len(run.stdout) <= 100_000:
                result = parse(run.stdout)
        except (OSError, subprocess.TimeoutExpired, ValueError):
            pass
    write(out / "receipt.json", result)
    return result | {"artifacts": {"receipt": "receipt.json"}}
