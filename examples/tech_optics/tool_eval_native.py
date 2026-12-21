"""New authored native fixtures for the Optics acquisition-to-render comparison."""
import hashlib
import json
import math
from pathlib import Path
import sys
import time

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from studio3d.tech_light_evidence import guard_relight

W,H,SAMPLES = 176,132,128
ANCHORS = [(27,23,12,12),(132,30,12,12),(77,99,12,12)]
out,stage,subject = sys.argv[sys.argv.index('--')+1:]
out = Path(out).resolve()
if not bpy.app.background or bpy.data.filepath or subject not in ('clock','kettle'):
    raise ValueError('Use a factory background process and a known synthetic subject')


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def save_json(name,data):
    (out/name).write_text(json.dumps(data,indent=2,allow_nan=False)+'\n',encoding='ascii')


def aim(obj,center):
    obj.rotation_euler=(Vector(center)-obj.location).to_track_quat('-Z','Y').to_euler()


def color(name, rgb, rough=.4, metal=0):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=(*rgb,1)
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    return m


def assigned(name,mat):
    o=bpy.context.object
    o.name=name
    o.data.materials.append(mat)
    return o


def box(name,loc,shape,material,bevel=.025):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc)
    o=assigned(name,material)
    o.dimensions=shape
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    if bevel:
        mod=o.modifiers.new('Worn edge','BEVEL')
        mod.width,mod.segments=bevel,3
    return o


def sphere(name,loc,scale,mat):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32,ring_count=16,location=loc)
    o=assigned(name,mat)
    o.scale=scale
    for p in o.data.polygons: p.use_smooth=True
    return o


def torus(name,loc,radius,minor,axis,material):
    bpy.ops.mesh.primitive_torus_add(major_radius=radius,minor_radius=minor,
        major_segments=48,minor_segments=12,location=loc,rotation=axis)
    o=assigned(name,material)
    for p in o.data.polygons: p.use_smooth=True
    return o


def tube(name, coords, depth, material):
    c=bpy.data.curves.new(name,'CURVE')
    c.dimensions='3D'
    c.bevel_depth,c.bevel_resolution=depth,3
    p=c.splines.new('BEZIER')
    p.bezier_points.add(len(coords)-1)
    for b,v in zip(p.bezier_points,coords,strict=True):
        b.co=v
        b.handle_left_type=b.handle_right_type='AUTO'
    c.materials.append(material)
    o=bpy.data.objects.new(name,c)
    scene.collection.objects.link(o)
    return o


def linked(name,data,loc):
    o=bpy.data.objects.new(name,data)
    scene.collection.objects.link(o)
    o.location=loc
    return o


def camera(name,loc,target):
    d=bpy.data.cameras.new(name)
    d.lens,d.sensor_fit,d.sensor_width=42.,'HORIZONTAL',36.
    o=linked(name,d,loc)
    aim(o,target)
    return o


def lamp(name,loc,target,rgb,size):
    d=bpy.data.lights.new(name,'AREA')
    d.color,d.shape,d.size=rgb,'DISK',size
    o=linked(name,d,loc)
    aim(o,target)
    return o


def point_marks(cam):
    bpy.context.view_layer.update()
    d=1.5
    fx=W*cam.data.lens/cam.data.sensor_width
    pigment=bpy.data.materials.new('Emission witness')
    pigment.use_nodes=True
    n=pigment.node_tree.nodes
    node=n.new('ShaderNodeEmission')
    node.inputs['Color'].default_value=(.85,.85,.85,1)
    pigment.node_tree.links.new(node.outputs[0],n['Material Output'].inputs['Surface'])
    local=lambda x,y:cam.matrix_world@Vector(((x-W/2)*d/fx,(H/2-y)*d/fx,-d))
    for number,(x,y,w,h) in enumerate(ANCHORS):
        rng=np.random.default_rng(31+number)
        pts,faces=[],[]
        for row,col in np.argwhere(rng.integers(0,2,(5,5))==1):
            i=len(pts)
            u,v=x+1+col*2,y+1+row*2
            pts.extend((local(u,v),local(u+.2,v+1.8),local(u+1.8,v+1.8),local(u+1.8,v)))
            faces.append((i,i+1,i+2,i+3))
        mesh=bpy.data.meshes.new('Witness mesh')
        mesh.from_pydata(pts,[],faces)
        mesh.materials.append(pigment)
        yield linked('Screen witness '+str(number),mesh,(0,0,0))


