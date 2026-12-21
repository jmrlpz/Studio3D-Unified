"""Local, reversible surface edits from registered multiview vertex correspondences."""
import argparse
import heapq
import hashlib
import math
import sys
from pathlib import Path, PureWindowsPath

import numpy as np

if __package__ in (None, ""):
    # Blender runs the same reviewed file as a script, outside its package.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from studio3d.base import blender, digest, invoke, path, read, require, root_dir, stamp, write

from studio3d.tech_geometry_joins import guard as join_guard, measure as join_measure, prepare as join_prepare, validate_joins

SCHEMA = "studio3d.local-landmarks.v1"
KEY = "Studio3D local landmarks"


def num(v):
    return (type(v) is float and math.isfinite(v)) or (type(v) is int and abs(v) < 10**100)


def validate(s):
    keys = {"schema", "source", "object", "group", "width", "height", "radius_m", "max_move_m",
            "tolerance_px", "anchors", "fit", "holdout"}
    require(isinstance(s, dict) and keys <= set(s) <= keys|{"joins"} and s["schema"] == SCHEMA, "Unexpected request schema or keys")
    for k in ("object", "group", "source"):
        require(isinstance(s[k], str) and 0 < len(s[k]) <= 250, "Invalid name: " + k)
    require(s["source"].lower().endswith(".blend"), "Expected trusted local .blend")
    src = s["source"]
    require(not PureWindowsPath(src).drive and not src.startswith("/") and "\\" not in src
            and ":" not in src and ".." not in Path(src).parts, "Only local relative scene paths")
    for k in ("width", "height"):
        require(type(s[k]) is int and 32 <= s[k] <= 8192, "Invalid registered plate size")
    for k in ("radius_m", "max_move_m"):
        require(num(s[k]) and 0 < s[k] <= 100, "Invalid metric limit")
    require(num(s["tolerance_px"]) and 0 < s["tolerance_px"] <= 8, "Expected tolerance between 0 and 8 pixels")
    ids = s["anchors"]
    require(isinstance(ids, list) and 1 <= len(ids) <= 16 and all(type(i) is int and 0 <= i < 100000 for i in ids)
            and len(set(ids)) == len(ids), "Expected unique vertex indices")
    for k, n, m in (("fit", 2, 8), ("holdout", 1, 4)):
        obs = s[k]
        require(isinstance(obs, dict) and n <= len(obs) <= m, "Invalid camera count: " + k)
        for name, coords in obs.items():
            require(isinstance(name, str) and 0 < len(name) <= 120 and isinstance(coords, list)
                    and len(coords) == len(ids), "One observation per anchor and camera")
            for uv in coords:
                require(isinstance(uv, list) and len(uv) == 2 and all(num(x) for x in uv)
                        and 0 <= uv[0] < s["width"] and 0 <= uv[1] < s["height"], "Observation outside registered plate")
    require(not set(s["fit"]) & set(s["holdout"]), "Holdout cameras must be separate")
    if "joins" in s:
        validate_joins(s["joins"],s["object"],num)
    return s


def unproject_ray(camera, uv, wh):
    """A native clip matrix and a top-left edge-coordinate pixel yield a world ray."""
    x, y = 2*np.asarray(uv)/wh-1
    inv = np.linalg.inv(camera)
    points = inv @ np.array([[x, x], [-y, -y], [-1, .5], [1, 1]])
    a, b = (points[:3]/points[3]).T
    d = b-a
    return a, d / np.linalg.norm(d)


def project(camera, xyz, wh):
    q = camera @ np.append(xyz, 1.)
    require(q[3] > 1e-9 and abs(q[2]) < q[3], "Anchor outside camera depth range")
    ndc = q[:2]/q[3]
    require(np.all(np.abs(ndc) <= 1), "Anchor outside camera frame")
    return (np.array([ndc[0], -ndc[1]])+1)*wh*.5


def triangulate(cameras, observations, wh):
    rays = [unproject_ray(cameras[name], uv, wh) for name, uv in observations.items()]
    proj = np.array([np.eye(3)-np.outer(d, d) for _, d in rays])
    normal = proj.sum(axis=0)
    # Reject duplicate/near-parallel or antiparallel rays; these do not constrain depth.
    require(np.linalg.cond(normal) <= 100., "Poor triangulation: use more separated calibrated cameras")
    # Center the rays before solving for large scene offsets.
    origin = np.mean([a for a, _ in rays], axis=0)
    rhs = sum(p @ (a-origin) for p, (a, _) in zip(proj, rays))
    return origin + np.linalg.solve(normal, rhs)


