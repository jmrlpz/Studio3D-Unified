"""Refine from the original compass based on measured multi-view source attribution."""
import hashlib
import json
from pathlib import Path
import sys
import time

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from studio3d.reflection_strip import plan, predict_source_reflection

first,fresh=sys.argv[sys.argv.index('--')+1:]
first,fresh=Path(first).resolve(strict=True),Path(fresh).resolve()
if not bpy.app.background or bpy.data.filepath:
    raise ValueError('Use background startup with autoexec disabled')
fresh.mkdir(parents=True,exist_ok=False)


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def emit(name,data):
    with (fresh/name).open('x',encoding='ascii') as f:
        f.write(json.dumps(data,indent=2,allow_nan=False)+'\n')


source=first/'native.blend'
source_hash=sha(source)
bpy.ops.wm.open_mainfile(filepath=str(source),use_scripts=False,load_ui=False)
s=bpy.context.scene
w,h=s.render.resolution_x,s.render.resolution_y
views={k:s.objects[n] for k,n in [('hero','Matched hero'),('close','Matched machining detail'),
                                 ('alternate','Alternate fixed angle')]}
lamps={o.name:o for o in s.objects if o.type=='LIGHT' and o.data.type=='AREA'}
key=lamps['Editable key / softbox']
shoulder=lamps['Common shoulder edge']
samples={key:[dict(id=key+':'+str(i)+':'+str(j),surface_point=[i*.047,j*.047,.230],
                  surface_normal=[0.,0.,1.],eye=list(camera.location))
                  for i in range(-8,9) for j in range(-8,9) if (.047*i)**2+(.047*j)**2<=.360**2]
                for key,camera in views.items()}


def rectangle(lamp):
    m=lamp.matrix_world
    return dict(center_m=list(m.translation),basis_xyz=[list(r) for r in m.to_3x3().transposed()],
                dimensions_m=[lamp.data.size,lamp.data.size_y])


def risks(r):
    return {view:sum(predict_source_reflection(r,q)['mirror_hit'] is True for q in rays)
            for view,rays in samples.items()}


def report_lights():
    return {key:dict(rectangle(o),glass_rays_hit=risks(rectangle(o)),watts=o.data.energy)
            for key,o in lamps.items()}


before=report_lights()
strips=[((.319,-.309,.221),(.47,-.46,.75)),
        ((.182,-.395,.220),(.274,-.591,.76)),
        ((-.311,-.31,.220),(-.466,-.463,.75))]
plans=[]
for p,n in strips:
    req=dict(version=1,surface_point=list(p),surface_normal=list(n),eye=list(views['hero'].location),
             major_axis=[0.,0.,1.],distance_m=1.92,short_deg=13.,long_deg=35.)
    proposed=plan(req)
    plans.append(dict(request=req,result=proposed,rays_hit=risks(proposed)))
candidate=min(plans,key=lambda p:sum(p['rays_hit'].values()))


def apply_plan(obj,recipe):
    obj.matrix_world=Matrix.Translation(Vector(recipe['center_m']))@Matrix(recipe['basis_xyz']).transposed().to_4x4()
    obj.data.size,obj.data.size_y=recipe['dimensions_m']
    bpy.context.view_layer.update()


apply_plan(key,candidate['result'])
aim=(-.27,-.22,.14)
shoulder_options=[]
for position in [(-1.42,-.39,1.15),(-1.37,-.80,1.04),(-1.26,.05,1.24)]:
    shoulder.location=position
    shoulder.rotation_euler=(Vector(aim)-shoulder.location).to_track_quat('-Z','Y').to_euler()
    bpy.context.view_layer.update()
    shoulder_options.append(dict(position=position,rays_hit=risks(rectangle(shoulder))))
shoulder.location=min(shoulder_options,key=lambda p:sum(p['rays_hit'].values()))['position']
shoulder.rotation_euler=(Vector(aim)-shoulder.location).to_track_quat('-Z','Y').to_euler()
bpy.context.view_layer.update()
after=report_lights()
emit('mirror-risk.json',dict(protected_flat_glass_samples_per_view=len(samples['hero']),
     before=before,after=after,editable=key.name,alternate_key_choices=plans,
     chosen_key=candidate,shoulder_choices=shoulder_options,
     limits='Ideal mirror hits, not roughness, exposure, occlusion, glass transmission or visible quality.'))
emit('request.json',candidate['request'])
emit('protect.json',[rays[len(rays)//2] for rays in samples.values()])
s.camera=views['hero']
s.render.filepath='//compass-render.png'
dest=fresh/'compass-refined.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(dest),copy=True,relative_remap=True,compress=True)
results={}
for name,cam in views.items():
    s.camera=cam
    s.render.filepath=str(fresh/(name+'.png'))
    started=time.perf_counter()
    bpy.ops.render.render(write_still=True,scene=s.name)
    s.render.image_settings.file_format='OPEN_EXR'
    s.render.image_settings.color_depth='32'
    bpy.data.images['Render Result'].save_render(str(fresh/(name+'.exr')),scene=s)
    s.render.image_settings.file_format='PNG'
    s.render.image_settings.color_depth='8'
    results[name]=dict(seconds=round(time.perf_counter()-started,3), camera=cam.name,
                       matrix=[list(v) for v in cam.matrix_world],
                       files={k:sha(fresh/(name+'.'+k)) for k in ('png','exr')})
bpy.ops.wm.open_mainfile(filepath=str(dest),use_scripts=False,load_ui=False)
s=bpy.context.scene
key,shoulder=[s.objects[k] for k in ('Editable key / softbox','Common shoulder edge')]
readback={o.name:dict(rectangle(o),watts=o.data.energy) for o in (key,shoulder)}
if any(readback[o.name]!=dict(rectangle_fields) for o,rectangle_fields in
       [(obj,{k:v for k,v in after[obj.name].items() if k!='glass_rays_hit'}) for obj in (key,shoulder)]):
    # Matrix decomposition/reopen can legitimately differ by float32 ulps.
    for obj in (key,shoulder):
        change=readback[obj.name]
        expected=after[obj.name]
        pairs=[*zip(change['center_m'],expected['center_m']),*zip(change['dimensions_m'],expected['dimensions_m']),
               *[(x,y) for a,b in zip(change['basis_xyz'],expected['basis_xyz']) for x,y in zip(a,b)],
               (change['watts'],expected['watts'])]
        if any(abs(x-y)>1e-5 for x,y in pairs):
            raise RuntimeError('Native lamp readback mismatch')
if sha(source)!=source_hash or s.camera.name!='Matched hero':
    raise RuntimeError('Source preservation or camera changed')
emit('refinement.json',dict(source_sha256=source_hash,refined_sha256=sha(dest),captures=results,
      reopened_lights=readback,unchanged_source=True,blender=bpy.app.version_string,
      resolution=[w,h],samples=s.cycles.samples,threads=s.render.threads,
      camera=s.camera.name,display_transform=s.view_settings.view_transform,exposure=s.view_settings.exposure))
