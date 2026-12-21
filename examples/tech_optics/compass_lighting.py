"""Native material-rich compass study: fixed views, three reversible light placements."""
import hashlib
import json
import math
from pathlib import Path
import sys
import time

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from studio3d.reflection_strip import plan

OUT=Path(sys.argv[sys.argv.index('--')+1]).resolve()
if not bpy.app.background or bpy.data.filepath:
    raise ValueError('Use a fresh factory background process')
OUT.mkdir(parents=True,exist_ok=False)
W,H=432,324
scene=bpy.data.scenes.new('1928 reflector survey compass')
bpy.context.window.scene=scene
scene.render.engine='CYCLES'
scene.cycles.device='CPU'
scene.cycles.samples=72
scene.cycles.max_bounces=7
scene.cycles.transmission_bounces=5
scene.cycles.use_denoising=True
scene.cycles.use_adaptive_sampling=True
scene.cycles.adaptive_threshold=.015
scene.cycles.seed=390
scene.render.resolution_x,scene.render.resolution_y=W,H
scene.render.resolution_percentage=100
scene.render.threads_mode='FIXED'
scene.render.threads=2
scene.render.image_settings.file_format='PNG'
scene.render.image_settings.color_mode='RGB'
scene.render.image_settings.color_depth='8'
scene.view_settings.view_transform='AgX'
scene.view_settings.exposure=.15
scene.world=bpy.data.worlds.new('Charcoal studio')
scene.world.use_nodes=True
scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value=.045


def paint(name,a,b=None,*,metal=0.,rough=.43,grain=60.,relief=.002,tint=None):
    material=bpy.data.materials.new(name)
    material.use_nodes=True
    n=material.node_tree.nodes
    l=material.node_tree.links
    p=n.get('Principled BSDF')
    p.inputs['Base Color'].default_value=(*a,1)
    p.inputs['Metallic'].default_value=metal
    p.inputs['Roughness'].default_value=rough
    if b:
        source=n.new('ShaderNodeTexCoord')
        v=source.outputs['Object']
        if tint:
            stretch=n.new('ShaderNodeVectorMath')
            stretch.operation='MULTIPLY'
            stretch.inputs[1].default_value=tint
            l.new(v,stretch.inputs[0])
            v=stretch.outputs[0]
        broad=n.new('ShaderNodeTexNoise')
        broad.inputs['Scale'].default_value=grain
        broad.inputs['Detail'].default_value=4.
        l.new(v,broad.inputs['Vector'])
        colors=n.new('ShaderNodeValToRGB')
        colors.color_ramp.elements[0].position=.24
        colors.color_ramp.elements[0].color=(*a,1)
        colors.color_ramp.elements[1].position=.78
        colors.color_ramp.elements[1].color=(*b,1)
        l.new(broad.outputs['Fac'],colors.inputs[0])
        l.new(colors.outputs[0],p.inputs['Base Color'])
        fine=n.new('ShaderNodeTexNoise')
        fine.inputs['Scale'].default_value=grain*4.
        fine.inputs['Detail'].default_value=2.
        l.new(v,fine.inputs['Vector'])
        bump=n.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value=.23
        bump.inputs['Distance'].default_value=relief
        l.new(fine.outputs['Fac'],bump.inputs['Height'])
        l.new(bump.outputs['Normal'],p.inputs['Normal'])
    return material


brass=paint('Brass - flat satin lathe, oxidized valleys',(.19,.076,.021),(.55,.32,.115),
            metal=.88,rough=.26,grain=42.,relief=.0007,tint=(1.8,1.8,10.))
bright=paint('Chamfer - polished tarnished bronze',(.32,.14,.051),(.67,.43,.20),
             metal=.92,rough=.18,grain=46.,relief=.00022,tint=(2.,2.,12.))
black=paint('Knurled dark bronze',(.047,.025,.014),(.18,.099,.047),
            metal=.69,rough=.39,grain=34.,relief=.001)
