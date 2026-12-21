"""Terrain-conforming rigid mesh scatter. Stdlib planner; Blender imports are lazy."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
import random
import sys


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _num(x):
    return type(x) in (float, int) and math.isfinite(x)


def _rect(r):
    return (isinstance(r, (list, tuple)) and len(r) == 4 and all(_num(v) and abs(v) <= 10000 for v in r)
            and r[0] < r[2] and r[1] < r[3])


def _validate(s):
    expected = {'seed', 'count', 'attempt_budget', 'bounds_xy_m', 'basal_vertices', 'max_slope_deg',
                'min_spacing_m', 'max_gap_m', 'scale_range', 'exclusions_xy_m', 'baseline_z_m'}
    _require(isinstance(s, dict) and set(s) == expected, 'Missing or unknown scatter settings')
    for k, lo, hi in (('seed', 0, 2147483647), ('count', 1, 5000), ('attempt_budget', 1, 100000)):
        _require(type(s[k]) is int and lo <= s[k] <= hi, 'Invalid ' + k)
    for k, lo, hi in (('max_slope_deg', 0, 80), ('min_spacing_m', 0, 1000),
                      ('max_gap_m', .00001, .5), ('baseline_z_m', -10000, 10000)):
        _require(_num(s[k]) and lo <= s[k] <= hi, 'Invalid ' + k)
    _require(_rect(s['bounds_xy_m']), 'Expected ordered [xmin,ymin,xmax,ymax] in metres')
    sr = s['scale_range']
    _require(isinstance(sr, (list, tuple)) and len(sr) == 2 and all(_num(v) for v in sr)
             and .01 <= sr[0] <= sr[1] <= 20, 'Invalid scale range')
    exc = s['exclusions_xy_m']
    _require(isinstance(exc, (list, tuple)) and len(exc) <= 128 and all(map(_rect, exc)), 'Invalid exclusions')
    ids = s['basal_vertices']
    _require(isinstance(ids, (list, tuple)) and 3 <= len(ids) <= 64
             and all(type(i) is int and 0 <= i <= 10000000 for i in ids)
             and len(set(ids)) == len(ids), 'Invalid basal vertex indices')


def _dot(a, b):
    return sum(i*j for i, j in zip(a, b))


def _cross(a, b):
    return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])


def _basis(n, yaw, scale):
    # Local Z follows support; no unstable tangent at allowed slopes <=80 degrees.
    tangent = (n[2], 0., -n[0])
    denom = math.hypot(tangent[0], tangent[2])
    tangent = tuple(v/denom for v in tangent)
    side = _cross(n, tangent)
    c, s = math.cos(yaw), math.sin(yaw)
    return tuple((scale*(a*c+b*s), scale*(-a*s+b*c), scale*z)
                 for a, b, z in zip(tangent, side, n))


def _touches_rect(x, y, r, rect):
    a, b, c, d = rect
    dsq = (x-min(c,max(a,x)))**2 + (y-min(d,max(b,y)))**2
    return dsq <= r*r


def _summary(distances, missing=0):
    return {'probe_hits': len(distances), 'missing_support': missing,
            'mean_abs_gap_m': sum(map(abs, distances))/len(distances) if distances else None,
            'max_abs_gap_m': max(map(abs, distances), default=None),
            'max_float_m': max([0., *distances]) if distances else None,
            'max_penetration_m': max(0., -min(distances)) if distances else None}


def projected_keepout(triangles, setback_m=0.):
    """Build a bounded 2D spatial index over a declared triangulated exclusion.

    The projection is authoritative; no inference of actual water depth or
    surface elevations. Degenerate XY triangles (e.g. sidewalls) are ignored.
    """
    _require(_num(setback_m) and 0 <= setback_m <= 5, 'Setback must be 0..5 metres')
    pieces = []
    for i, tri in enumerate(triangles):
        _require(i < 20000, 'Keepout triangle budget exceeded')
        _require(len(tri) == 3 and all(len(p) >= 2 and _num(p[0]) and _num(p[1])
                                      for p in tri), 'Invalid projected triangle')
        a,b,c = [tuple(p[:2]) for p in tri]
        orientation = (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
        if abs(orientation) <= 1e-12:
            continue
        if orientation < 0:
            b,c = c,b
        box = (min(a[0],b[0],c[0]),min(a[1],b[1],c[1]),
               max(a[0],b[0],c[0]),max(a[1],b[1],c[1]))
        pieces.append((box,(a,b,c)))
    _require(pieces, 'Keepout mesh has no nondegenerate XY projection')

    def build(records):
        box = (min(b[0] for b,_ in records),min(b[1] for b,_ in records),
               max(b[2] for b,_ in records),max(b[3] for b,_ in records))
        if len(records) <= 8:
            return box, records, None
        axis = int(box[3]-box[1] > box[2]-box[0])
        records.sort(key=lambda q: q[0][axis]+q[0][axis+2])
        k=len(records)//2
        return box, build(records[:k]), build(records[k:])
    root=build(pieces)

    def inside_or_near(x,y,rr,tri):
        crosses = []
        for (a,b),(c,d) in zip(tri,(*tri[1:],tri[0])):
            dx,dy=c-a,d-b
            xx,yy=x-a,y-b
            crosses.append(dx*yy-dy*xx)
            t=min(1.,max(0.,(xx*dx+yy*dy)/(dx*dx+dy*dy)))
            if (xx-t*dx)**2+(yy-t*dy)**2 <= rr:
                return True
        return min(crosses)>=0.

    def query(x,y,r):
        d=r+setback_m
        pending=[root]
        while pending:
            box,a,b=pending.pop()
            if not _touches_rect(x,y,d,box):
                continue
            if b is not None:
                pending += [a,b]
            elif any(_touches_rect(x,y,d,bb) and inside_or_near(x,y,d*d,tri) for bb,tri in a):
                return True
        return False
    return query


def _mesh_keepout(ob, setback):
    import bpy
    _require(ob.type == 'MESH', 'Select an evaluated keepout mesh')
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = ev.to_mesh()
    try:
        mesh.calc_loop_triangles()
        _require(len(mesh.vertices)<=60000 and len(mesh.loop_triangles)<=20000,
                 'Keepout mesh budget exceeded')
        world = ev.matrix_world
        coords = [tuple(world @ v.co) for v in mesh.vertices]
        return projected_keepout((tuple(coords[i] for i in t.vertices) for t in mesh.loop_triangles),setback)
    finally:
        ev.to_mesh_clear()


def solve_placements(surface, local_base, settings, *, keepout=None):
    """Plan on a topmost Z-down surface function (x,y)->None or (height, unit normal).

    local_base is the actual ordered mesh points named by basal_vertices.
    Returns (placements, metrics); no scene writes. Units: metres, Z up.
    """
    _validate(settings)
    s = settings
    _require(len(local_base) == len(s['basal_vertices']) and
             all(len(p) == 3 and all(_num(t) for t in p) for p in local_base), 'Invalid basal geometry')
    anchor = tuple(sum(v)/len(v) for v in zip(*local_base))
    offsets = [tuple(v-a for v, a in zip(p, anchor)) for p in local_base]
    # Require horizontal footprint area; a line of samples cannot constrain a base.
    v0 = offsets[0]
    edges = [(p[0]-v0[0],p[1]-v0[1]) for p in offsets[1:]]
    radius = max(math.sqrt(_dot(p, p)) for p in offsets)
    _require(radius > 1e-8 and any(abs(a*d-b*c) > 1e-10*radius*radius
             for a,b in edges for c,d in edges), 'Basal probes are coincident or collinear in XY')
    maxradius = radius*s['scale_range'][1]
    cs = max(1e-5, s['min_spacing_m'], 2*maxradius)
    bins = defaultdict(list)
    placements = []
    rejected = Counter()
    before, upright_snap, after = [], [], []
    missing_before = 0
    cos_slope = math.cos(math.radians(s['max_slope_deg']))
    bounds = s['bounds_xy_m']
    rng = random.Random(s['seed'])
    attempts = 0
    while attempts < s['attempt_budget'] and len(placements) < s['count']:
        attempts += 1
        x, y = rng.uniform(bounds[0], bounds[2]), rng.uniform(bounds[1], bounds[3])
        yaw, scale = rng.uniform(-math.pi, math.pi), rng.uniform(*s['scale_range'])
        r = radius*scale
        if x-r < bounds[0] or y-r < bounds[1] or x+r > bounds[2] or y+r > bounds[3]:
            rejected['bounds'] += 1
            continue
        if any(_touches_rect(x,y,r,rect) for rect in s['exclusions_xy_m']):
            rejected['exclusion'] += 1
            continue
        if keepout is not None and keepout(x,y,r):
            rejected['projected_keepout'] += 1
            continue
        ix, iy = math.floor(x/cs), math.floor(y/cs)
        if any((u-x)**2+(v-y)**2 < max(s['min_spacing_m'], r+nr)**2
               for k in range(ix-1, ix+2) for l in range(iy-1, iy+2)
               for u,v,nr in bins.get((k,l), ())):
            rejected['spacing'] += 1
            continue
        hit = surface(x,y)
        if hit is None or hit[1][2] + 1e-8 < cos_slope:
            rejected['unsupported_center' if hit is None else 'slope'] += 1
            continue
        h, n = hit
        mat = _basis(n,yaw,scale)
        deltas = []
        for p in offsets:
            dx,dy,dz = (_dot(row,p) for row in mat)
            phit = surface(x+dx,y+dy)
            if phit is None or phit[1][2]+1e-8 < cos_slope:
                rejected['unsupported_footprint' if phit is None else 'footprint_slope'] += 1
                break
            deltas.append(dz+h-phit[0])
        else:
            # Seat the lowest signed offset exactly; reject rocking feet, do not deform the asset.
            shift = -min(deltas)
            gaps = [d+shift for d in deltas]
            if max(gaps) > s['max_gap_m'] + 1e-9:
                rejected['rough_footprint'] += 1
                continue
            # Also constrain center gap; a narrow ridge between the sampled feet is not a valid bed.
            if abs(shift) > s['max_gap_m']+1e-9:
                rejected['unsupported_anchor'] += 1
                continue
            world_anchor = (x,y,h+shift)
            pose = [[*row, pos-_dot(row,anchor)] for row,pos in zip(mat,world_anchor)]
            placements.append({'matrix': pose, 'anchor_xy': (x,y), 'radius_m': r})
            after.extend(gaps)
            flat = _basis((0,0,1),yaw,scale)
            for p in offsets:
                dx,dy,dz = (_dot(row,p) for row in flat)
                ref = surface(x+dx,y+dy)
                if ref is None or ref[1][2] <= 0:
                    missing_before += 1
                else:
                    before.append(s['baseline_z_m']+dz-ref[0])
                    upright_snap.append(h+dz-ref[0])
            bins[ix,iy].append((x,y,r))
    area = (bounds[2]-bounds[0])*(bounds[3]-bounds[1])
    metrics = {'status': 'complete' if len(placements) == s['count'] else 'capacity_limited',
               'requested': s['count'], 'placed': len(placements), 'attempts': attempts,
               'rejected': dict(sorted(rejected.items())),
               'gross_density_per_m2': len(placements)/area,
               'target_gross_density_per_m2': s['count']/area,
               'flat_datum_baseline': _summary(before,missing_before),
               'upright_center_snap_baseline': _summary(upright_snap,missing_before), 'seated': _summary(after)}
    return placements, metrics


def _world_surface(terrain):
    import bpy
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree

    ev = terrain.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = ev.to_mesh()
    try:
        mesh.calc_loop_triangles()
        _require(0 < len(mesh.loop_triangles) <= 1_000_000 and 0 < len(mesh.vertices) <= 2_000_000,
                 'Terrain budget: 1..1M evaluated triangles, at most 2M vertices')
        world = ev.matrix_world.copy()
        _require(abs(world.to_3x3().determinant()) > 1e-12, 'Singular terrain transform')
        normal_matrix = world.to_3x3().inverted().transposed()
        verts = [world @ v.co for v in mesh.vertices]
        _require(all(math.isfinite(c) for p in verts for c in p), 'Non-finite terrain vertices')
        tris = [tuple(tri.vertices) for tri in mesh.loop_triangles]
        normals = [tuple((normal_matrix @ tri.normal).normalized()) for tri in mesh.loop_triangles]
        lo, hi = min(v.z for v in verts), max(v.z for v in verts)
        tree = BVHTree.FromPolygons(verts,tris,all_triangles=True)
    finally:
        ev.to_mesh_clear()
    def surface(x,y):
        p, _, idx, _distance = tree.ray_cast(Vector((x,y,hi+1.)), Vector((0.,0.,-1.)), hi-lo+2.)
        return None if idx is None else (p.z, normals[idx])
    return surface


def scatter_grounded(terrain, prototype, settings, *, collection_name='Grounded Scatter', keepout=None):
    """Create uniquely named native linked mesh objects in a new scene collection."""
    import bpy
    from mathutils import Matrix

    _validate(settings)
    _require(terrain != prototype and terrain.type == prototype.type == 'MESH', 'Two distinct meshes required')
    _require(abs(bpy.context.scene.unit_settings.scale_length-1.) < 1e-8, 'Scene must use one metre per Blender unit')
    _require(collection_name and len(collection_name.encode('utf8')) <= 55 and
             bpy.data.collections.get(collection_name) is None, 'Choose an unused collection name (<=55 bytes)')
    _require(not prototype.modifiers and not prototype.data.shape_keys and not prototype.animation_data
             and not any(slot.link == 'OBJECT' for slot in prototype.material_slots),
             'Use a rigid mesh with applied modifiers, no object animation, and data-linked materials')
    linear = prototype.matrix_world.to_3x3()
    _require(all(abs(linear[i][j]-(i == j)) <= 1e-5 for i in range(3) for j in range(3)),
             'Apply prototype rotation/scale; author Z up at one metre per unit')
    ids = settings['basal_vertices']
    _require(max(ids) < len(prototype.data.vertices), 'Basal vertex out of range')
    local_base = [tuple(prototype.data.vertices[i].co) for i in ids]
    _require(min(p[2] for p in local_base) <= min(v.co.z for v in prototype.data.vertices)+1e-5,
             'Basal witnesses must include a lowest mesh vertex; apply geometry or select the actual feet')
    surface = _world_surface(terrain)
    poses, metrics = solve_placements(surface, local_base, settings, keepout=keepout)
    coll = bpy.data.collections.new(collection_name)
    bpy.context.scene.collection.children.link(coll)
    actual_gaps, nearest_per_instance = [], []
    matrices = []
    for i, pose in enumerate(poses):
        ob = bpy.data.objects.new(f'{collection_name}.{i+1:04}', prototype.data)
        coll.objects.link(ob)
        ob['studio3d_scatter_index'] = i
        ob.matrix_world = Matrix([*pose['matrix'], (0.,0.,0.,1.)])
    bpy.context.view_layer.update()
    for ob in sorted(coll.objects, key=lambda ob: ob['studio3d_scatter_index']):
        w = ob.matrix_world
        gaps = []
        matrices.append([[float(c) for c in row] for row in w])
        for i in ids:
            p = w @ ob.data.vertices[i].co
            hit = surface(p.x, p.y)
            _require(hit and hit[1][2] > 0, 'Native transform moved a probe off support')
            gaps.append(p.z-hit[0])
        actual_gaps.extend(gaps)
        nearest_per_instance.append(min(map(abs,gaps)))
    observed = _summary(actual_gaps)
    # Small tolerance for Blender single-precision vertex/transform and BVH arithmetic.
    eps = .00001
    if actual_gaps:
        _require(observed['max_float_m'] <= settings['max_gap_m']+eps
                 and observed['max_penetration_m'] <= eps and max(nearest_per_instance) <= eps,
                 'Native footprint failed; choose smaller coordinates or repair input')
    metrics.update(native_contact=observed, native_worst_nearest_contact_m=max(nearest_per_instance,default=None),
                   numeric_tolerance_m=eps, max_allowed_gap_m=settings['max_gap_m'], units='m',
                   transform_sha256=hashlib.sha256(json.dumps(matrices,separators=(',',':')).encode()).hexdigest(),
                   terrain=terrain.name, prototype=prototype.name, collection=coll.name,
                   blender_version=bpy.app.version_string, evaluated_frame=bpy.context.scene.frame_current)
    return metrics


def run(request: Path, out: Path) -> dict:
    """Safe controller on the normal Studio3D runtime. Fresh derivative; trusted blend only."""
    from jsonschema import Draft202012Validator
    from .base import ROOT, blender, digest, invoke, path, read, root_dir

    request = root_dir(request)
    request_hash = digest(request)
    cfg = read(request)
    Draft202012Validator(read(ROOT/'schemas/tech-environment.v1.json')).validate(cfg)
    _validate(cfg['settings'])
    src = path(request.parent,cfg['source_blend'])
    _require(src.is_file() and src.suffix.lower() == '.blend', 'Missing trusted source .blend')
    out = root_dir(out)
    _require(not out.exists(), 'Choose a fresh output folder')
    out.mkdir(parents=True)
    source_sha = digest(src)
    script = Path(__file__).resolve()
    # Standalone copy is not required: source stays read-only and Blender saves to a new path.
    args = [blender(), '--factory-startup','--disable-autoexec','--background',src,'--threads','2',
            '--python-exit-code','1','--python',script,'--','--request',request,'--out',out,'--reserved-output','--request-hash',request_hash]
    output = invoke(args, limit=300)
    (out/'blender.log').write_text(output,encoding='utf8')
    _require(digest(src) == source_sha, 'Source scene changed during placement')
    return read(out/'metrics.json')


def _blender_main(argv):
    import bpy

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--request', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--reserved-output', action='store_true', help=argparse.SUPPRESS)
    p.add_argument('--request-hash', help=argparse.SUPPRESS)
    args = p.parse_args(argv)
    raw = args.request.read_bytes()
    _require(len(raw) <= 8_000_000, 'Oversized request')
    request_hash = hashlib.sha256(raw).hexdigest()
    _require(not args.request_hash or request_hash == args.request_hash, 'Request changed during launch')
    cfg = json.loads(raw.decode('utf-8-sig'))
    required = {'schema_version','source_blend','terrain','prototype','collection','settings'}
    _require(required <= set(cfg) <= required | {'keepout'} and cfg['schema_version'] == 1,
             'Unexpected environment request')
    source_name = cfg['source_blend']
    _require(isinstance(source_name,str) and not Path(source_name).is_absolute()
             and ':' not in source_name and chr(92) not in source_name and '..' not in Path(source_name).parts,
             'Use a relative source path within the request folder')
    source = (args.request.parent/source_name).resolve(strict=True)
    _require(source.is_relative_to(args.request.parent.resolve()) and source.suffix.lower() == '.blend',
             'Source must be a .blend within request folder')
    _require(bpy.data.filepath and Path(bpy.data.filepath).resolve() == source, 'Loaded scene must match request source')
    if args.reserved_output:
        _require(args.out.is_dir() and not any(args.out.iterdir()), 'Output directory must be new and empty')
    else:
        args.out.mkdir(parents=True,exist_ok=False)
    scene = bpy.context.scene
    _require(scene.objects.get(cfg['terrain']) and scene.objects.get(cfg['prototype']), 'Mesh not found in active scene')
    with source.open('rb') as f:
        source_hash = hashlib.file_digest(f,'sha256').hexdigest()
    flagged=cfg.get('keepout')
    exclusion=None
    if 'keepout' in cfg:
        _require(isinstance(flagged,dict) and set(flagged)=={'mesh','setback_m'}
                 and isinstance(flagged['mesh'],str) and scene.objects.get(flagged['mesh'])
                 and flagged['mesh'] not in (cfg['terrain'],cfg['prototype']), 'Invalid keepout mesh')
        exclusion=_mesh_keepout(scene.objects[flagged['mesh']],flagged['setback_m'])
    metrics = scatter_grounded(scene.objects[cfg['terrain']], scene.objects[cfg['prototype']], cfg['settings'],
                               collection_name=cfg['collection'],keepout=exclusion)
    if flagged is not None:
        metrics['projected_keepout']=flagged
    metrics['request_sha256'] = request_hash
    metrics['source_sha256'] = source_hash
    metrics['settings'] = cfg['settings']
    target = args.out/'scene.blend'
    _require(not target.exists(), 'Output already exists')
    result = bpy.ops.wm.save_as_mainfile(filepath=str(target.resolve()),copy=True,compress=True)
    _require('FINISHED' in result, 'Blender did not save derivative')
    (args.out/'metrics.json').write_text(json.dumps(metrics,indent=2,allow_nan=False)+'\n',encoding='utf8')


if __name__ == '__main__':
    _blender_main(sys.argv[sys.argv.index('--')+1:])
