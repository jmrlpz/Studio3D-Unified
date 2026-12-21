"""Execute bounded support checks on trusted local native evidence, without renders."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import bpy

repo = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(repo))
from studio3d.tech_support import audit_graded_bed, correct_graded_bed

p=argparse.ArgumentParser()
p.add_argument('--out',type=Path,required=True)
p.add_argument('--report-authored-only',action='store_true')
p.add_argument('--attachment',action='append',default=[])
args=p.parse_args(sys.argv[sys.argv.index('--')+1:])
src=Path(bpy.data.filepath)
if not src.is_file():
    raise ValueError('Open native source directly before running the script')
with src.open('rb') as f:
    original_hash=hashlib.file_digest(f,'sha256').hexdigest()
args.out.mkdir(parents=True,exist_ok=False)
scene=bpy.context.scene
soil=scene.objects['Terrace soil']
plate=scene.objects['Walnut garden box']
pinned=(soil,plate)
spec={'min_cover_m':.02,'embed_m':.001,'max_lower_m':.20,'max_fill_m':.30}
attachments=tuple(scene.objects[n] for n in args.attachment)
protected={o.name:tuple(tuple(r) for r in o.matrix_world) for o in scene.objects
           if o not in (*pinned,*attachments)}
top=tuple(tuple(v.co) for v in soil.data.vertices)
report=audit_graded_bed(soil,plate,spec) if args.report_authored_only else correct_graded_bed(soil,plate,spec,attached=attachments)
if not args.report_authored_only:
    assert top==tuple(tuple(v.co) for v in soil.data.vertices[:len(top)])
    assert protected=={n:tuple(tuple(r) for r in scene.objects[n].matrix_world) for n in protected}
    result=bpy.ops.wm.save_as_mainfile(filepath=str((args.out/'corrected.blend').resolve()),copy=True,compress=True)
    assert 'FINISHED' in result
report['source_sha256']=original_hash
report['unrelated_object_transforms_preserved']=len(protected)
with src.open('rb') as f:
    assert hashlib.file_digest(f,'sha256').hexdigest()==original_hash
(args.out/'measurement.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n',encoding='utf8')
print(json.dumps({k:report[k] for k in ('classification','correction','translation_z_m') if k in report}))
