"""Inspect closed master/runtime and optional cross-subsystem stack; no source scene changes."""
from pathlib import Path
import argparse,json,math,sys
import bpy
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'adapters')]
from coastal_section_native import observed_surface
ap=argparse.ArgumentParser();ap.add_argument('--src',required=True);ap.add_argument('--out',required=True);ap.add_argument('--plate');ap.add_argument('--material-worktree');ap.add_argument('--mode',choices=('readback','flat','smooth','plate'),default='readback')
a=ap.parse_args(sys.argv[sys.argv.index('--')+1:]);src=Path(a.src).resolve();out=Path(a.out).resolve();out.mkdir(exist_ok=False,parents=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
if src.suffix=='.glb':
    bpy.ops.import_scene.gltf(filepath=str(src))
else:bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False,use_scripts=False)
ob=next(o for o in bpy.context.scene.objects if o.name.startswith('ENV.FracturedCoastalFoundation'))
# glTF import may leave local basis rotated; use evaluated world positions explicitly.
from mathutils.bvhtree import BVHTree
tr=BVHTree.FromPolygons([ob.matrix_world@v.co for v in ob.data.vertices],[p.vertices[:] for p in ob.data.polygons],all_triangles=True)
def h(x,y):
    hit,n,idx,d=tr.ray_cast((x,y,12),(0,0,-1),30)
    return None if hit is None else float(hit[2])
X=[-2.66+5.32*i/44 for i in range(45)];Y=[-5.25+11.35*j/94 for j in range(95)]
vals=[h(x,y) for x in X for y in Y];cvals=[q for q in vals if q is not None]
r=dict(src=src.name,objects=[o.name for o in bpy.context.scene.objects],renderable=[o.name for o in bpy.context.scene.objects if o.type=='MESH'],geology_faces=len(ob.data.polygons),foot_probe=len(vals),misses=vals.count(None),minimum=min(cvals),maximum=max(cvals),UVs=[m.name for m in ob.data.uv_layers])
if a.mode!='readback':
    scene=bpy.context.scene;cam=scene.camera;cam.location=(-4.5,-7.,-.95);cam.rotation_euler=(Vector((-.25,-2.75,-1.22))-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.lens=42
    if a.mode in ('smooth','plate'):
        for p in ob.data.polygons:p.use_smooth=True
        ob.data.set_sharp_from_angle(angle=math.radians(32.))
    if a.mode=='plate':
        sys.path.insert(0,str(Path(a.material_worktree).resolve()/'adapters'))
        from plate_material import build_plate_material
        mat=build_plate_material(a.plate,name='Observed stack dry-rock diagnostic',roughness_prior=.78,uv_metres=True)
        ob.data.materials[0]=mat;r['plate_prior']="Unobserved roughness 0.78. Highly repetitive regular patch raw binding is a diagnostic, not site lithology."
    scene.render.engine='CYCLES';scene.cycles.device='CPU';scene.cycles.samples=12;scene.render.threads_mode="FIXED";scene.render.threads=1
    scene.render.filepath=str(out/'shore.png');bpy.ops.render.render(write_still=True)
    if a.mode=='plate':
        bpy.context.preferences.filepaths.save_version=0;bpy.ops.wm.save_as_mainfile(filepath=str(out/'plate-on-coast.blend'),compress=True)
(out/'readback.json').write_text(json.dumps(r,indent=2));print('NATIVE_READBACK',r)
