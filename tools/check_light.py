"""Headless integration check on a fresh synthetic AREA, no rendering."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from studio3d.base import blender, digest, invoke

out = Path(tempfile.mkdtemp(prefix='light-',dir=ROOT/'.build'))
src = out/'source.blend'
invoke([blender(),'-b','--factory-startup','--disable-autoexec','--python-exit-code','1',
        '--python-expr',"import bpy; bpy.ops.object.light_add(type='AREA'); o=bpy.context.object; o.name='Key'; o.data.energy=30; bpy.ops.wm.save_as_mainfile(filepath="+repr(str(src))+")"])
before = digest(src)
rows = [dict(id=1,method='tools/list')]
for i, watts in enumerate([(30,99),(33,40),(30,40),(30,45)],2):
    rows.append(dict(id=i,method='tools/call',params=dict(name='stage_area_energy',
                     arguments=dict(expected_w=watts[0],requested_w=watts[1]))))
proc = subprocess.run([sys.executable,'-m','studio3d.scoped_light','--source',src,
    '--output',out/'edit','--light','Key','--minimum','20','--maximum','80'],cwd=ROOT,
    input=''.join(json.dumps(row)+'\n' for row in rows),text=True,capture_output=True,check=True,timeout=120)
res = [json.loads(line) for line in proc.stdout.splitlines()]
assert [t['name'] for t in res[0]['result']['tools']] == ['stage_area_energy']
assert res[1]['error']['code']==-32602 and res[2]['result']['isError'],res
assert not res[3]['result']['isError'] and res[4]['result']['isError'],res
receipt = json.loads((out/'edit/readback.json').read_text())
assert receipt['after_w']==40 and receipt['before_w']==30 and before==digest(src)==receipt['source_sha256']
print(out, receipt)
