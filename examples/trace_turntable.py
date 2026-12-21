"""Independent Blender turntable. Render an elliptic open form at 15-degree steps."""
import bpy
import sys
from pathlib import Path
from math import cos, sin, tau
from mathutils import Vector
out = Path(sys.argv[-1]).resolve()
out.mkdir(parents=True,exist_ok=False)
bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
s.render.engine='CYCLES'
s.render.resolution_x=s.render.resolution_y=360
s.render.resolution_percentage=100
s.render.image_settings.file_format='PNG'
s.render.image_settings.color_mode='RGB'
s.render.fps=24
s.frame_start,s.frame_end=1,24
s.cycles.samples=4
s.cycles.use_denoising=True
s.cycles.seed=6
s.world=bpy.data.worlds.new('Cloud')
s.world.use_nodes=True
s.world.node_tree.nodes.get('Background').inputs['Color'].default_value=(.8,.8,.8,1)
for pos,watts in [((-1,-1,1),25),((.55,-.45,.4),6)]:
    bpy.ops.object.light_add(type='AREA',location=pos)
    lamp=bpy.context.object
    lamp.data.energy=watts
    lamp.data.size=1.2
    lamp.rotation_euler=(Vector((0,0,.1))-lamp.location).to_track_quat('-Z','Y').to_euler()
bpy.ops.object.camera_add(location=(0,-2,.1))
s.camera=bpy.context.object
s.camera.data.type='ORTHO'
s.camera.data.ortho_scale=.26
s.camera.rotation_euler=(tau/4,0,0)
verts,faces=[],[]
for j in range(101):
    t=j/100
    rx=.045+.022*sin(t*tau/2)
    ry=.037+.013*sin(t*tau/2)
    for i in range(96):
        angle=tau*i/96
        verts.append((rx*cos(angle),ry*sin(angle),.2*t))
        if j:
            a=96*j+i
            b=96*j+(i+1)%96
            faces.append([a-96,b-96,b,a])
faces.append(list(reversed(range(96))))
mesh=bpy.data.meshes.new('Barrel')
mesh.from_pydata(verts,[],faces)
obj=bpy.data.objects.new('Elliptic cup',mesh)
s.collection.objects.link(obj)
mod=obj.modifiers.new('Porcelain','SOLIDIFY')
mod.thickness=.002
mat=bpy.data.materials.new('Indigo')
mat.use_nodes=True
p=mat.node_tree.nodes.get('Principled BSDF')
p.inputs['Base Color'].default_value=(.015,.035,.08,1)
p.inputs['Roughness'].default_value=.41
mesh.materials.append(mat)
for f in range(25):
    obj.rotation_euler.z=-f*tau/24
    obj.keyframe_insert(data_path='rotation_euler',frame=f+1)
s.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str(out/'turntable.blend'))
for f in range(24):
    s.frame_set(f+1)
    s.render.filepath=str(out/f'frame-{f:04}.png')
    bpy.ops.render.render(write_still=True)