dial=paint('Matte navy fired dial',(.010,.027,.037),(.026,.054,.068),rough=.56,grain=63.,relief=.0006)
aged=paint('Slightly warm aged ink',(.60,.53,.34),(.89,.82,.62),rough=.57,grain=45.,relief=.00035)
rust=paint('Vermilion needle paint',(.37,.062,.026),(.58,.099,.031),rough=.53,grain=51.,relief=.00023)
leather=paint('Waxed saddle leather',(.029,.014,.009),(.096,.039,.017),rough=.47,grain=31.,
              relief=.0022,tint=(1.1,.74,1.))
cloth=paint('Charcoal slate textile',(.032,.036,.039),(.052,.057,.060),rough=.77,grain=118.,
            relief=.002,tint=(1.4,.86,1.))
groove=paint('Burnished notch shadow',(.018,.013,.010),rough=.61,metal=.34)
glass=paint('Closed optical glass',(.96,.99,.98),rough=.037)
gb=glass.node_tree.nodes.get('Principled BSDF')
gb.inputs['Transmission Weight'].default_value=1.
gb.inputs['IOR'].default_value=1.48


def mesh(name,verts,faces,mats,ids=None,smooth=False):
    data=bpy.data.meshes.new(name)
    data.from_pydata(verts,[],faces)
    data.update()
    for m in mats: data.materials.append(m)
    for i,poly in enumerate(data.polygons):
        if ids: poly.material_index=ids[i]
        poly.use_smooth=smooth
    o=bpy.data.objects.new(name,data)
    scene.collection.objects.link(o)
    return o


def lathe(name,profile,mats,material_map=None,sides=160,end_caps=False):
    verts=[(r*math.cos(i*math.tau/sides),r*math.sin(i*math.tau/sides),z)
           for r,z in profile for i in range(sides)]
    quads=[]
    ids=[]
    for j in range(len(profile)-1):
        for i in range(sides):
            k=(i+1)%sides
            quads.append((j*sides+i,j*sides+k,(j+1)*sides+k,(j+1)*sides+i))
            ids.append(material_map[j] if material_map else 0)
    if end_caps:
        quads.extend((tuple(reversed(range(sides))),tuple(range(len(verts)-sides,len(verts)))))
        ids.extend((0,0))
    o=mesh(name,verts,quads,mats,ids,True)
    if end_caps:
        for poly in list(o.data.polygons)[-2:]: poly.use_smooth=False
    return o


def curve(name,points,depth,mat):
    c=bpy.data.curves.new(name,'CURVE')
    c.dimensions='3D'
    c.bevel_depth,c.bevel_resolution=depth,2
    q=c.splines.new('POLY')
    q.points.add(len(points)-1)
    for p,xyz in zip(q.points,points,strict=True):
        p.co=(*xyz,1.)
    c.materials.append(mat)
    obj=bpy.data.objects.new(name,c)
    scene.collection.objects.link(obj)
    return obj


def ring(name,r,z,depth,mat):
    return curve(name,[(r*math.cos(a*math.tau/180),r*math.sin(a*math.tau/180),z)
                       for a in range(181)],depth,mat)


def text(body,x,y,size,mat=aged,z=.208):
    c=bpy.data.curves.new('Print '+body,'FONT')
    c.body,c.size,c.align_x,c.align_y=body,size,'CENTER','CENTER'
    c.extrude=.00035
    c.materials.append(mat)
    o=bpy.data.objects.new('Dial / '+body,c)
    scene.collection.objects.link(o)
    o.location=(x,y,z)
    return o


def cuboid(name,center,dimensions,material,bevel):
    bpy.ops.mesh.primitive_cube_add(size=1,location=center)
    o=bpy.context.object
    o.name,o.dimensions=name,dimensions
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    if bevel:
        b=o.modifiers.new('Rounded edge','BEVEL')
        b.width,b.segments=bevel,4
    o.data.materials.append(material)
    return o


cuboid('Charcoal workbench',(0,0,-.05),(200,200,.10),cloth,.002)
pad=cuboid('Soft cut backing leather',(-.03,.02,.030),(1.24,.95,.060),leather,.037)
pad.rotation_euler.z=.22
for y in (-.393,.433):
    for i in range(33):
        x=-.591+i*.036
        ca,sa=math.cos(.22),math.sin(.22)
        pts=[(q*ca-y*sa-.03,q*sa+y*ca,.0606+(0.0015 if j else 0))
             for j,q in enumerate((x,x+.015,x+.024))]
        curve('Leather saddle stitch',pts,.0019,aged)

