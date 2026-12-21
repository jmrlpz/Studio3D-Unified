"""Render matched saved scenes without reauthoring or changing their files."""
import argparse, hashlib, json, sys, time
from pathlib import Path
import bpy

p=argparse.ArgumentParser()
p.add_argument('--out',type=Path,required=True)
p.add_argument('--alternate',action='store_true')
args=p.parse_args(sys.argv[sys.argv.index('--')+1:])
src=Path(bpy.data.filepath).resolve()
assert src== (args.out/'scene.blend').resolve(), 'Load the explicit arm scene'
receipt=args.out/'metrics.json'
base=json.loads(receipt.read_text(encoding='utf8'))
assert not base['render_seconds'], 'This arm already has native capture evidence'
s=bpy.context.scene
times={}
for key in ('Wide','Contact close','Alternate') if args.alternate else ('Wide','Contact close'):
    s.camera=s.objects[key]
    im=args.out/(key.lower().replace(' ','-')+'.png')
    assert not im.exists(), 'Preserve original captures'
    s.render.filepath=str(im.resolve())
    t=time.perf_counter();bpy.ops.render.render(write_still=True);times[key]=time.perf_counter()-t
assert base['scene_sha256']==hashlib.sha256(src.read_bytes()).hexdigest()
with (args.out/'renders.json').open('x',encoding='utf8') as f:json.dump(times,f,indent=2)
