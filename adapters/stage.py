"""Studio lighting benchmark. Build editable native projects from digest-pinned inputs."""
import json
import sys
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0, str(Path(__file__).parent))
from native import configure, render, save_copy


def aim(o, at):
    o.rotation_euler = (Vector(at)-o.location).to_track_quat('-Z', 'Y').to_euler()


def stage(job, out):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    bpy.ops.import_scene.gltf(filepath=job['asset'])
    bpy.context.view_layer.update()
    models = list(scene.objects)
    pts = [o.matrix_world @ Vector(v) for o in models if o.type=='MESH' for v in o.bound_box]
    lo,hi = [Vector([fn(p[i] for p in pts) for i in range(3)]) for fn in (min,max)]
    pivot = bpy.data.objects.new('Display mount', None)
    scene.collection.objects.link(pivot)
    for obj in models:
        if not obj.parent:
            obj.parent = pivot
    # Centre at the origin and preserve aspect. Rotate the mount, never the imported mesh data.
    size = max(hi-lo)
    pivot.scale = [1/size]*3
    pivot.location = -(lo+hi)*(.5/size)
    offset = (hi.z-lo.z)*.5/size + job['lift']
    pivot.location.z += offset
    if job['turn']:
        from mathutils import Matrix
        pivot.matrix_world = Matrix.Rotation(job['turn'],4,'Z') @ pivot.matrix_basis
    target = (0,0,offset)
    bpy.context.view_layer.update()
    scene.world = bpy.data.worlds.new('Negative fill')
    scene.world.use_nodes = True
    scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value = .018
    scene.view_settings.view_transform = 'Standard'
    scene.view_settings.exposure = job['exposure']
    scene.render.resolution_x,scene.render.resolution_y = 960,640
    scene.render.resolution_percentage = 100
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 128
    # Continuous sweep with a radius, so the horizon can be lit without a seam.
    import math
    arc = [(-10,0)]+[(1.2+math.sin(t*.05*math.pi),1-math.cos(t*.05*math.pi)) for t in range(11)]+[(2.2,8)]
    mesh=bpy.data.meshes.new('Cyclorama')
    mesh.from_pydata([(x,y,z) for y,z in arc for x in (-12,12)],[],
                     [(j,j+1,j+3,j+2) for j in range(0,2*len(arc)-2,2)])
    for polygon in mesh.polygons:
        polygon.use_smooth=True
    sweep=bpy.data.objects.new('Cove', mesh)
    scene.collection.objects.link(sweep)
    floor=bpy.data.materials.new('Lime wash')
    floor.use_nodes=True
    shader=floor.node_tree.nodes['Principled BSDF']
    shader.inputs['Base Color'].default_value=(*job['floor'],1)
    shader.inputs['Roughness'].default_value=.76
    shader.inputs['Specular IOR Level'].default_value=.28
    noise=floor.node_tree.nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value=65
    noise.inputs['Detail'].default_value=6
    noise.location=(-600,0)
    bump=floor.node_tree.nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.002
    bump.location=(-340,0)
    floor.node_tree.links.new(noise.outputs['Fac'], bump.inputs['Height'])
    floor.node_tree.links.new(bump.outputs['Normal'], shader.inputs['Normal'])
    mesh.materials.append(floor)
    for name,xyz,dim,watt,rgb in job['lights']:
        bpy.ops.object.light_add(type='AREA', location=Vector(xyz)+Vector(target))
        light=bpy.context.object
        light.name=name
        light.data.shape='RECTANGLE'
        light.data.energy=watt
        light.data.size,light.data.size_y=dim
        light.data.color=rgb
        aim(light,target)
    distance=job['distance']
    for i,angle in enumerate(job['angles']):
        bpy.ops.object.camera_add(location=(distance*math.sin(angle),-distance*math.cos(angle),offset+job['elevation'][i]))
        cam=bpy.context.object
        cam.name=('Hero','Control')[i]
        cam.data.lens=67
        aim(cam,target)
    scene.camera=scene.objects['Hero']
    bpy.ops.file.pack_all()
    save_copy(out/'studio.blend')
    configure(scene,job['width'],4)
    sweep.hide_render=True
    scene.render.film_transparent=True
    scene.render.image_settings.color_mode='RGBA'
    scene.cycles.use_denoising=False
    for i,name in enumerate(('Hero','Control')):
        render(scene,name,out/f'matte-{i}.png')
    return dict(original_bounds=[list(lo),list(hi)],scale=1/size,
                meshes=sum(o.type=='MESH' for o in models),packed=sum(bool(i.packed_file) for i in bpy.data.images))


out=Path(sys.argv[-1])
(out/'stage.json').write_text(json.dumps(stage(json.loads((out/'job.json').read_text()),out)))
