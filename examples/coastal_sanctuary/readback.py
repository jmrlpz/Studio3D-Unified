"""Reopen script-disabled sanctuary, independently test occupied geometry.

blender --background --disable-autoexec PATH --python-exit-code 3 --python readback.py -- JSON
"""
import hashlib,json,sys
from pathlib import Path
import bpy
from mathutils import Vector

path=Path(bpy.data.filepath)
output=Path(sys.argv[sys.argv.index("--")+1])
scene=bpy.context.scene
assert scene.get("scene_id")=="studio3d.coastal-sanctuary.01"
assert scene.unit_settings.system=="METRIC"
assert scene.camera and scene.camera.animation_data
deps=bpy.context.evaluated_depsgraph_get()
site=json.loads(scene.get('site_report','{}'))
stairs=site.get('stairs',[])
def elevation(y):
    return max([h for t,h in stairs if y>=t]+[0])
floor=[];floor_bad=[];sweep=[];rays=0
for i in range(104):
    y=-4.93+i*.098
    height=elevation(y)
    for x in (-1.84,-.52,0,.52,1.84):
        if abs(y)<.81 and abs(x)>.54:continue
        hit,p,n,_,ob,_=scene.ray_cast(deps,Vector((x,y,height+.18)),Vector((0,0,-1)),distance=.29)
        row=[x,y,height,float(p.z) if hit else None,ob.name if hit else None]
        floor.append(row)
        if not hit or abs(p.z-height)>.085:floor_bad.append(row)
        # Probe the standing space at actual elevations, retaining any protrusions.
        rays+=1
        hit,p,n,_,ob,_=scene.ray_cast(deps,Vector((x,y,height+.092)),Vector((0,0,1)),distance=1.97)
        if hit:sweep.append([x,y,list(p),ob.name])
seat=[]
for sx in (-1,1):
    for x in (1.31,1.63,2.02,2.41,2.68):
        for y in (-.25,-.02,.21,.51):
            hit,p,n,_,ob,_=scene.ray_cast(deps,Vector((sx*x,y,-.040)),Vector((0,0,-1)),distance=.8)
            seat.append((sx*x,y,float(p.z) if hit else None,ob.name if hit else None))
seat_bad=[r for r in seat if r[2] is None]
physical_rail_open=True
rail_ob=scene.camera
if "authored route" in rail_ob.name:
    frames=scene.frame_end
    for f in range(1,frames+1):
        scene.frame_set(f)
        pos=rail_ob.matrix_world.translation
        if any(not (-100<v<100) for v in pos):physical_rail_open=False
        direction=rail_ob.matrix_world.to_quaternion()@Vector((0,0,-1))
        if scene.ray_cast(bpy.context.evaluated_depsgraph_get(),pos,direction,distance=.45)[0]:
            physical_rail_open=False
scene.frame_set(1)
report={"blender":bpy.app.version_string,"scene_id":scene["scene_id"],"editable_sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
 "mesh_count":len([o for o in scene.objects if o.type=="MESH"]),
 "master_triangles":sum(len(o.data.loop_triangles) for o in scene.objects if o.type=="MESH"),
 "packed_images":sum(bool(i.packed_file) for i in bpy.data.images),
 "active_camera":scene.camera.name,"camera_keys":bool(scene.camera.animation_data),
 "camera_range_finite":physical_rail_open,"frame_range":[scene.frame_start,scene.frame_end],"fps":scene.render.fps,
 "floor_probes":len(floor),"floor_deficiencies":floor_bad,"body_sweep_rays":rays,"body_sweep_deficiencies":sweep,
 "pier_probes":len(seat),"pier_deficiencies":seat_bad,
 "tested_scope":"Samples of walkable route and through-opening; does not assert collision for arbitrary paths. Pier probes under top surface witness material, not finite-element validation."}
output.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
print(json.dumps({k:v for k,v in report.items() if "deficiencies" not in k}))
if floor_bad or sweep or seat_bad or not physical_rail_open:raise SystemExit(5)