lathe('Compass casing and stepped lip',
      [(.426,.056),(.44,.059),(.462,.079),(.471,.098),(.471,.151),
       (.461,.170),(.468,.183),(.468,.196),(.447,.219),(.422,.230),
       (.393,.229),(.384,.216),(.379,.207)], [brass,black,bright],
       [1,0,0,1,1,1,0,2,2,2,0,0])
lathe('Dial plate',[(.378,.188),(.378,.205)],[dial],end_caps=True)
lathe('Nominal optical element',[(.387,.220),(.387,.225),(.379,.230)],[glass],end_caps=True)
ring('Hairline inner notch',.3805,.224,.0018,groove)
ring('Tool witness line',.454,.207,.0011,groove)
ring('Inner printed circles one',.327,.206,.001,aged)
ring('Inner printed circles two',.297,.206,.0007,aged)

verts,faces=[],[]
for i in range(144):
    a=math.tau*i/144
    j=len(verts)
    # Slightly trapezoid castellations cut from one editable annulus mesh.
    for z in (.104,.143):
        for radius,angle in [(.471,a-.009),(.481,a-.003),(.481,a+.003),(.471,a+.009)]:
            verts.append((radius*math.cos(angle),radius*math.sin(angle),z))
    faces.extend(tuple(j+k for k in f) for f in [(0,3,2,1),(4,5,6,7),(0,1,5,4),
               (1,2,6,5),(2,3,7,6),(3,0,4,7)])
mesh('Machined knurl - edit annulus',verts,faces,[brass])
for i in range(72):
    a=math.tau*i/72
    radius=.357
    inset=.324 if i%6==0 else (.336 if i%3==0 else .344)
    curve('Printed graduations',[(inset*math.cos(a),inset*math.sin(a),.2068),
          (radius*math.cos(a),radius*math.sin(a),.2068)],.0013 if i%6==0 else .0008,aged)
for name,x,y in [('N',0,.251),('S',0,-.249),('W',-.249,0),('E',.249,0)]:
    text(name,x,y,.074)
text('FIELD  /  No. 078',0,-.127,.025)
text('MERIDIAN',0,.143,.027)
text('SWISS',0,-.173,.016)
for r in (-1,1):
    a=math.radians(26)
    pts=[(x*math.cos(a)-y*math.sin(a),x*math.sin(a)+y*math.cos(a),.214)
         for x,y in [(0,r*.208),(-.027,0),(0,r*.019),(.027,0)]]
    mesh('Red north needle' if r==1 else 'Alabaster needle',pts,[(0,1,2,3)], [rust if r==1 else aged])
lathe('Satin brass pivot',[(.016,.211),(.018,.215),(.012,.219)],[bright],end_caps=True)
outer=[(.54,.112,.12),(.55,.17,.118),(.51,.238,.118),(.46,.239,.12),(.44,.20,.12)]
curve('Side swing ring',outer,.015,brass)


def make_camera(name,loc,target,lens):
    data=bpy.data.cameras.new(name)
    data.lens=lens
    data.sensor_width=36.
    o=bpy.data.objects.new(name,data)
    scene.collection.objects.link(o)
    o.location=loc
    o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
    return o


hero=make_camera('Matched hero',(1.10,-2.18,1.67),(0,.015,.14),68)
close=make_camera('Matched machining detail',(.83,-1.49,1.00),(.10,-.027,.14),82)
alternate=make_camera('Alternate fixed angle',(-1.69,-1.74,1.84),(.02,.0,.13),68)


def make_lamp(name,loc,target,watts,width,height,rgb):
    data=bpy.data.lights.new(name,'AREA')
    data.shape='RECTANGLE'
    data.energy,data.color,data.size,data.size_y=watts,rgb,width,height
    o=bpy.data.objects.new(name,data)
    scene.collection.objects.link(o)
    o.location=loc
    o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
    return o


