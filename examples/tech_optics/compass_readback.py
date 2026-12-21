"""Reopen the studio derivatives without rendering or appending any source."""
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector

folder=Path(sys.argv[sys.argv.index('--')+1]).resolve(strict=True)
manifest=json.loads((folder/'setup.json').read_text(encoding='ascii'))
if not bpy.app.background or bpy.data.filepath:
    raise ValueError('Use background factory startup with no input scene')


def capture_state(file):
    bpy.ops.wm.open_mainfile(filepath=str(file),use_scripts=False,load_ui=False)
    scene=bpy.context.scene
    light=scene.objects['Editable key / softbox']
    a=dict(key_watts=light.data.energy, color=list(light.data.color),
           exposures=[scene.view_settings.view_transform,scene.view_settings.exposure],
           scene_objects={}, materials={m.name:sorted((n.name,n.type) for n in m.node_tree.nodes)
           for m in bpy.data.materials if m.use_nodes}, active_camera=scene.camera.name,
           samples=scene.cycles.samples, resolution=[scene.render.resolution_x,scene.render.resolution_y])
    for o in scene.objects:
        if o==light:
            continue
        row=dict(type=o.type,matrix=[list(r) for r in o.matrix_world])
        if o.type=='MESH':
            row.update(vertices=len(o.data.vertices),faces=len(o.data.polygons))
        elif o.type=='LIGHT':
            row.update(watts=o.data.energy,dimensions=[o.data.size,o.data.size_y])
        elif o.type=='CAMERA':
            row.update(lens_mm=o.data.lens)
        a['scene_objects'][o.name]=row
    return a,dict(center=list(light.location),direction=list(light.matrix_world.to_3x3()@Vector((0,0,1))),
                  dimensions=[light.data.size,light.data.size_y])


base=None
result={}
for trial in ('native','strip','glare'):
    file=folder/(trial+'.blend')
    digest=hashlib.sha256(file.read_bytes()).hexdigest()
    if digest!=manifest['scene_hashes'][trial]:
        raise ValueError('Editable scene no longer matches its capture')
    fixed,observed=capture_state(file)
    if base is None:
        base=fixed
    if fixed!=base:
        raise ValueError('Protected native scene properties changed in '+trial)
    if trial!='native':
        planned=manifest['strip_plan' if trial=='strip' else 'glare_plan']
        for key,target in [('center',planned['center_m']),('dimensions',planned['dimensions_m']),
                           ('direction',planned['basis_xyz'][2])]:
            if not all(math.isclose(a,b,rel_tol=2e-6,abs_tol=2e-7)
                       for a,b in zip(observed[key],target,strict=True)):
                raise ValueError('Native light field failed round-trip: '+key)
    result[trial]=dict(sha256=digest,readback=observed)
payload=dict(protected_names_and_properties_match=True,scene_objects=len(base['scene_objects'])+1,
             lamps_native=result)
out=folder/'editable-reopen.json'
with out.open('x',encoding='ascii') as f:
    f.write(json.dumps(payload,indent=2)+'\n')
print('COMPASS_REOPEN_VERIFIED',json.dumps(payload))
