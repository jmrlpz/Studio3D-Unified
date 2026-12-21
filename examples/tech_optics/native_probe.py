"""Reproducible, synthetic Cycles optics drill. Run only in a fresh background factory process."""
import json
import math
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from studio3d.tech_optics import apply_native_dof, diagnose, measure_psf

if not bpy.app.background or bpy.data.filepath:
    raise ValueError('Use a separate background factory process with no input scene')
out = Path(sys.argv[sys.argv.index('--') + 1]).resolve()
out.mkdir(parents=True, exist_ok=False)
# Create a new scene, without altering/saving any existing blend.
scene = bpy.data.scenes.new('Isolated optics probe')
bpy.context.window.scene = scene
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = 192
scene.cycles.use_denoising = False
scene.cycles.use_adaptive_sampling = False
scene.cycles.max_bounces = 0
scene.cycles.seed = 41
scene.render.threads_mode = 'FIXED'
scene.render.threads = 2
W, H = 256, 144
scene.render.resolution_x, scene.render.resolution_y = W, H
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'OPEN_EXR'
scene.render.image_settings.color_mode = 'RGB'
scene.render.image_settings.color_depth = '32'
scene.view_settings.view_transform = 'Raw'
scene.world = bpy.data.worlds.new('Black')
scene.world.use_nodes = True
scene.world.node_tree.nodes.get('Background').inputs['Strength'].default_value = 0.
cam = bpy.data.cameras.new('Probe Camera')
camera = bpy.data.objects.new('Probe Camera', cam)
scene.collection.objects.link(camera)
scene.camera = camera
cam.sensor_fit, cam.sensor_width, cam.lens = 'HORIZONTAL', 36., 55.
cam.dof.aperture_blades, cam.dof.aperture_ratio = 0, 1.
fx = W*cam.lens/cam.sensor_width
material = bpy.data.materials.new('Scene linear white')
material.use_nodes = True
tree = material.node_tree
node = tree.nodes.new('ShaderNodeEmission')
tree.links.new(node.outputs[0], tree.nodes['Material Output'].inputs['Surface'])
points = []
for i,z in enumerate([.53, .63, .76, .92, 1.65, 2.1, 2.8, 4.2, 7.0]):
    u, v = [42,128,214][i%3], [26,72,118][i//3]
    # Constant pinhole image radius; axial depths, not Euclidean distances to lens.
    verts = [((u-W/2+2.4*math.cos(a))*z/fx, (v-H/2+2.4*math.sin(a))*z/fx, -z)
             for a in np.arange(96)*2*math.pi/96]
    mesh = bpy.data.meshes.new('Point plate')
    mesh.from_pydata(verts, [], [tuple(range(len(verts)))])
    mesh.materials.append(material)
    obj = bpy.data.objects.new('Point '+str(i),mesh)
    scene.collection.objects.link(obj)
    points.append((i,z,u,v))


def render(name, parameters=None, *, keep_dof=False):
    if not keep_dof:
        cam.dof.use_dof = parameters is not None
        if parameters:
            cam.dof.focus_distance = parameters['focus_m']
            cam.dof.aperture_fstop = parameters['f_number']
    file = out / (name+'.exr')
    scene.render.filepath = str(file)
    bpy.ops.render.render(write_still=True, scene=scene.name)
    im = bpy.data.images.load(str(file), check_existing=False)
    require_size = tuple(im.size) == (W,H) and im.channels == 4
    if not require_size:
        raise ValueError('Unexpected render dimensions/channel format')
    buf = np.empty(W*H*4, dtype=np.float32)
    im.pixels.foreach_get(buf)
    return buf.reshape((H,W,4))[:,:,0].copy()


def measure(im):
    result = []
    for idx,z,u,v in points:
        box = np.s_[v-18:v+18,u-18:u+18]
        result.append(dict(id='probe-'+str(idx), depth_m=z, diameter_px=measure_psf(sharp[box], im[box])))
    return result


def save(file, data):
    (out/file).write_text(json.dumps(data, indent=2, allow_nan=False)+'\n',encoding='ascii')


baseline = dict(focus_m=2.4, f_number=3.6)
target = dict(focus_m=1.24, f_number=1.70)
sharp = render('pinhole')
obs = measure(render('target', target))
held = {2,5,8}
request = dict(version=1, focal_mm=cam.lens, focal_px=fx, baseline=baseline,
               tolerance_px=.60, training=[r for i,r in enumerate(obs) if i not in held],
               held_out=[r for i,r in enumerate(obs) if i in held])
save('native-request.json', request)
recommend = diagnose(request)
save('diagnosis.json', recommend)
if recommend['status'] != 'recommended':
    raise ValueError('No accepted estimate: '+str(recommend))
before = measure(render('baseline', baseline))
# Use an independently sampled capture for the proposed lens rather than synthesizing its error.
application = apply_native_dof(scene, camera, request, recommend)
save('application.json', application)
scene.cycles.seed = 73
after = measure(render('corrected', keep_dof=True))
rows = [dict(id=obs[i]['id'], target_px=obs[i]['diameter_px'], baseline_px=before[i]['diameter_px'],
             corrected_px=after[i]['diameter_px']) for i in sorted(held)]
summary = dict(blender=bpy.app.version_string, engine=scene.render.engine, device=scene.cycles.device,
               dimensions=[W,H], samples=scene.cycles.samples, threads=scene.render.threads,
               targets=target, fitted=recommend['recommended_settings'], seeds=[41,73], held_out=rows,
               native_baseline_mae_px=float(np.mean([abs(r['target_px']-r['baseline_px']) for r in rows])),
               native_corrected_mae_px=float(np.mean([abs(r['target_px']-r['corrected_px']) for r in rows])))
save('native-validation.json', summary)
if not (summary['native_corrected_mae_px'] < summary['native_baseline_mae_px']-.6
        and all(abs(r['target_px']-r['corrected_px']) <= .6 for r in rows)):
    raise ValueError('Native re-render missed the declared held-out tolerance')
print('TECH_OPTICS_VALIDATED', json.dumps(summary))
