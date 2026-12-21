# SPDX-License-Identifier: GPL-3.0-or-later
"""Author UV-space material maps from explicitly placed metric contact zones.

The chart is planar, with +u right and +v up. This is not a UV unwrapping,
material inference or simulated wear system. Source specifications stay editable.
"""
import json
import math
import os
from pathlib import Path
from tempfile import TemporaryDirectory


def _number(x, lo, hi):
    if type(x) not in (int, float) or not lo <= x <= hi:
        raise ValueError(f"Expected number in [{lo}, {hi}]")
    return float(x)


def _pair(x, lo, hi):
    if not isinstance(x, list) or len(x) != 2:
        raise ValueError("Expected a pair")
    return [_number(y, lo, hi) for y in x]


def _keys(obj, required, optional=()):
    if not isinstance(obj, dict) or set(required) - obj.keys() or obj.keys() - set(required) - set(optional):
        raise ValueError(f"Expected fields {', '.join(required)}; optional: {', '.join(optional)}")


def _material(m, *, zone=False):
    _keys(m, ("base_color_srgb", "roughness", "metalness"),
          ("relief_mm",) if zone else ())
    rgb = m["base_color_srgb"]
    if not isinstance(rgb, list) or len(rgb) != 3:
        raise ValueError("base_color_srgb requires three values")
    return ([_number(x, 0, 1) for x in rgb], _number(m["roughness"], 0, 1),
            _number(m["metalness"], 0, 1), _number(m.get("relief_mm", 0), -2, 2))


def compile_surface(spec):
    _keys(spec, ("schema", "size_m", "resolution", "seed", "base", "zones"))
    if spec["schema"] != "studio3d.surface-chart.v1":
        raise ValueError("Expected studio3d.surface-chart.v1")
    size = _pair(spec["size_m"], .005, 100)
    res = spec["resolution"]
    if type(res) is not int or not 64 <= res <= 2048:
        raise ValueError("Resolution must be an integer in 64..2048")
    seed = spec["seed"]
    if type(seed) is not int or not 0 <= seed < 2**32:
        raise ValueError("Seed must be an unsigned 32-bit integer")
    base = _material(spec["base"])
    if not isinstance(spec["zones"], list) or not 1 <= len(spec["zones"]) <= 24:
        raise ValueError("Supply 1..24 ordered zones")
    rows = []
    for z in spec["zones"]:
        _keys(z, ("cause", "center_m", "radii_m", "angle_deg", "feather",
                  "breakup", "material"))
        cause = z["cause"]
        if not isinstance(cause, str) or not 1 <= len(cause.strip()) <= 100:
            raise ValueError("Describe the source of each finish change")
        center = _pair(z["center_m"], -100, 200)
        radii = _pair(z["radii_m"], .0005, 100)
        angle = math.radians(_number(z["angle_deg"], -360, 360))
        feather = _number(z["feather"], .05, 1)
        breakup = _number(z["breakup"], 0, .65)
        mat = _material(z["material"], zone=True)
        # Check only sampling adequacy; off-chart ellipses are intentional at edges.
        if min(radii) * res / max(size) < 2:
            raise ValueError("A zone radius spans fewer than two conservative texels")
        rows.append((center, radii, angle, feather, breakup, mat))
    return size, res, seed, base, rows


