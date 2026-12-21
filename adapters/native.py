"""Reviewed Blender adapter. Only opened by Studio3D with a fresh output directory."""
import json
import math
import sys
import time
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def open_scene(filename):
    bpy.ops.wm.open_mainfile(filepath=filename, use_scripts=False, load_ui=False)
    return bpy.context.scene


def configure(scene, width, samples):
    # Keep unrelated compositor output nodes and video editors out of diagnostic captures.
    r = scene.render
    r.use_compositing = False
    r.use_sequencer = False
    r.use_border = False
    r.use_multiview = False
    r.resolution_y = round(width * r.resolution_y / r.resolution_x)
    r.resolution_x, r.resolution_percentage = width, 100
    r.image_settings.file_format = 'PNG'
    r.image_settings.color_mode = 'RGB'
    r.image_settings.color_depth = '16'
    r.image_settings.compression = 15
    r.use_file_extension = True
    r.engine = 'CYCLES'
    c = scene.cycles
    c.samples, c.seed, c.use_animated_seed = samples, 37, False
    c.use_denoising, c.use_adaptive_sampling = True, False
    c.device = 'CPU'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    try:
        prefs.compute_device_type = 'OPTIX'
        devices = prefs.get_devices_for_type('OPTIX')
        if any(d.type == 'OPTIX' for d in devices):
            for d in devices:
                d.use = d.type == 'OPTIX'
            c.device = 'GPU'
    except (TypeError, RuntimeError):
        pass


def render(scene, camera, file):
    scene.camera = scene.objects[camera]
    if scene.camera.type != 'CAMERA':
        raise ValueError('Expected camera')
    bpy.context.view_layer.update()
    scene.render.filepath = str(file)
    start = time.monotonic()
    bpy.ops.render.render(write_still=True)
    cam = scene.camera
    return dict(seconds=round(time.monotonic()-start, 3), camera=camera,
                matrix=[list(row) for row in cam.matrix_world], lens=cam.data.lens,
                focus=cam.data.dof.focus_distance, frame=scene.frame_current,
                seed=scene.cycles.seed, width=scene.render.resolution_x,
                height=scene.render.resolution_y, samples=scene.cycles.samples,
                engine=scene.render.engine, device=scene.cycles.device,
                view=scene.view_settings.view_transform, exposure=scene.view_settings.exposure)


def save_copy(file):
    # Save before changing render settings. Respect file links relative to the original.
    bpy.ops.wm.save_as_mainfile(filepath=str(file), copy=True, relative_remap=True, compress=True)


def shape_info(bm):
    boundary = sum(not e.is_manifold for e in bm.edges)
    inconsistent = sum(e.is_manifold and not e.is_contiguous for e in bm.edges)
    closed = bool(bm.faces) and not boundary
    return dict(vertices=len(bm.verts), faces=len(bm.faces), nonmanifold=boundary,
                degenerate=sum(f.calc_area() < 1e-16 for f in bm.faces),
                incoherent=inconsistent, closed=closed,
                volume=bm.calc_volume(signed=True) if closed and not inconsistent else None)


def material_info(mat):
    if not mat or not mat.node_tree:
        return {}
    out = {}
    for node in mat.node_tree.nodes:
        if node.type == 'BSDF_PRINCIPLED':
            for name in ['Roughness','IOR','Metallic','Transmission Weight','Coat Weight','Subsurface Weight']:
                socket = node.inputs[name]
                out[name] = 'linked' if socket.is_linked else socket.default_value
        elif node.type == 'NORMAL_MAP':
            out['normal_strength'] = node.inputs['Strength'].default_value
        elif node.type == 'TEX_IMAGE' and node.image:
            img = node.image
            dest = [l.to_socket.name for l in node.outputs['Color'].links]
            out.setdefault('maps', []).append(dict(name=img.name, space=img.colorspace_settings.name,
                packed=bool(img.packed_file), sockets=dest,
                suspect_data=bool(set(dest) & {'Roughness','Metallic','Height'} and not img.colorspace_settings.is_data)))
    return out


def support_tree(obj):
    o = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    if o.type != 'MESH' or o.matrix_world.to_3x3().determinant() <= 0:
        raise ValueError('Support needs a positive-scale mesh')
    return BVHTree.FromPolygons([o.matrix_world @ v.co for v in o.data.vertices],
                                [p.vertices[:] for p in o.data.polygons])


def contact(bm, matrix, tree):
    gaps = []
    for v in bm.verts:
        p = matrix @ v.co
        q,n,_,_ = tree.find_nearest(p)
        gaps.append((p-q).dot(n))
    return dict(min_m=min(gaps), max_m=max(gaps), inside=sum(x < 0 for x in gaps),
                nearest_vertex_m=min(map(abs, gaps)))