key=make_lamp('Editable key / softbox',(0.05,.71,2.02),(0,0,.15),202,1.33,1.40,(1.,.875,.69))
make_lamp('Common restrained bounce',(-1.2,-1.25,1.75),(0,0,.10),48,1.25,1.55,(.78,.86,1.))
make_lamp('Common shoulder edge',(-1.2,1.65,.92),(0,0,.17),55,.54,1.19,(.79,.88,1.))
scene.camera=hero
bpy.context.view_layer.update()
before_matrix=key.matrix_world.copy()
before_dims=(key.data.size,key.data.size_y)
checks={}


def power_plan(point,normal):
    request=dict(version=1,surface_point=list(point),surface_normal=list(normal),eye=list(hero.location),
                 major_axis=[0.,0.,1.],distance_m=1.92,short_deg=13.,long_deg=35.)
    return request,plan(request)


positive_req,positive=power_plan((.416,-.13,.216),(.61,-.18,.775))
negative_req,negative=power_plan((.02,-.07,.230),(0,0,1))


def use_strip(p):
    basis=Matrix(p['basis_xyz']).transposed()
    key.matrix_world=Matrix.Translation(Vector(p['center_m']))@basis.to_4x4()
    key.data.size,key.data.size_y=p['dimensions_m']
    bpy.context.view_layer.update()


def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def save(name):
    file=OUT/(name+'.blend')
    if file.exists(): raise ValueError('Fresh evidence only')
    scene.render.filepath='//compass-render.png'
    bpy.ops.wm.save_as_mainfile(filepath=str(file),copy=True,relative_remap=True,compress=True)
    return sha(file)


def capture(name,camera):
    scene.camera=camera
    bpy.context.view_layer.update()
    begin=time.perf_counter()
    rr=scene.render
    rr.filepath=str(OUT/(name+'.png'))
    bpy.ops.render.render(write_still=True,scene=scene.name)
    # Keep a linear float capture without rendering twice.
    rr.image_settings.file_format='OPEN_EXR'
    rr.image_settings.color_depth='32'
    bpy.data.images['Render Result'].save_render(str(OUT/(name+'.exr')),scene=scene)
    rr.image_settings.file_format='PNG'
    rr.image_settings.color_depth='8'
    return dict(seconds=round(time.perf_counter()-begin,3),camera=camera.name,
                matrix=[list(r) for r in camera.matrix_world], lens_mm=camera.data.lens,
                light_center=list(key.location), light_dimensions=[key.data.size,key.data.size_y],
                sha256={ext:sha(OUT/(name+'.'+ext)) for ext in ('png','exr')})


tracks={'machined lip':(.414,-.136,.220),'south letter':(0.,-.25,.208),
        'field inscription':(0.,-.127,.208),'north letter':(0.,.25,.208),
        'outside air':(0.,-.64,.0)}
rois={}
views={'hero':hero,'close':close,'alternate':alternate}
for view,cam in views.items():
    rois[view]={}
    for name,p in tracks.items():
        p=world_to_camera_view(scene,cam,Vector(p))
        rois[view][name]=(round(p.x*W),round((1-p.y)*H))

hashes={}
for title in ('native','strip','glare'):
    scene.camera=hero
    if title=='native':
        key.matrix_world=before_matrix
        key.data.size,key.data.size_y=before_dims
    else:
        use_strip(positive if title=='strip' else negative)
    hashes[title]=save(title)
    for view,cam in views.items():
        if title=='glare' and view!='hero':
            continue
        name=title+'-'+view
        checks[name]=capture(name,cam)
for name,data in [('strip-request.json',positive_req),('glare-request.json',negative_req),
                  ('setup.json',dict(blender=bpy.app.version_string,engine='Cycles CPU',resolution=[W,H],
                     samples=scene.cycles.samples,threads=2,exposure=scene.view_settings.exposure,
                     transform=scene.view_settings.view_transform,key_watts=key.data.energy,
                     scene_hashes=hashes,captures=checks,measurement_roi_centers=rois,strip_plan=positive,
                     glare_plan=negative))]:
    (OUT/name).write_text(json.dumps(data,indent=2,allow_nan=False)+'\n',encoding='ascii')