def configure():
    scene.render.engine='CYCLES'
    scene.cycles.device='CPU'
    scene.cycles.samples=SAMPLES
    scene.cycles.use_denoising=False
    scene.cycles.use_adaptive_sampling=False
    scene.cycles.max_bounces=3
    scene.render.resolution_x,scene.render.resolution_y=W,H
    scene.render.resolution_percentage=100
    scene.render.threads_mode='FIXED'
    scene.render.threads=2
    scene.view_settings.view_transform='Standard'
    scene.view_settings.exposure=-1.3
    scene.render.image_settings.color_mode='RGB'
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_depth='8'


def settings(gains):
    for lamp_,g,p in zip(lamps,gains,powers,strict=True):
        lamp_.data.energy=float(g)*p


def capture(name,cam,gains,seed=101,hdr=True):
    begin=time.monotonic()
    scene.camera=cam
    settings(gains)
    scene.cycles.seed=seed
    r=scene.render
    r.image_settings.file_format='PNG'
    r.image_settings.color_depth='8'
    r.filepath=str(out/(name+'.png'))
    bpy.ops.render.render(write_still=True,scene=scene.name)
    saved=[name+'.png']
    if hdr:
        r.image_settings.file_format='OPEN_EXR'
        r.image_settings.color_depth='32'
        bpy.data.images['Render Result'].save_render(str(out/(name+'.exr')),scene=scene)
        r.image_settings.file_format='PNG'
        r.image_settings.color_depth='8'
        saved.append(name+'.exr')
    return dict(seconds=round(time.monotonic()-begin,3),seed=seed,lens_mm=cam.data.lens,
                shift=[cam.data.shift_x,cam.data.shift_y],camera=cam.name,
                matrix=[list(row) for row in cam.matrix_world],
                files={n:sha(out/n) for n in saved})