def bounded_field(pos, edges, weights, ids, targets, radius, max_move):
    """Compact geodesic RBFs (edge graph distance), with exact landmark interpolation."""
    require(all(weights[i] > .99 for i in ids), "Set full edit-group weight at every anchor")
    adjacency = [[] for _ in pos]
    for a, b in edges:
        if weights[a] > 0 and weights[b] > 0:
            w = float(np.linalg.norm(pos[a]-pos[b]))
            require(w > 1e-10, "Zero-length editable edge")
            adjacency[a].append((b, w))
            adjacency[b].append((a, w))
    basis = np.zeros((len(pos), len(ids)))
    for col, anchor in enumerate(ids):
        distances = {anchor: 0.}
        heap = [(0., anchor)]
        while heap:
            d, i = heapq.heappop(heap)
            if d != distances[i]:
                continue
            t = d/radius
            basis[i, col] = weights[i]*(1-t)**4*(4*t+1)
            for j, step in adjacency[i]:
                nxt = d+step
                if nxt < radius and nxt < distances.get(j, math.inf):
                    distances[j] = nxt
                    heapq.heappush(heap, (nxt, j))
    centers = basis[ids]
    require(np.linalg.cond(centers) < 500, "Overlapping ill-conditioned anchors: spread anchors or reduce radius")
    delta = basis @ np.linalg.solve(centers, targets-pos[ids])
    require(float(np.linalg.norm(delta, axis=1).max()) <= max_move, "Move exceeds max_move_m; verify scale/correspondences")
    return delta


def distortion(before, after, edges, tris):
    """Local inversion/strain guards, not a self-intersection or physical simulation test."""
    move = np.any(before != after, axis=1)
    edges, tris = edges[move[edges].any(axis=1)], tris[move[tris].any(axis=1)]
    require(len(edges) and len(tris), "No affected surface triangles")
    def lengths(p):
        return np.linalg.norm(p[edges[:, 0]]-p[edges[:, 1]], axis=1)
    def normals(p):
        a,b,c = np.moveaxis(p[tris], 1, 0)
        return np.cross(b-a,c-a)
    old = lengths(before)
    require(np.min(old) > 1e-10, "Degenerate source edge")
    ratio = lengths(after)/old
    require(.55 <= min(ratio) and max(ratio) <= 1.60, "Local edge stretch/compression exceeds guard")
    a,b = normals(before),normals(after)
    aa,bb = np.linalg.norm(a,axis=1),np.linalg.norm(b,axis=1)
    require(float(aa.min()) > 1e-14 and float(bb.min()) > 1e-14, "Degenerate surface triangle")
    cos = (a*b).sum(axis=1)/(aa*bb)
    require(cos.min() >= .35 and (bb/aa).min() >= .35, "Triangle collapse or normal reversal")
    return dict(min_edge_ratio=float(ratio.min()), max_edge_ratio=float(ratio.max()), min_normal_cos=float(cos.min()))


def errors(cameras, obs, xyz, wh):
    return {k:[float(np.linalg.norm(project(cameras[k],pt,wh)-uv)) for pt,uv in zip(xyz,row,strict=True)]
            for k,row in obs.items()}


def gate(before, after, tol, label):
    for k in before:
        for a,b in zip(before[k], after[k], strict=True):
            require(b <= tol and b <= a + .05, label + " residual regression or exceeds tolerance: "+k)


