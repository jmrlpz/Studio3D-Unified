"""Write and reopen an editable calibration derivative; no render needed."""
import copy
import hashlib
import json
from pathlib import Path
import sys
from unittest.mock import patch

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from studio3d import tech_optics

if not bpy.app.background or bpy.data.filepath:
    raise ValueError('Use a separate background factory process with no input scene')
out = Path(sys.argv[sys.argv.index('--') + 1]).resolve()
out.mkdir(parents=True, exist_ok=False)
source = out / 'source.blend'
derived = out / 'corrected.blend'
request = json.loads(Path(__file__).with_name('native-request.json').read_text(encoding='ascii'))
report = tech_optics.diagnose(request)
scene = bpy.context.scene
camera = scene.camera
cam = camera.data
scene.render.engine = 'CYCLES'
scene.render.resolution_x = 256
scene.render.resolution_y = 144
scene.render.resolution_percentage = 100
cam.sensor_fit = 'HORIZONTAL'
cam.sensor_width = 36.0
cam.lens = request['focal_mm']
cam.dof.use_dof = True
cam.dof.focus_distance = request['baseline']['focus_m']
cam.dof.aperture_fstop = request['baseline']['f_number']


def protected(scene, camera):
    return dict(camera=camera.name, transform=[list(r) for r in camera.matrix_world],
                focal_mm=camera.data.lens, sensor_fit=camera.data.sensor_fit,
                sensor_width=camera.data.sensor_width, sensor_height=camera.data.sensor_height,
                frame=scene.frame_current,
                output=[scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage],
                dof_enabled=camera.data.dof.use_dof, aperture_blades=camera.data.dof.aperture_blades,
                aperture_ratio=camera.data.dof.aperture_ratio, engine=scene.render.engine,
                objects=sorted(scene.objects.keys()), other_materials=sorted(bpy.data.materials.keys()))


def paired():
    return cam.dof.focus_distance, cam.dof.aperture_fstop


def load(file):
    bpy.ops.wm.open_mainfile(filepath=str(file), use_scripts=False, load_ui=False)


def sha(file):
    with file.open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


bpy.ops.wm.save_as_mainfile(filepath=str(source), copy=True)
source_hash = sha(source)
load(source)
scene = bpy.context.scene
camera = scene.camera
cam = camera.data
before = paired()
locked = protected(scene, camera)
rejections = []


def rejected(label, expected, req=request, rep=report):
    state = paired()
    try:
        tech_optics.apply_native_dof(scene, camera, req, rep)
    except ValueError as error:
        if expected not in str(error):
            raise
        rejections.append(label)
    else:
        raise RuntimeError('Unexpected acceptance: ' + label)
    if paired() != state:
        raise RuntimeError('Refused operation changed DOF: ' + label)


cam.dof.aperture_fstop += 1
rejected('stale baseline', 'locked baseline')
cam.dof.aperture_fstop = before[1]
cam.sensor_width += 1
rejected('wrong intrinsics', 'no longer matches')
cam.sensor_width -= 1
cam.animation_data_create()
rejected('animated data', 'animated or driven')
cam.animation_data_clear()
changed = copy.deepcopy(report)
changed['held_out'][0]['after_error_px'] += 1
rejected('tampered report', 'stale or rejected', rep=changed)
bad = copy.deepcopy(request)
bad['held_out'][0]['diameter_px'] += 5
rejected('held-out veto', 'stale or rejected', req=bad, rep=tech_optics.diagnose(bad))

# Force the post-write verification to fail once while using actual native RNA.
# The test checks no second-property residue and no forbidden edits survive.
check = tech_optics._readback_matches


def fail_postwrite(a, b):
    if paired() != before:
        return False
    return check(a, b)


with patch.object(tech_optics, '_readback_matches', fail_postwrite):
    rejected('post-write rollback', 'original values restored')

applied = tech_optics.apply_native_dof(scene, camera, request, report)
after = paired()
if after == before or protected(scene, camera) != locked or sha(source) != source_hash:
    raise RuntimeError('Edit failed or affected protected state')
bpy.ops.wm.save_as_mainfile(filepath=str(derived), copy=True, relative_remap=True)
load(derived)
scene = bpy.context.scene
camera = scene.camera
cam = camera.data
if paired() != after or protected(scene, camera) != locked:
    raise RuntimeError('Reopened derivative did not retain only the authorized correction')
load(source)
scene = bpy.context.scene
camera = scene.camera
cam = camera.data
if paired() != before or protected(scene, camera) != locked or sha(source) != source_hash:
    raise RuntimeError('Source was not preserved')
result = dict(blender=bpy.app.version_string, apply=applied, reopened_derivative=True,
              source_preserved=True, source_sha256=source_hash, derivative_sha256=sha(derived),
              protected_state_unchanged=True, expected_rejections=rejections)
(out/'apply-check.json').write_text(json.dumps(result, indent=2)+'\n', encoding='ascii')
print('TECH_OPTICS_NATIVE_APPLY_CHECK', json.dumps(result))
