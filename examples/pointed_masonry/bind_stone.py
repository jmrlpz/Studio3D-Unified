"""Bind a trusted measured plate to a new native master or runtime derivative; original unchanged.
Blender -b --disable-autoexec -P THIS -- SOURCE.blend FIT_DIR FRESH_OUT MODE MATERIALS_ROOT
"""
import json,sys,hashlib
from pathlib import Path
import bpy
from mathutils import Vector
src,fit,out,mode,modules=sys.argv[sys.argv.index('--')+1:];src,fit,out=map(Path,(src,fit,out))
if mode not in ('native','runtime'):raise ValueError('native or runtime required')
out.mkdir(parents=True,exist_ok=False);sys.path.insert(0,str(Path(modules).resolve()/'adapters'))
from plate_runtime import build_projection_material,make_runtime_plate_derivative
bpy.ops.wm.open_mainfile(filepath=str(src),use_scripts=False,load_ui=False)
m=build_projection_material(fit,out/'observed-color.png',mode='native-box-color' if mode=='native' else 'runtime-uv')
coll=bpy.data.collections['Sanctuary.Masonry'];wh=json.loads((fit/'material.json').read_text())['size_metres']
ntri=0
for obj in coll.objects:
    if mode=='runtime': obj.data=make_runtime_plate_derivative(obj.data,wh)
    obj.data.materials.clear();obj.data.materials.append(m)
    obj.data.calc_loop_triangles();ntri+=len(obj.data.loop_triangles)
bpy.ops.wm.save_as_mainfile(filepath=str(out/'asset.blend'),compress=True)
if mode=='runtime':
    bpy.ops.export_scene.gltf(filepath=str(out/'asset.glb'),export_format='GLB',export_yup=True,export_texcoords=True,
       export_tangents=True,export_animations=False,export_lights=False,export_cameras=False)
bpy.ops.wm.open_mainfile(filepath=str(out/'asset.blend'),use_scripts=False,load_ui=False)
coll=bpy.data.collections['Sanctuary.Masonry']; imgs=[im.name for im in bpy.data.images if im.packed_file]
assert len(imgs)==(1 if mode=='native' else 2)
if mode=='runtime':
    glb=(out/'asset.glb').read_bytes();data=json.loads(glb[20:20+int.from_bytes(glb[12:16],'little')])
    prim=[p for m0 in data['meshes'] for p in m0['primitives']];assert all('TANGENT' in p['attributes'] and len([n for n in p['attributes'] if n.startswith('TEXCOORD')])>=1 for p in prim)
    assert all('bufferView' in i for i in data['images']);assert all('normalTexture' in m0 for m0 in data['materials'])
rec=dict(master_source_sha256=hashlib.file_digest(src.open('rb'),'sha256').hexdigest(),triangles=ntri,
    materials=list({o.data.materials[0].name for o in coll.objects}),size_metres=wh,objects=len(coll.objects),mode=mode,packed_images=imgs)
(out/'reopened.json').write_text(json.dumps(rec,indent=2))
s=bpy.context.scene;s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=10;s.cycles.use_denoising=True;s.cycles.seed=23
s.render.resolution_x,s.render.resolution_y=600,480;s.render.resolution_percentage=100
s.render.threads_mode='FIXED';s.render.threads=2
def aim(o,t):o.rotation_euler=(Vector(t)-o.location).to_track_quat('-Z','Y').to_euler()
l=bpy.data.lights.new('Rake','AREA');l.shape='DISK';l.size=3.2;l.energy=1320
o=bpy.data.objects.new('Rake',l);s.collection.objects.link(o);o.location=(-4,-5,7);aim(o,(0,0,2))
bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.01));floor=bpy.context.object
fm=bpy.data.materials.new('Diagnostic clay ground');fm.diffuse_color=(.23,.23,.23,1);floor.data.materials.append(fm)
camd=bpy.data.cameras.new('Comparison');cam=bpy.data.objects.new('Comparison',camd);s.collection.objects.link(cam);s.camera=cam
for name,pos,to,scale in [('three-quarter',(6,-10,4),(0,.1,2.265),6.552),('rake',(-2.4,-4.1,4.255),(.5,0,3.990),1.85)]:
    cam.location=pos;camd.type='ORTHO';camd.ortho_scale=scale;aim(cam,to);s.render.filepath=str(out/(name+'.png'));bpy.ops.render.render(write_still=True)