def native(s, src, out):
    import bpy
    from mathutils import Vector
    bpy.ops.wm.open_mainfile(filepath=str(src), load_ui=False, use_scripts=False)
    scene = bpy.context.scene
    mesh = scene.objects.get(s["object"])
    require(mesh and mesh.type == "MESH" and not mesh.library and not mesh.data.library and mesh.data.users == 1,
            "Use a local single-user mesh")
    require(not mesh.modifiers and not mesh.animation_data and not mesh.data.animation_data and not mesh.constraints,
            "Work from a static unmapped base cage (no modifiers, constraints or animation)")
    m = mesh.data
    require(not m.shape_keys, "Existing shape keys: make a separate neutral editable working cage")
    require(scene.unit_settings.system != "IMPERIAL" and abs(scene.unit_settings.scale_length-1.) < 1e-7,
            "One Blender world unit must equal one metre")
    require(scene.render.pixel_aspect_x == scene.render.pixel_aspect_y, "Use square-pixel reference plates")
    require(3 <= len(m.vertices) <= 100000 and len(m.loops) <= 1200000 and len(m.polygons) > 0,
            "Unsupported mesh size or no surface")
    ids = s["anchors"]
    require(max(ids) < len(m.vertices), "Anchor index not in source mesh")
    group = mesh.vertex_groups.get(s["group"])
    require(group is not None, "Named edit group not found")
    weights = np.array([next((g.weight for g in v.groups if g.group == group.index),0.) for v in m.vertices])
    require((weights == 0).any(), "Leave at least one exact protected vertex outside the edit group")
    transform = mesh.matrix_world.copy()
    linear = np.array(transform)[:3,:3]
    require(np.linalg.cond(linear) <= 10000., "Singular or ill-conditioned object transform")
    inverse = np.linalg.inv(linear)  # a displacement has no translation component
    pos = np.array([transform @ v.co for v in m.vertices],dtype="float64")
    edges = np.array([e.vertices[:] for e in m.edges],dtype=int)
    m.calc_loop_triangles()
    tris = np.array([t.vertices[:] for t in m.loop_triangles],dtype=int)
    require(len(tris) <= 300000, "Too many triangles")
    def top_sig(data):
        return stamp([[e.vertices[:] for e in data.edges], [p.vertices[:] for p in data.polygons]])
    topology = top_sig(m)
    wh = np.array([s["width"],s["height"]],dtype=float)
    dep = bpy.context.evaluated_depsgraph_get()
    cams = {}
    for name in list(s["fit"])+list(s["holdout"]):
        obj = scene.objects.get(name)
        require(obj and obj.type == "CAMERA" and obj.data.type in {"PERSP","ORTHO"}, "Missing calibrated camera: "+name)
        obj = obj.evaluated_get(dep)
        V = obj.matrix_world.normalized().inverted()
        P = obj.calc_matrix_camera(dep,x=int(wh[0]),y=int(wh[1]),scale_x=1.,scale_y=1.)
        mat = np.array(P @ V,dtype=float)
        require(not any(np.allclose(mat/np.linalg.norm(mat), prev/np.linalg.norm(prev), atol=1e-6,rtol=0.)
                        for prev in cams.values()), "Duplicate camera projection; provide an independent view")
        cams[name] = mat
    original = pos[ids]
    for pt in original:
        # A different focal length or camera name is not an independent eye.
        dirs = {name:unproject_ray(mat, project(mat,pt,wh),wh)[1] for name,mat in cams.items()}
        for name in s["holdout"]:
            require(all(abs(np.dot(dirs[name],dirs[trained])) < math.cos(math.radians(8))
                        for trained in s["fit"]), "Held-out eye lacks 8 degrees of independent parallax")
    # No held coordinates are used in this solve, field, limits, or trial selection.
    targets = np.array([triangulate(cams,{k:v[i] for k,v in s["fit"].items()},wh) for i in range(len(ids))])
    delta = bounded_field(pos,edges,weights,ids,targets,s["radius_m"],s["max_move_m"])
    moved = np.linalg.norm(delta,axis=1)>0
    require(np.any(moved), "No change")
    before = {k:errors(cams,s[k],original,wh) for k in ("fit","holdout")}
    after = {k:errors(cams,s[k],(pos+delta)[ids],wh) for k in ("fit","holdout")}
    fit_errors = lambda d: np.array(list(d["fit"].values())).mean()
    require(fit_errors(before)-fit_errors(after) >= .25,"Below minimum 0.25 pixel fitting improvement")
    gate(before["fit"],after["fit"],s["tolerance_px"],"Fitting")
    # Report the rejected numeric evidence, but never write a candidate on guard refusal.
    diagnostic = dict(before_error_px=before, proposed_error_px=after, fit_views=list(s["fit"]), holdout_views=list(s["holdout"]))
    write(out/"measurements.json",diagnostic)
    gate(before["holdout"],after["holdout"],s["tolerance_px"],"Held-out")
    joins=s.get("joins",[])
    peers=join_prepare(scene,dep,joins)
    attached={}
    if joins:
        attached=dict(before=join_measure(joins,peers,tris,pos),proposed=join_measure(joins,peers,tris,pos+delta))
        diagnostic["joins"]=attached
        write(out/"measurements.json",diagnostic)
        join_guard(attached["proposed"])
    geom = distortion(pos,pos+delta,edges,tris)
    basis = mesh.shape_key_add(name="Basis",from_mix=False)
    key = mesh.shape_key_add(name=KEY,from_mix=False)
    require(key.relative_key == basis, "Relative basis mismatch")
    for i in np.where(moved)[0]:
        key.data[int(i)].co = m.vertices[int(i)].co + Vector(inverse @ delta[i])
    key.value = 1.
    def verify_edit():
        obj = bpy.context.scene.objects[s["object"]]
        data = obj.data
        require(top_sig(data) == topology, "Topology mismatch")
        bk, sk = data.shape_keys.key_blocks["Basis"], data.shape_keys.key_blocks[KEY]
        require(sk.relative_key == bk and sk.value == 1 and len(bk.data)==len(pos), "Missing editable correction")
        b = np.array([obj.matrix_world @ v.co for v in bk.data],dtype=float)
        actual = np.array([obj.matrix_world @ v.co for v in sk.data],dtype=float)
        require(np.array_equal(b,pos) and np.array_equal(actual[~moved],pos[~moved]),"Basis or protected vertices changed")
        require(np.max(np.linalg.norm(actual-(pos+delta),axis=1)) < 2e-5, "Stored-key precision insufficient")
        require(np.max(np.linalg.norm(actual-pos,axis=1)) <= s["max_move_m"]+1e-8, "Stored movement over limit")
        stored = {k:errors(cams,s[k],actual[ids],wh) for k in before}
        for k in before:
            gate(before[k],stored[k],s["tolerance_px"],k)
        # Confirm the actual evaluated geometry follows the slider at 0 and 1;
        # leave the reopened candidate at full strength and do not resave it.
        for value, expected in ((0.,b),(1.,actual)):
            sk.value=value
            bpy.context.view_layer.update()
            evaluated=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
            coords=np.array([evaluated.matrix_world @ v.co for v in evaluated.data.vertices],dtype=float)
            require(np.allclose(coords,expected,atol=2e-5,rtol=0), "Native evaluated mesh differs from shape key")
        return stored,hashlib.sha256(actual.astype("<f8").tobytes()).hexdigest(),actual
    verify_edit()
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"trial.blend"),compress=True,copy=True)
    bpy.ops.wm.open_mainfile(filepath=str(out/"trial.blend"),load_ui=False,use_scripts=False)
    actual, geometry_digest, actual_vertices = verify_edit()
    if joins:
        # Recompute evaluated counterparts from the actual reopened candidate.
        current=join_prepare(bpy.context.scene,bpy.context.evaluated_depsgraph_get(),joins)
        attached["reopened"]=join_measure(joins,current,tris,actual_vertices)
        join_guard(attached["reopened"])
    return dict(status="accepted", schema=SCHEMA, shape_key=KEY, vertices=len(pos), topology_sha256=topology, world_vertices_sha256=geometry_digest,
                moved_vertices=int(sum(moved)), protected_vertices=int(sum(weights==0)), unchanged_vertices=int(sum(~moved)),
                max_displacement_m=float(np.linalg.norm(delta,axis=1).max()), geometry=geom,
                **({"joins":attached} if attached else {}),
                before_error_px=before, reopened_error_px=actual, candidate="candidate.blend", reopened=True,
                limitations="Static single-user cage; manually registered visible landmarks; no visibility, self-intersection or photographic certification.")


