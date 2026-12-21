import bpy
import sys
import json
from pathlib import Path

out=Path(sys.argv[-1])
bpy.ops.wm.open_mainfile(filepath=str(out/'selected.blend'),use_scripts=False,load_ui=False)
s=bpy.context.scene
target=s.objects['Envelope']
peer=s.objects.get('Linked control')
gap=min((target.matrix_world@v.co).z for v in target.data.vertices)
if abs(gap)>1e-6 or (peer and peer.data!=target.data):
    raise ValueError('Contact or shared geometry failed')
(out/'reopened.json').write_text(json.dumps(dict(objects=len(s.objects),gap_m=gap,
    faces=len(target.data.polygons),shared=bool(peer),link=target.material_slots[0].link,
    camera=s.camera.data.lens,seed=s.cycles.seed,samples=s.cycles.samples,version=bpy.app.version_string)))
for i in range(1,9):
    s.frame_set(i)
    s.render.filepath=str(out/f'view-{i}.png')
    bpy.ops.render.render(write_still=True)
