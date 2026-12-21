"""Matched beauty, native readback and continuous camera pass."""
import bpy,sys,time,json
from pathlib import Path
from mathutils import Vector

args=sys.argv[sys.argv.index('--')+1:]
source,dest=map(lambda p:Path(p).resolve(),args[:2])
mode=args[2]
dest.mkdir()
bpy.ops.wm.open_mainfile(filepath=str(source),use_scripts=False,load_ui=False)
s=bpy.context.scene
s.frame_set(34)
obj=s.objects['Bezel']
def shader(o):
    return o.material_slots[0].material.node_tree.nodes.get('Principled BSDF').inputs
def adopt_cpu():
    s.cycles.device='CPU'
    s.render.resolution_x,s.render.resolution_y=1440,960
    s.cycles.samples=48
    s.render.filepath='//North-Sound-'
def inspect():
    def z(o):
        return min((o.matrix_world @ Vector(p)).z for p in o.bound_box)
    return dict(objects=len(s.objects),bezel_metal=shader(obj)['Metallic'].default_value,
                stud_metal=shader(s.objects['Shared stud'])['Metallic'].default_value,
                planes={n:z(s.objects[n]) for n in ['Bezel','Thrown cup','Soft calf','Walnut plank']},
                camera_animation=s.camera.animation_data.action.name,
                packed=[im.name for im in bpy.data.images if im.packed_file])
if mode!='baseline':
    assert shader(obj)['Metallic'].default_value>.5
    assert shader(s.objects['Shared stud'])['Metallic'].default_value==0
if mode=='final':
    adopt_cpu()
    bpy.ops.wm.save_as_mainfile(filepath=str(dest/'North-Sound.blend'))
    before=inspect()
    bpy.ops.wm.open_mainfile(filepath=str(dest/'North-Sound.blend'),use_scripts=False,load_ui=False)
    s=bpy.context.scene
    obj=s.objects['Bezel']
    s.frame_set(34)
    assert inspect()==before
log=inspect()
if 'cpu' not in args:
    prefs=bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type='OPTIX'
    prefs.get_devices()
    for dev in prefs.devices:dev.use=dev.type=='OPTIX'
    if not any(dev.use for dev in prefs.devices):raise RuntimeError('Select CPU fallback')
    s.cycles.device='GPU'
    log['device']=[dev.name for dev in prefs.devices if dev.use]
else:s.cycles.device='CPU'
if mode=='movie':
    samples,width,frames=20,864,range(1,73)
elif mode=='probe':
    samples,width,frames=12,864,[34]
else:
    samples,width,frames=48,1440,[34] if mode=='baseline' else [34,4,69]
s.render.resolution_x,s.render.resolution_y=width,width*2//3
s.cycles.samples=samples
s.render.image_settings.file_format='PNG'
log.update(seed=s.cycles.seed, samples=samples, width=width, transform=s.view_settings.view_transform, times={})
for i in frames:
    s.frame_set(i)
    s.render.filepath=str(dest/f'{i:03}.png')
    t=time.perf_counter()
    bpy.ops.render.render(write_still=True)
    log['times'][i]=time.perf_counter()-t
    (dest/'render.json').write_text(json.dumps(log,indent=2))