source=out/'source.blend'
if stage=='setup':
    out.mkdir(parents=True,exist_ok=False)
    scene=bpy.data.scenes.new('Supplemental optics '+subject)
    bpy.context.window.scene=scene
    configure()
    scene.world=bpy.data.worlds.new('Studio blackout')
    scene.world.use_nodes=True
    scene.world.node_tree.nodes.get('Background').inputs['Strength'].default_value=0.
    wood=color('Walnut end and side grain',(.111,.046,.021),.41)
    graphite=color('Brushed graphite',(.08,.095,.104),.33,.32)
    brass=color('Warm bronze',(.46,.24,.09),.25,.8)
    ceramic=color('Old binding',(.26,.15,.084),.61)
    cream=color('Pale enamel',(.79,.74,.58),.32)
    blue=color('Slate enamel',(.10,.27,.31),.27,.12)
    for n in range(8):
        box('Walnut plank', (0,(n-4)*.44,-.082),(5,.435,.16),wood,.007)
        for j in range(5):
            yy=(n-4)*.44-.18+j*.076
            tube('Fine wood relief',[(-2,yy,-.0011),(-.4,yy+.01,-.0009),
                 (1,yy-.012,-.0014),(2,yy+.002,-.0004)],.0005,ceramic)
    box('Slate plaster backdrop',(0,1.65,1.15),(6,.18,2.5),graphite,.04)
    if subject=='clock':
        box('Clock base',(0,0,.07),(1.11,.43,.14),graphite,.03)
        box('Clock casing',(0,0,.49),(.88,.35,.8),brass,.09)
        sphere('Porcelain dial',(0,-.203,.55),(.315,.05,.315),cream)
        torus('Brass bezel',(0,-.239,.55),.325,.028,(math.pi/2,0,0),brass)
        for i in range(12):
            a=i*math.tau/12
            x,z=.254*math.cos(a),.55+.254*math.sin(a)
            t=box('Index',(x,-.256,z),(.036,.01,.015),graphite,.003)
            t.rotation_euler.y=-a
        tube('Clock hand',[(-.151,-.268,.716),(0,-.276,.55),(.11,-.276,.601)],.011,graphite)
        sphere('Center jewel',(0,-.283,.55),(.025,.014,.025),brass)
        target_gains=[.41,1.65,.22]
        protected_world=(0,-.258,.675)
    else:
        sphere('Enameled kettle',(0,0,.36),(.51,.43,.35),blue)
        torus('Bottom rolled seam',(0,0,.11),.354,.029,(0,0,0),graphite)
        torus('Enamel lid seam',(0,0,.642),.25,.026,(0,0,0),graphite)
        sphere('Lid',(0,0,.655),(.24,.24,.058),blue)
        sphere('Cool touch knob',(0,0,.736),(.084,.084,.039),graphite)
        tube('Bakelite handle',[(-.34,0,.45),(-.59,0,.68),(-.27,0,.92),
             (.06,0,.89),(.36,0,.54)],.037,graphite)
        tube('Upturned nozzle',[(.31,-.02,.22),(.54,-.08,.33),(.75,-.12,.63)],.066,blue)
        sphere('Copper nozzle surround',(.73,-.12,.61),(.074,.074,.055),brass)
        box('Maker badge',(0,-.433,.357),(.20,.022,.071),brass,.018)
        target_gains=[1.63,.36,.65]
        protected_world=(.23,-.342,.474)
    box('Utility notebook',(.74,.44,.09),(.48,.35,.12),ceramic,.025)
    for k in range(4):
        box('Page edge',(.74,.27,.066+k*.015),(.449,.014,.003),cream,.001)
    hero=camera('Matched',(-1.28,-3.73,1.52),(0,0,.44))
    held=camera('Held',(1.74,-3.18,1.88),(0,0,.42))
    lamps=[lamp('Window',(-1.9,-.72,2.41),(0,0,.35),(.57,.77,1),1.25),
           lamp('Practical',(1.42,-.64,1.32),(0,0,.45),(1,.63,.36),.49),
           lamp('Ceiling bounce',(.37,.77,1.92),(0,0,.38),(1,.89,.73),.8)]
    powers=[110.,48.,37.]
    scene.camera=hero
    settings([1,1,1])
    bpy.context.view_layer.update()
    projected=world_to_camera_view(scene,held,Vector(protected_world))
    protected_xy=(round(projected.x*W),H-1-round(projected.y*H))
    bpy.ops.wm.save_as_mainfile(filepath=str(source),copy=True)
    records={}
    for idx,g in enumerate(([0,0,0],[1,0,0],[0,1,0],[0,0,1],[1,1,1],[1,1,1])):
        name=['dark','light-0','light-1','light-2','baseline-hero','hero-noise'][idx]
        records[name]=capture(name,hero,g,seed=111 if idx==5 else 101)
    for name,cam,g in [('target-hero',hero,target_gains),('target-held',held,target_gains),('baseline-held',held,[1,1,1])]:
        records[name]=capture(name,cam,g,seed=103 if cam==held else 101)
    shift=(.028,-.022)
    hero.data.shift_x,hero.data.shift_y=shift
    records['target-shift']=capture('target-shift',hero,target_gains)
    hero.data.shift_x=hero.data.shift_y=0.
    authoring=[o for o in scene.objects]
    list(point_marks(hero))
    for obj in authoring:
        obj.hide_render=obj.type not in ('CAMERA','LIGHT')
    for name,xy,seed in [('witness-baseline',(0,0),125),('witness-target',(0,0),126),('witness-shift',shift,126)]:
        hero.data.shift_x,hero.data.shift_y=xy
        records[name]=capture(name,hero,[0,0,0],seed=seed,hdr=False)
    save_json('setup.json',dict(subject=subject,known_target_gains=target_gains,anchors=ANCHORS,
              shape=[W,H],samples=SAMPLES,threads=2,blender=bpy.app.version_string,engine='CYCLES',
              device='CPU',source_sha256=sha(source),scene_objects=len(authoring),records=records,
              protected=[protected_xy[0]-3,protected_xy[1]-3,7,7]))
