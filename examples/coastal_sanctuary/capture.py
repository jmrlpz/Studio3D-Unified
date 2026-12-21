"""Reopen the saved master with autoexec disabled. Verify exact comparator before matched renders."""
from pathlib import Path
import sys, json, hashlib
import bpy
from mathutils import Vector
src=Path(bpy.data.filepath)
scene=bpy.context.scene
dest,control=map(Path,sys.argv[sys.argv.index('--')+1:])
dest.mkdir(parents=True)
data=json.loads((src.parent/'scene.json').read_text())
ref=json.loads((control/'scene.json').read_text())
def checksum(f):return hashlib.sha256(f.read_bytes()).hexdigest()
assert data['artifacts'][src.name]==checksum(src)
assert scene.frame_current==1 and scene.view_settings.view_transform=='AgX'
rows={}
for key,name in [('shore','Shore'),('threshold','Threshold'),('rear','Rear'),('player','Walking'),('promontory','Promontory')]:
    cam=next(o for o in scene.objects if o.type=='CAMERA' and o.name.startswith(name))
    r=data['camera_controls'][key]
    assert r['focal_length_mm']==cam.data.lens and r['samples']==scene.cycles.samples
    assert r['resolution']==[scene.render.resolution_x,scene.render.resolution_y]
    assert r['exposure']==scene.view_settings.exposure
    assert max(abs(a-b) for a,b in zip(r['camera_to_world'],[v for row in cam.matrix_world for v in row]))<1e-5
    matched=key in ['shore','threshold','rear']
    if matched:assert r==ref['camera_controls'][key]
    rays=[cam.matrix_world.to_quaternion()@p.normalized() for p in cam.data.view_frame(scene=scene)]
    rays.append(cam.matrix_world.to_quaternion()@Vector((0,0,-1)))
    near=[scene.ray_cast(bpy.context.evaluated_depsgraph_get(),cam.location,d,distance=.45)[0] for d in rays]
    rows[key]=dict(matched=matched,near=near,obstructed=any(near),camera=cam.name)
    if any(near):raise ValueError('Near camera obstruction '+key)
(dest/'preflight.json').write_text(json.dumps(rows,indent=2))
def render(tag):
    scene.render.filepath=str(dest/(tag+'.png'))
    bpy.ops.render.render(write_still=True)
    return checksum(dest/(tag+'.png'))
for key,row in rows.items():
    scene.camera=scene.objects[row['camera']]
    row['sha256']=render(key)
    if row['matched']:row['control']=checksum(control/(key+'.png'))
scene.camera=scene.objects[rows['threshold']['camera']]
scene.render.resolution_percentage=65
scene.cycles.samples=5
material=bpy.data.materials.new('Isolation')
material.use_nodes=True
nodes=material.node_tree.nodes;links=material.node_tree.links
bs=nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=(.45,.45,.45,1)
bpy.context.view_layer.material_override=material
render('clay')
em=nodes.new('ShaderNodeEmission')
links.new(em.outputs[0],nodes.get('Material Output').inputs['Surface'])
vec=nodes.new('ShaderNodeVectorMath');vec.operation='MULTIPLY_ADD'
vec.inputs[1].default_value=(.5,.5,.5);vec.inputs[2].default_value=(.5,.5,.5)
links.new(nodes.new('ShaderNodeNewGeometry').outputs['Normal'],vec.inputs[0])
links.new(vec.outputs[0],em.inputs[0]);render('normals')
scale=nodes.new('ShaderNodeMath');scale.operation='DIVIDE';scale.inputs[1].default_value=16
links.new(nodes.new('ShaderNodeCameraData').outputs['View Z Depth'],scale.inputs[0])
links.new(scale.outputs[0],em.inputs[0]);render('depth')
wire=nodes.new('ShaderNodeWireframe');wire.use_pixel_size=True;wire.inputs['Size'].default_value=1.1
links.new(wire.outputs[0],em.inputs[0]);render('wire')
assert checksum(src)==data['artifacts'][src.name]
(dest/'verified.json').write_text(json.dumps(rows,indent=2))
