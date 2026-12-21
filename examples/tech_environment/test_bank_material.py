"""Matched rendering of a shader-only environment refinement on a trusted derivative."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
import bpy

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from studio3d.tech_bank_material import build_bank_material

p=argparse.ArgumentParser()
p.add_argument('--out',type=Path,required=True)
p.add_argument('--transfer',action='store_true')
args=p.parse_args(sys.argv[sys.argv.index('--')+1:])
out=args.out
out.mkdir(parents=True,exist_ok=False)
sc=bpy.context.scene
terrain=sc.objects['Cutbank substrate']
src=Path(bpy.data.filepath)
sha=hashlib.sha256(src.read_bytes()).hexdigest()
protected={o.name:[list(row) for row in o.matrix_world] for o in sc.objects}
positions=[tuple(v.co) for v in terrain.data.vertices]
old=[m.name for m in terrain.data.materials]
terrain.data.materials.append(build_bank_material('Continuous soil moisture transition',
                                                 datum_m=.056,transition_m=.135))
for f in terrain.data.polygons:
    f.material_index=len(terrain.data.materials)-1
assert positions==[tuple(v.co) for v in terrain.data.vertices]
assert protected=={o.name:[list(r) for r in o.matrix_world] for o in sc.objects}
bpy.ops.wm.save_as_mainfile(filepath=str((out/'scene.blend').resolve()),copy=True,compress=True)
times={}
for name in (['Alternate'] if args.transfer else ['Wide','Bank detail']):
    start=time.perf_counter()
    sc.camera=sc.objects[name];sc.render.filepath=str(out/(name.lower().replace(' ','-')+'.png'))
    bpy.ops.render.render(write_still=True);times[name]=time.perf_counter()-start
assert hashlib.sha256(src.read_bytes()).hexdigest()==sha
d={'source_sha256':sha,'original_slot_materials_preserved':old,'changed_faces':len(terrain.data.polygons),
   'terrain_vertices_unchanged':len(positions),'object_transforms_unchanged':len(protected),
   'render_seconds':times,'note':'Native shader-only; no reassignment outside terrain mesh'}
(out/'metrics.json').write_text(json.dumps(d,indent=2),encoding='utf8')
