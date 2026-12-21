"""Standalone independent Cycles capture/re-render. See docs/tech-materials.md."""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

TRAIN_AND_CONTROL = [ # camera and lamp inclinations in the xz plane (+z = flat patch normal)
    ('front-tail', 'train', 14, 44),
    ('front-peak', 'train', 14, -14),
    ('oblique-offset', 'train', 39, -20),
    ('oblique-wing', 'train', 39, 24),
    ('grazing-peak', 'train', 62, -62),
    ('grazing-wing', 'train', 62, -30),
    ('control-shoulder', 'holdout', 48, -37),
    ('control-tail', 'holdout', 54, 12),
    ('control-peak', 'holdout', 30, -31),
]
START = dict(roughness=.68, ior=1.28, base_rgb=[.32, .26, .14])
TARGET = dict(roughness=.42, ior=1.48, base_rgb=[.23, .12, .055])


def encode(x):
    return json.dumps(x, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False)


def save_json(p, x):
    p.write_text(json.dumps(x, indent=2, allow_nan=False)+'\n', encoding='utf-8')


def vector(degrees):
    t = math.radians(degrees)
    return Vector((math.sin(t), 0., math.cos(t)))


def patch(name, y, diffuse):
    bpy.ops.mesh.primitive_plane_add(size=1.05, location=(0, y, 0))
    obj = bpy.context.object
    obj.name = name
    m = bpy.data.materials.new(name+' shader')
    m.use_nodes = True
    nodes = m.node_tree.nodes
    shader = nodes.get('Principled BSDF')
    if diffuse:
        nodes.remove(shader)
        shader = nodes.new('ShaderNodeBsdfDiffuse')
        shader.inputs['Color'].default_value = (.18, .18, .18, 1)
        m.node_tree.links.new(shader.outputs[0], nodes.get('Material Output').inputs[0])
    else:
        shader.distribution = 'GGX'
    obj.data.materials.append(m)
    return shader


def rig():
    # Temporary isolated Blender scene; no user .blend loaded.
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = 'CYCLES'
    s.cycles.device = 'CPU'
    s.cycles.samples = 4
    s.cycles.use_denoising = False
    s.cycles.use_adaptive_sampling = False
    s.cycles.max_bounces = 1
    s.render.threads_mode = 'FIXED'
    s.render.threads = 2
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = 64, 32, 100
    s.render.image_settings.file_format = 'OPEN_EXR'
    s.render.image_settings.color_mode = 'RGB'
    s.render.image_settings.color_depth = '32'
    s.world = bpy.data.worlds.new('Black environment')
    s.world.use_nodes = True
    s.world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0
    s.view_settings.view_transform = 'Raw'
    swatch = patch('Material under test [left]', -.60, False)
    patch('18% Lambert reference [right]', .60, True)
    bpy.ops.object.camera_add()
    cam = bpy.context.object
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = 2.4
    s.camera = cam
    bpy.ops.object.light_add(type='SUN')
    sun = bpy.context.object
    sun.data.energy, sun.data.angle = 1.4, 0.
    return s, cam, sun, swatch


def capture(folder, mat, records):
    import numpy as np
    s, cam, sun, shader = rig()
    shader.inputs['Base Color'].default_value = (*mat['base_rgb'], 1)
    shader.inputs['Roughness'].default_value = mat['roughness']
    shader.inputs['IOR'].default_value = mat['ior']
    outputs = []
    for row in records:
        light, view = Vector(row['light']), Vector(row['view'])
        right = Vector((0, 1, 0))
        up = view.cross(right).normalized()
        cam.matrix_world = Matrix((right, up, view)).transposed().to_4x4()
        cam.location = 4*view
        sun.rotation_euler = (-light).to_track_quat('-Z', 'Y').to_euler()
        s.render.filepath = str(folder / (row['id'] + '.exr'))
        bpy.ops.render.render(write_still=True)
        image = bpy.data.images.load(s.render.filepath, check_existing=False)
        pixels = np.empty(len(image.pixels), np.float32)
        image.pixels.foreach_get(pixels)
        pixels = pixels.reshape(32, 64, 4)
        def median(cx):
            return np.median(pixels[14:18,cx-2:cx+2,:3], axis=(0,1)).tolist()
        rgb, ref = median(16), median(48)
        if min(ref) < .001 or max(rgb) <= 0:
            raise ValueError(f"ROI missed lit reference or swatch: {row['id']}")
        outputs.append(dict(row, rgb=rgb, reference_rgb=ref))
        bpy.data.images.remove(image)
    s.render.filepath = '//inspection.exr'
    bpy.ops.wm.save_as_mainfile(filepath=str(folder/'swatches.blend'))
    return outputs


def fixed_records():
    return [dict(id=k, split=q, light=list(vector(l)), view=list(vector(v)), clipped=False)
            for k,q,v,l in TRAIN_AND_CONTROL]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['capture', 'verify'])
    parser.add_argument('out', type=Path)
    parser.add_argument('--request', type=Path)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    rows = fixed_records()
    if args.mode == 'capture':
        results = capture(out, TARGET, rows)
        job = dict(schema='studio3d.material-observations.v1', material='opaque-isotropic-dielectric',
                   encoding='scene-linear', initial=START, reference_reflectance=.18,
                   repeat_error={'absolute': .008, 'relative': .025}, measurements=results)
        save_json(out/'request.json', job)
        save_json(out/'provenance.json', dict(blender=bpy.app.version_string, fixture='synthetic native Cycles Principled, not analytical forward model',
                 target=TARGET, absolute_relative_allowance='Declared capture tolerance, not measured repeatability. Datasheet/photographic evidence not implied.',
                 sample_units='linear RGB, 4x4 median per paired material patch, 64x32 4spp CPU'))
    else:
        source = json.loads(args.request.read_text(encoding='utf-8-sig'))
        report = json.loads(args.report.read_text(encoding='utf-8-sig'))
        # This is only the bundled fixture, never an arbitrary capture or arbitrary file names.
        if [r['id'] for r in source['measurements']] != [r['id'] for r in rows]:
            raise ValueError('verify only accepts bundled fixture IDs')
        if hashlib.sha256(encode(source).encode()).hexdigest() != report['request_sha256']:
            raise ValueError('Report does not match observations')
        errors = {}
        for key in ['initial', 'selected']:
            folder = out/key
            folder.mkdir()
            result = capture(folder, report[key], rows)
            save_json(folder/'measurements.json', result)
            errors[key] = {}
            for split in ['train', 'holdout']:
                err = [abs(.18*(a/b-c/d)) for row, measured in zip(result, source['measurements'], strict=True)
                       if row['split'] == split for a,b,c,d in zip(row['rgb'],row['reference_rgb'],
                       measured['rgb'],measured['reference_rgb'], strict=True)]
                errors[key][split+'_calibrated_mae'] = sum(err)/len(err)
        save_json(out/'native-check.json', dict(blender=bpy.app.version_string, errors=errors, status=report['status'],
                  measurements='Fresh native renders for both initial and selected; same directions and sensor patches.'))


if __name__ == '__main__':
    main()
