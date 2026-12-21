"""Trusted local engineering fixture. Run Blender --background --factory-startup --disable-autoexec
--threads 2 --python-exit-code 2 --python native_study.py -- CAPTUREDIR MODE ASSETDIR.
Capture and independent held-view rendering do not import inference code or target masks."""
import sys, math, json, hashlib
from pathlib import Path
import bpy
from mathutils import Vector
root=Path(__file__).resolve().parents[2];sys.path.insert(0,str(root))
out,mode,source,*rest=sys.argv[sys.argv.index('--')+1:];out=Path(out).resolve();out.mkdir(exist_ok=True,parents=True)
source=Path(source).resolve()
R=288
# Map extent taken from licensed scan width, not guessed from appearance.
s=float((source/'metric-width.txt').read_text()) if (source/'metric-width.txt').exists() else .9375
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene;scene.render.engine='CYCLES';scene.cycles.device='CPU';scene.cycles.samples=4
scene.cycles.use_denoising=False;scene.cycles.max_bounces=1;scene.cycles.diffuse_bounces=0
scene.cycles.transparent_max_bounces=0;scene.render.threads_mode='FIXED';scene.render.threads=2
scene.render.resolution_x=R;scene.render.resolution_y=R;scene.render.resolution_percentage=100
scene.view_settings.view_transform='Standard';scene.view_settings.look='None';scene.view_settings.exposure=0;scene.view_settings.gamma=1
scene.world=bpy.data.worlds.new('Dark stage');scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value=0
scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGB';scene.render.image_settings.color_depth='8'
scene.render.image_settings.compression=15;scene.render.film_transparent=False
scene.cycles.filter_width=.65
def mat(name,c):
    m=bpy.data.materials.new(name);m.use_nodes=True;nt=m.node_tree;bs=nt.nodes['Principled BSDF']
    bs.inputs['Roughness'].default_value=.78;bs.inputs['IOR'].default_value=1.0;bs.inputs['Base Color'].default_value=(*c,1)
    return m,nt,bs
def plane(name,size,loc,m):
    bpy.ops.mesh.primitive_plane_add(size=size,location=loc);o=bpy.context.object;o.name=name;o.data.materials.append(m);return o
true,nt,bs=mat('Scanned stone, ground truth only',(.3,.28,.23))
for nm,p in [('diffuse',source/'truth-diffuse.png'),('normal',source/'truth-normal.png')]:
    t=nt.nodes.new('ShaderNodeTexImage');t.image=bpy.data.images.load(str(p));t.image.colorspace_settings.name='sRGB' if nm=='diffuse' else 'Non-Color';t.image.pack()
    if nm=='normal':
        n=nt.nodes.new('ShaderNodeNormalMap');nt.links.new(t.outputs[0],n.inputs['Color']);nt.links.new(n.outputs[0],bs.inputs['Normal'])
    else:nt.links.new(t.outputs[0],bs.inputs['Base Color'])
subject=plane('Metric stone witness',1,(0,0,0),true)
neutral,_,_=mat('18 percent Lambert calibration',(.18,)*3);plane('Fixed coplanar neutral',.045,(-.53,.48,0),neutral)
obs=[]
for j,(x,y,z,width,length,rot) in enumerate([(-.11,.11,.17,.058,.72,-.41),(.21,-.14,.23,.034,.48,1.21)]):
    bpy.ops.mesh.primitive_cube_add(size=1,location=(x,y,z));o=bpy.context.object;o.name='Shadow flag '+str(j)
    o.scale=(width,length,.022);o.rotation_euler.z=rot;o.visible_camera=False;obs.append(o)
    m,_,_=mat('Black flag',(.008,)*3);o.data.materials.append(m)
data=bpy.data.cameras.new('Metric orthocam');cam=bpy.data.objects.new('Locked camera',data);scene.collection.objects.link(cam);scene.camera=cam
cam.location=(0,0,2);cam.rotation_euler=(0,0,0);data.type='ORTHO';data.ortho_scale=1.125*s
for ob in [subject, bpy.data.objects['Fixed coplanar neutral'], *obs]:
    ob.location*=s;ob.scale*=s
cam.location*=s
sun=bpy.data.lights.new('Calibrated sun','SUN');lamp=bpy.data.objects.new('Calibrated sun',sun);scene.collection.objects.link(lamp);sun.angle=math.radians(.25)
def tune(d,k=0):
    d=Vector(d).normalized();lamp.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler();sun.energy=2.5*(.9+.12*(k%3));sun.color=[(1,.93,.85),(.93,1,.99),(.94,.91,1)][k%3];return list(d)
def shot(name):
    scene.render.filepath=str(out/(name+'.png'));bpy.ops.render.render(write_still=True)
if mode=='capture':
    if (out/'capture.json').exists():raise RuntimeError('Do not overwrite a capture set')
    fs=[];dirs=[(.93,.20,.72),(-.81,.41,.8),(.39,1.1,.82),(-.44,-.9,.63),(.89,-.72,.68),(-.9,-.5,.8),(-.21,.92,1.35),(.16,-.28,1.2)]
    for i,d in enumerate(dirs):
        v=tune(d,i);name=f'input-{i}';shot(name)
        ident=hashlib.sha256(repr(([r[:] for r in cam.matrix_world],cam.data.ortho_scale,R)).encode()).hexdigest()
        fs.append(dict(image=name+'.png',to_light=v,camera_token=ident))
    # Sample exact complete subject area; six interior chart pixels per dimension.
    evidence=dict(registration={'kind':'fixed-calibrated-rig','evidence':'All source images rendered from the same hashed camera transform, projection and viewport; static fixture.'},frames=fs,roi=[16,16,272,272],reference_box=[6,18,11,23],size_metres=[s,s],neutral_reflectance_linear=[.18]*3,encoding='sRGB',response='linear-exposure-no-tone-map')
    (out/'capture.json').write_text(json.dumps(evidence,indent=2))
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'Capture-native.blend'),compress=True)
elif mode in ('true','naive','fit','least'):
    if mode!='true':
        if mode=='naive':
            m,t,b=mat('One appearance map; roughness prior',(.18,)*3);im=t.nodes.new('ShaderNodeTexImage');im.image=bpy.data.images.load(str(out.parent/'naive.png'));im.image.pack();t.links.new(im.outputs[0],b.inputs['Base Color'])
        else:
            from adapters.plate_material import build_plate_material
            m=build_plate_material(out.parent/mode,roughness_prior=.78,fallback_linear=(.18,.17,.15));m.node_tree.nodes['Principled BSDF'].inputs['IOR'].default_value=1
        subject.data.materials[0]=m
    for o in obs:o.hide_render=True
    for name,vec,view in [('held-left',(-1.02,.81,.48),False),('held-rake',(.94,.25,.32),False),('held-quarter',(.27,-.94,.65),True)]:
        tune(vec,1);cam.location=Vector((.69,-.84,1.63) if view else (0,0,2))*s
        cam.rotation_euler=((Vector((0,0,0))-cam.location).to_track_quat('-Z','Y').to_euler()) if view else (0,0,0)
        shot(name)
    if mode=='fit':
        # Remove all unreachable test-control datablocks, including source maps; keep no scratch links.
        for o in obs:bpy.data.objects.remove(o,do_unlink=True)
        bpy.data.orphans_purge(do_recursive=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(out/'Editable-observed-stone.blend'),compress=True)
else:raise RuntimeError('Unknown mode')