def rasterize(spec):
    import numpy as np
    (w, h), res, seed, base, zones = compile_surface(spec)
    x = ((np.arange(res, dtype=np.float32)+.5)*w/res)[None, :]
    y = (h-(np.arange(res, dtype=np.float32)+.5)*h/res)[:, None]
    def lin(c):
        c = np.array(c, dtype=np.float32)
        return np.where(c <= .04045, c/12.92, ((c+.055)/1.055)**2.4)
    color = np.broadcast_to(lin(base[0]), (res, res, 3)).copy()
    rough = np.full((res, res), base[1], dtype=np.float32)
    metal = np.full_like(rough, base[2])
    height = np.zeros_like(rough)
    rng = np.random.default_rng(seed)
    counts = []
    for (cx, cy), (rx, ry), angle, fade, breakup, mat in zones:
        c, s = math.cos(angle), math.sin(angle)
        u = ((x-cx)*c+(y-cy)*s)/rx
        v = (-(x-cx)*s+(y-cy)*c)/ry
        distance = np.sqrt(u*u+v*v)
        t = np.clip((1-distance)/fade, 0, 1)
        t *= t*(3-2*t)
        if breakup:
            # Unique low/mid-scale breakup, in each zone's own metric axes.
            # No wrapping and no unmotivated effect outside the painted ellipse.
            a = rng.random((21, 13), dtype=np.float32)
            coords_u = np.clip((u+1)*6, 0, 12)
            coords_v = np.clip((v+1)*10, 0, 20)
            iu, iv = coords_u.astype(np.intp), coords_v.astype(np.intp)
            fu = coords_u-iu.astype(np.float32)
            fv = coords_v-iv.astype(np.float32)
            field = ((1-fv)*((1-fu)*a[iv,iu]+fu*a[iv,np.minimum(iu+1,12)])+
                     fv*((1-fu)*a[np.minimum(iv+1,20),iu]+fu*a[np.minimum(iv+1,20),np.minimum(iu+1,12)]))
            t *= (1-breakup)+breakup*field
        counts.append(int(np.count_nonzero(t)))
        target = lin(mat[0])
        color += t[..., None]*(target-color)
        rough += t*(mat[1]-rough)
        metal += t*(mat[2]-metal)
        height += t*(mat[3]*.001)
    srgb = np.where(color <= .0031308, color*12.92, 1.055*color**(1/2.4)-.055)
    gy, gx = np.gradient(height, -h/res, w/res)
    normal = np.stack((-gx,-gy,np.ones_like(gx)), axis=-1)
    normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
    rgb8 = lambda x: np.rint(np.clip(x, 0, 1)*255).astype(np.uint8)
    return {"basecolor-srgb.png": rgb8(srgb),
            "orm-linear.png": rgb8(np.stack((np.ones_like(rough),rough,metal),axis=-1)),
            "normal-opengl.png": rgb8(.5+.5*normal)}, counts


def run(request, output, *, dry_run=False):
    from .local_path import local_path as _local
    request, output = _local(request), _local(output)
    if request.suffix.lower() != ".json" or request.stat().st_size > 131072:
        raise ValueError("Use a JSON specification at most 128 KiB")
    spec = json.loads(request.read_text(encoding="utf-8"))
    compile_surface(spec)
    if output.exists() or not output.parent.is_dir():
        raise ValueError("Output must be a new local directory with an existing parent")
    names = ["basecolor-srgb.png", "orm-linear.png", "normal-opengl.png"]
    record = {"status":"planned" if dry_run else "built", "files":names,
              "chart_size_m": spec["size_m"], "orientation":"image top = +V",
              "color_space": ["sRGB","linear","linear; +Y up"],
              "limitations":["Explicit non-overlapping planar UV charts only; no asset or weather inference.",
                             "Packed ORM red is neutral, not computed ambient occlusion."]}
    if dry_run:
        return record
    from PIL import Image
    maps, pixels = rasterize(spec)
    record["affected_pixels_by_zone"] = [dict(cause=z["cause"], pixels=n)
                                         for z,n in zip(spec["zones"],pixels)]
    with TemporaryDirectory(prefix=".studio3d-surface-",dir=output.parent) as tmp:
        stage = Path(tmp)/"maps"
        stage.mkdir()
        for name, data in maps.items():
            Image.fromarray(data).save(stage/name)
        (stage/"surface.json").write_text(json.dumps(spec,indent=2)+"\n",encoding="utf-8")
        (stage/"receipt.json").write_text(json.dumps(record,indent=2)+"\n",encoding="utf-8")
        # Claim the directory exclusively; never replace another caller's output.
        output.mkdir()
        for child in stage.iterdir():
            os.rename(child,output/child.name)
    return record
