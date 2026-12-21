"""Verify the saved adaptive Blender file in a fresh, script-disabled process."""
import json
import math
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from studio3d.tech_support import measure_footprint

out = Path(sys.argv[-1])
spec = json.loads((out / 'scene.json').read_text(encoding='utf8'))
scene = bpy.context.scene
option_file = out / 'native-options.json'
options = json.loads(option_file.read_text(encoding='utf8')) if option_file.is_file() else {}
comparison=options.get('comparison',False)
finish=options.get('finish')
if comparison:
    from adapters.workshop_adaptive_finish import graph, inspect


def check(ok, describe):
    if not ok:
        raise ValueError(describe)


def near(actual, expected, tolerance=2e-6):
    return all(abs(float(a)-e) <= tolerance for a, e in zip(actual, expected))


def positions(obj):
    return [obj.matrix_world @ v.co for v in obj.data.vertices]


def face(obj, polygon, vertices):
    return [tuple(vertices[i]) for i in polygon.vertices]


def top_triangles(obj):
    vertices = positions(obj)
    top = max(p.z for p in vertices)
    obj.data.calc_loop_triangles()
    for tri in obj.data.loop_triangles:
        pts = face(obj, tri, vertices)
        if all(abs(p[2]-top) <= 1e-7 for p in pts):
            yield pts


def lower_sole(obj):
    vertices = positions(obj)
    low = min(p.z for p in vertices)
    faces = [face(obj, poly, vertices) for poly in obj.data.polygons]
    faces = [pts for pts in faces if all(abs(p[2]-low) <= 1e-7 for p in pts)]
    check(len(faces) == 1, 'One evaluated planar foot required')
    return list(reversed(faces[0]))  # downward mesh normals → CCW in XY


check(scene.unit_settings.system == 'METRIC' and scene.unit_settings.scale_length == 1,
      'Wrong units')
check(scene.render.engine == 'CYCLES' and scene.cycles.device == 'CPU'
      and scene.cycles.seed == 37 and scene.cycles.samples == (64 if comparison else 4)
      and not scene.cycles.use_adaptive_sampling and not scene.cycles.use_denoising,
      'Wrong renderer controls')
check((scene.render.resolution_x, scene.render.resolution_y,
       scene.render.resolution_percentage) == (256, 192, 100), 'Wrong dimensions')
check(scene.camera and near(scene.camera.location, spec['eye_m'])
      and abs(scene.camera.data.lens-spec['lens_mm']) <= 1e-6, 'Wrong camera')
def aims_at(obj, target):
    from mathutils import Vector
    return (obj.rotation_euler.to_matrix() @ Vector((0, 0, -1))).dot(
        (Vector(target)-obj.location).normalized()) >= 1-1e-7
check(aims_at(scene.camera, spec['look_m']), 'Wrong camera aim')
key = scene.objects.get('Key light')
check(key and key.type =='LIGHT' and key.data.type == 'POINT'
      and near(key.location, spec['key_m'])
      and abs(key.data.energy-9) < 1e-6 and abs(key.data.shadow_soft_size-.045)<1e-6,
      'Wrong key light')
check(near(scene.world.node_tree.nodes['Background'].inputs[0].default_value, spec['sky']),
      'Wrong world color')
ids = {obj.name for obj in scene.objects if obj.type == 'MESH'}
check(ids == {row['id'] for row in spec['objects']}, 'Mesh IDs do not match')
deps = bpy.context.evaluated_depsgraph_get()
measured, editable = {}, {}
for row in spec['objects']:
    name = row['id']
    obj = scene.objects[name]
    check(near(obj.location, row['center_m']) and near(obj.dimensions, row['size_m'])
          and near(obj.rotation_euler, [math.radians(a) for a in row['rotation_deg']]),
          'Wrong editable transform for '+name)
    check(obj.data.users == 1 and not obj.library and len(obj.data.materials) == 1, 'Not locally editable')
    mat = obj.data.materials[0]
    check(not mat.library and mat.use_nodes, 'No editable local shader')
    shader = mat.node_tree.nodes['Principled BSDF']
    controls = shader.inputs
    values = dict(color=list(controls['Base Color'].default_value)[:3],
                  roughness=controls['Roughness'].default_value,
                  metallic=controls['Metallic'].default_value,
                  glow=controls['Emission Strength'].default_value)
    check(near(values['color'], row['color']) and near(
              [values[k] for k in ('roughness','metallic','glow')],
              [row[k] for k in ('roughness','metallic','glow')]), 'Wrong material controls for '+name)
    check(near(controls['Emission Color'].default_value, row['color']), 'Wrong emission pigment')
    if row['bevel_m'] and row['shape'] not in ('sphere','ring'):
        bevel = obj.modifiers.get('Rounded edges')
        check(bevel and abs(bevel.width-row['bevel_m']) <= 1e-7, 'Wrong editable bevel')
    native = obj.evaluated_get(deps)
    vertices = positions(native)
    measured[name] = dict(bounds=[[fn(v[i] for v in vertices) for i in range(3)] for fn in (min,max)],
                          vertices=len(vertices), faces=len(native.data.polygons))
    editable[name] = dict(center_m=list(obj.location), size_m=list(obj.dimensions),
                          rotation_deg=[math.degrees(a) for a in obj.rotation_euler], **values)
check(scene.camera.data.type == 'PERSP', 'Wrong camera projection')
close = []
for pair in spec['contacts']:
    upper = scene.objects[pair['above']].evaluated_get(deps)
    lower = scene.objects[pair['below']].evaluated_get(deps)
    m = measure_footprint(lower_sole(upper), top_triangles(lower))
    gaps = [m['min_gap_m'], m['max_gap_m']]
    passed = m['coverage']=='complete' and all(
        g is not None and abs(g)<=pair['tolerance_m'] for g in gaps)
    close.append(dict(**pair, **m, contact_pass=passed))
readback=dict(blender_version=bpy.app.version_string, device=scene.cycles.device, engine=scene.render.engine,
              units='m', coordinates='right-handed Z-up', meshes=measured, editable=editable,
              protected_ids=spec['protect'], contacts=close, camera=list(scene.camera.location),
              key_m=list(key.location), setup='fresh-process, autoexec disabled')
if comparison:
    readback['material_graphs']={name:graph(scene.objects[name].data.materials[0]) for name in sorted(ids)}
    readback['finish']=inspect(scene,finish) if finish else None
    readback['elapsed_policy']=dict(samples=scene.cycles.samples, denoising=scene.cycles.use_denoising)
(out / 'readback.json').write_text(json.dumps(readback,allow_nan=False),encoding='utf8')