elif stage=='apply':
    bpy.ops.wm.open_mainfile(filepath=str(source),use_scripts=False,load_ui=False)
    scene=bpy.context.scene
    configure()
    hero,held=[scene.objects[k] for k in ('Matched','Held')]
    lamps=[scene.objects[k] for k in ('Window','Practical','Ceiling bounce')]
    powers=[obj.data.energy for obj in lamps]
    report=json.loads((out/'proposal.json').read_text(encoding='ascii'))
    setup=json.loads((out/'setup.json').read_text(encoding='ascii'))
    if sha(source)!=setup['source_sha256'] or report['source_sha256']!=setup['source_sha256']:
        raise RuntimeError('Locked source no longer matches')
    records={}
    for c in ('verified','unregistered'):
        gains=report[c]['gains']
        if len(gains)!=3 or not all(type(v) in (int,float) and 0<=v<=2.5 for v in gains):
            raise ValueError('Bad estimated recipe')
        records[c+'-hero']=capture(c+'-hero',hero,gains)
        records[c+'-held']=capture(c+'-held',held,gains,seed=103)
        if c=='verified':
            scene.camera=hero
            dest=out/'verified-derivative.blend'
            if dest.exists(): raise ValueError('Do not overwrite an earlier derivative')
            bpy.ops.wm.save_as_mainfile(filepath=str(dest),copy=True,relative_remap=True)
    bpy.ops.wm.open_mainfile(filepath=str(dest),use_scripts=False,load_ui=False)
    scene=bpy.context.scene
    observed=[scene.objects[k].data.energy for k in ('Window','Practical','Ceiling bounce')]
    desired=[factor*p for factor,p in zip(report['verified']['gains'],powers,strict=True)]
    if not np.allclose(observed,desired,rtol=2e-6) or scene.camera.name!='Matched' or sha(source)!=setup['source_sha256']:
        raise RuntimeError('Editable round-trip did not match the verified recipe')

    def linear(name):
        im=bpy.data.images.load(str(out/(name+'.exr')),check_existing=False)
        data=np.empty(H*W*4,dtype=np.float32)
        im.pixels.foreach_get(data)
        return data.reshape(H,W,4)[::-1,:,:3].copy()

    mask=np.zeros((H,W),dtype=bool)
    mask[H//5:4*H//5,W//5:4*W//5]=True
    x,y,w,h=setup['protected']
    roi=np.zeros_like(mask)
    roi[y:y+h,x:x+w]=True
    args=dict(hero_id='Matched',holdout_id='Held',dark=linear('dark'),
        isolated={key:linear('light-'+str(i)) for i,key in enumerate(('Window','Practical','Ceiling bounce'))},
        repeat_pair=[linear('baseline-hero'),linear('hero-noise')],fit_mask=mask,
        target=linear('target-held'),before=linear('baseline-held'),
        protected={'material emblem':dict(mask=roi,max_mae=.075,max_regression=.02)})
    verdicts={c:guard_relight(**args,after=linear(c+'-held')) for c in ('verified','unregistered')}
    save_json('native-report.json',dict(subject=subject,records=records,guard=verdicts,
         derivative_sha256=sha(dest),reopened_lamp_watts=observed,source_sha256=sha(source),
         reopened_object_count=len(scene.objects),source_preserved=True))
else:
    raise ValueError('Unknown native evaluation stage')