def orient(bm):
    # Do not guess which shells are intended as internal cavities.
    unseen = set(bm.faces)
    stack = [unseen.pop()]
    while stack:
        for e in stack.pop().edges:
            for f in e.link_faces:
                if f in unseen:
                    unseen.remove(f)
                    stack.append(f)
    if unseen or any(not v.is_manifold for v in bm.verts):
        raise ValueError('Expected one manifold shell')
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    if bm.calc_volume(signed=True) < 0:
        bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
    bm.normal_update()
    check = shape_info(bm)
    if check['incoherent'] or not check['volume'] or check['volume'] < 0:
        raise ValueError('Could not orient volume')


def seat(bm, matrix, tree):
    """Seat a radial fan cap on a curved support, leaving its apex-to-rim profile intact."""
    bm.transform(matrix)
    bm.normal_update()
    # Of the two high-valence poles, the flat base fan spans the larger area.
    poles = [v for v in bm.verts if len(v.link_faces) >= 8 and all(len(f.verts)==3 for f in v.link_faces)]
    if len(poles) != 2 or len(poles[0].link_faces) != len(poles[1].link_faces):
        raise ValueError('Need a radial cap with two triangle fans')
    base, tip = sorted(poles, key=lambda v: sum(f.calc_area() for f in v.link_faces), reverse=True)
    origin = base.co.copy()
    axis = (tip.co-origin).normalized()
    radius = max((e.other_vert(base).co-origin).length for e in base.link_edges)
    target, n, _, distance = tree.find_nearest(origin)
    if distance > .55*radius or any(abs((e.other_vert(base).co-origin).dot(axis)) > .2*radius for e in base.link_edges):
        raise ValueError('Cap too far away or base too irregular')
    rotate = axis.rotation_difference(n)
    base_ring = {e.other_vert(base) for e in base.link_edges} | {base}
    # Fixed insertion of 2% of radius. Ray cast along the new normal at every sample.
    for v in bm.verts:
        offset = rotate @ (v.co-origin)
        height = offset.dot(n)
        p = target + offset - height*n
        q,normal,_,_ = tree.ray_cast(p + n*radius, -n, 2*radius)
        if q is None or normal.dot(n) < .75:
            raise ValueError('Overhang, edge or sharp fold under cap')
        v.co = q + n*((0 if v in base_ring else height) - .02*radius)
    bm.transform(matrix.inverted())
    bm.normal_update()
    orient(bm)
    return dict(rotation_deg=math.degrees(axis.angle(n)), radius_m=radius)


def audit(out, job):
    scene = open_scene(job['source'])
    report = dict(blender=bpy.app.version_string, units=scene.unit_settings.scale_length,
                  meshes={}, materials={}, lights={}, cameras={}, changes={}, captures={})
    selected = set(job['objects'])
    tree = support_tree(scene.objects[job['support']]) if job['support'] else None
    if job['support'] in selected or not selected <= {o.name for o in scene.objects if o.type=='MESH'}:
        raise ValueError('Missing subject mesh or self-contact')
    for o in scene.objects:
        if o.type=='LIGHT':
            report['lights'][o.name] = dict(type=o.data.type, energy=o.data.energy, glossy=o.visible_glossy)
        if o.type=='CAMERA':
            report['cameras'][o.name] = dict(lens=o.data.lens, dof=o.data.dof.use_dof,
                focus=o.data.dof.focus_distance, fstop=o.data.dof.aperture_fstop)
        if o.type!='MESH':
            continue
        bm = bmesh.new()
        bm.from_mesh(o.data)
        info = report['meshes'][o.name] = shape_info(bm)
        info['dimensions'] = list(o.dimensions)
        info['materials'] = [m.name for m in o.data.materials if m]
        info['modifiers'] = [m.type for m in o.modifiers]
        for m in o.data.materials:
            if m and m.name not in report['materials']:
                report['materials'][m.name] = material_info(m)
        if o.name in selected:
            if tree:
                info['contact'] = contact(bm, o.matrix_world, tree)
            if job['fix']:
                if (o.modifiers or o.data.shape_keys or o.library or o.data.library or o.data.users!=1
                        or not info['closed'] or info['degenerate'] or o.matrix_world.to_3x3().determinant() <= 0):
                    raise ValueError('Repair requires a single-user positive-scale closed base mesh')
                orient(bm)
                extra = seat(bm, o.matrix_world, tree) if job['fix']=='seat' else {}
                after = shape_info(bm)
                if tree:
                    after['contact'] = contact(bm, o.matrix_world, tree)
                if after['degenerate'] or after['vertices']!=info['vertices'] or after['faces']!=info['faces']:
                    raise ValueError('Repair broke mesh')
                report['changes'][o.name] = after | extra
                bm.to_mesh(o.data)
                o.data.update()
        bm.free()
    if report['changes']:
        save_copy(out/'candidate.blend')
    if job['cameras']:
        configure(scene, job['width'], job['samples'])
        for i,name in enumerate(job['cameras']):
            report['captures'][str(i)] = render(scene, name, out/f'view-{i}.png')
    return report


if __name__ == '__main__':
    out = Path(sys.argv[-1])
    result = audit(out, json.loads((out/'job.json').read_text()))
    (out/'audit.json').write_text(json.dumps(result, allow_nan=False, indent=2))
