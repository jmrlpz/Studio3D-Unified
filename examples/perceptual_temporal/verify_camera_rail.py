"""Run in Blender background with --disable-autoexec, -- OUT build|reopen. No existing source .blend needed."""
import json,math,sys
from pathlib import Path
import bpy
from mathutils import Vector
root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root));sys.path.insert(0,str(root/'adapters'))
from production_camera_rail import create_rail
from studio3d.cinematic_rail import bake
from studio3d.base import write
out=Path(sys.argv[-2]);stage=sys.argv[-1]
req=json.loads((Path(__file__).parent/'sanctuary-rail.json').read_text())
if stage=='build':
    out.mkdir(parents=True,exist_ok=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene;camera,rail=create_rail(scene,req,name='Open coastal survey',activate=True)
    write(out/'rail.json',rail)
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'authored-tour.blend'))
elif stage=='reopen':
    bpy.ops.wm.open_mainfile(filepath=str(out/'authored-tour.blend'),use_scripts=False,load_ui=False)
    sc=bpy.context.scene;cam=sc.camera;source=json.loads(cam['request']);b=bake(source)
    pos=[];look=[];lens=[];prev=None;flip=[]
    for i,s in enumerate(b['samples']):
        sc.frame_set(i+1);q=cam.rotation_quaternion.normalized()
        pos.append((cam.location-Vector(s['eye'])).length)
        look.append((q@Vector((0,0,-1))).angle((Vector(s['aim'])-cam.location).normalized(),0))
        lens.append(abs(cam.data.lens-s['lens_mm']))
        if prev is not None:flip.append(prev.dot(q))
        prev=q
    assert max(pos)<.0001 and max(look)<.002 and max(lens)<.0001 and min(flip)>0
    assert sc.frame_start==1 and sc.frame_end==b['frames'] and b['samples'][0]['eye']==b['samples'][-1]['eye']
    write(out/'reopen.json',dict(frames=b['frames'],samples=b['frames']+1,seconds=b['duration_seconds'],
        max_pos_m=max(pos),max_aim_deg=math.degrees(max(look)),max_lens_mm=max(lens),min_neighbor_quaternion_dot=min(flip),
        view='authored world metric route; no recovery or collision evidence',blender=bpy.app.version_string))
else:raise ValueError('Use build or reopen')