def run(request, out):
    request, out = root_dir(request), root_dir(out)
    s = validate(read(request))
    src = path(request.parent,s["source"])
    require(src.is_file(), "Missing trusted scene")
    require(src.stat().st_size <= 512*1024**2, "Keep the static working scene below 512 MiB")
    lock = digest(src)
    request_lock = digest(request)
    out.mkdir(parents=True,exist_ok=False)
    # This job only manipulates mesh data; no engine, render or GPU required.
    script = Path(__file__).resolve()
    cmd = [blender(),"-b","--factory-startup","--disable-autoexec","-t","2","--python-exit-code","1",
           "--python",script,"--","_native",request,out]
    log = invoke(cmd,180)
    (out/"native.log").write_text(log,encoding="utf8")
    require(lock == digest(src) and request_lock == digest(request), "Source or request changed during job")
    report = read(out/"native-result.json")
    report.update(source_sha256=lock,request_sha256=request_lock,adapter_sha256=digest(script))
    if "joins" in s:
        report["join_adapter_sha256"] = digest(script.with_name("tech_geometry_joins.py"))
    if report["status"] == "accepted":
        (out/"trial.blend").rename(out/"candidate.blend")
        report["candidate_sha256"] = digest(out/"candidate.blend")
    write(out/"report.json",report)
    return report


def main():
    import json
    if "--" in sys.argv and sys.argv[sys.argv.index("--")+1:][:1] == ["_native"]:
        req,out = map(Path,sys.argv[sys.argv.index("--")+2:])
        s = validate(read(req))
        try:
            r = native(s,path(req.parent,s["source"]),out)
        except ValueError as exc:
            r = dict(status="rejected",reason=str(exc),candidate=None)
        write(out/"native-result.json",r)
        return 0
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("request")
    p.add_argument("--out",required=True)
    args = p.parse_args()
    result = run(args.request,args.out)
    print(json.dumps(result,indent=2))
    return 0 if result["status"] == "accepted" else 2


if __name__ == "__main__":
    raise SystemExit(main())
