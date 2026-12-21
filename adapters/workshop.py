"""Create an original static blockout entirely from bounded data."""
import sys,json,math,bpy,bmesh
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
from pathlib import Path
p=Path(sys.argv[-1])
data=json.loads((p/'scene.json').read_text())
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.unit_settings.system='METRIC'
s.world=bpy.data.worlds.new('Sky')
s.world.use_nodes=True
s.world.node_tree.nodes['Background'].inputs[0].default_value=(*data['sky'],1)
s.render.engine='CYCLES'
s.cycles.samples=8
s.cycles.seed=37
s.cycles.use_denoising=True
s.view_settings.view_transform='AgX'
s.render.resolution_percentage=100
s.render.resolution_x,s.render.resolution_y=960,540
s.render.image_settings.file_format='PNG'
def aim(o):
    o.rotation_euler=(Vector(data['look_m'])-o.location).to_track_quat('-Z','Y').to_euler()
def shape(row):
    mesh=bpy.ops.mesh
    typ=row['shape']
    if typ=='box':mesh.primitive_cube_add()
    if typ=='sphere':mesh.primitive_uv_sphere_add(segments=48,ring_count=24)
    if typ=='cylinder':mesh.primitive_cylinder_add(vertices=64)
    if typ=='cone':mesh.primitive_cone_add(vertices=64,radius2=.18)
    if typ=='ring':mesh.primitive_torus_add(major_segments=72,minor_segments=16,major_radius=1,minor_radius=.075)
    obj=bpy.context.object
    obj.name=row['id']
    obj.dimensions=row['size_m']
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    obj.location=row['center_m']
    obj.rotation_euler=[math.radians(v) for v in row['rotation_deg']]
    if typ in ('ring','sphere'):
        for poly in obj.data.polygons:poly.use_smooth=True
    elif row['bevel_m']>0:
        mod=obj.modifiers.new('Rounded edges','BEVEL')
        mod.width=row['bevel_m'];mod.segments=3;mod.harden_normals=True
        obj.modifiers.new('Normals','WEIGHTED_NORMAL')
    m=bpy.data.materials.new(row['id']+' pigment')
    m.use_nodes=True
    shader=m.node_tree.nodes['Principled BSDF']
    for k,v in {'Base Color':(*row['color'],1),'Roughness':row['roughness'],
        'Metallic':row['metallic'],'Emission Color':(*row['color'],1),'Emission Strength':row['glow']}.items():
        shader.inputs[k].default_value=v
    obj.data.materials.append(m)
    return obj
objects={r['id']:shape(r) for r in data['objects']}
bpy.ops.object.light_add(type='AREA',location=data['key_m'])
light=bpy.context.object;light.name='Key light';light.data.energy=1300;light.data.shape='DISK';light.data.size=4
aim(light)
bpy.ops.object.camera_add(location=data['eye_m'])
s.camera=bpy.context.object
s.camera.data.lens=data['lens_mm']
aim(s.camera)
bpy.context.view_layer.update()
deps=bpy.context.evaluated_depsgraph_get()
records={}
for k,o in objects.items():
    ob=o.evaluated_get(deps)
    pts=[ob.matrix_world@v.co for v in ob.data.vertices]
    bm=bmesh.new();bm.from_mesh(ob.data)
    records[k]=dict(bounds=[[op(v[i] for v in pts) for i in range(3)] for op in (min,max)],
        faces=len(bm.faces),open_edges=sum(not edge.is_manifold for edge in bm.edges),
        degenerate=sum(f.calc_area()<1e-11 for f in bm.faces))
    bm.free()
bpy.ops.wm.save_as_mainfile(filepath=str(p/'workshop.blend'),compress=True)
bpy.ops.export_scene.gltf(filepath=str(p/'workshop.glb'),export_format='GLB',export_apply=True,
      export_yup=True,export_cameras=True,export_animations=False)
for key,eye in [('hero',data['eye_m']),('alternate',data['alternate_m'])]:
    s.camera.location=eye;aim(s.camera);bpy.context.view_layer.update()
    for k,o in objects.items():
        uv=[world_to_camera_view(s,s.camera,o.matrix_world@Vector(v)) for v in o.bound_box]
        records[k][key]=[[op(v[i] for v in uv) for i in range(3)] for op in (min,max)]
    s.render.filepath=str(p/(key+'.png'))
    bpy.ops.render.render(write_still=True)
if data['selected_1080']:
    s.camera.location=data['eye_m'];aim(s.camera)
    s.render.resolution_x,s.render.resolution_y=1920,1080
    s.render.filepath=str(p/'delivery.png')
    bpy.ops.render.render(write_still=True)
(p/'bounds.json').write_text(json.dumps(records))
