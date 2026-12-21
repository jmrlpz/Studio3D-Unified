"""Trusted internal Blender builder and independent file reopen. Geometry only from numeric data."""
import sys
import json
import math
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from studio3d.base import read,write,require

out,mode,task=sys.argv[sys.argv.index('--')+1:]
out=Path(out)
spec=read(out/'scene.json')


def material(name,color,roughness=.55):
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    shader=mat.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value=(*color,1)
    shader.inputs['Roughness'].default_value=roughness
    return mat


def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    s.world=bpy.data.worlds.new('Studio')
    s.world.use_nodes=True
    s.world.node_tree.nodes.get('Background').inputs['Color'].default_value=(.045,.055,.073,1)
    s.render.engine='CYCLES'
    s.cycles.samples=8
    s.cycles.seed=19
    s.cycles.use_denoising=True
    s.render.resolution_percentage=100
    s.render.resolution_x=600
    s.render.resolution_y=450
    s.render.image_settings.file_format='PNG'
    s.render.image_settings.color_mode='RGB'
    s.view_settings.view_transform='AgX'
    s.render.fps=24
    s.frame_start,s.frame_end=1,48
    return s


def aim(obj,point):
    obj.rotation_euler=(Vector(point)-obj.location).to_track_quat('-Z','Y').to_euler()


def light(name,pos,target,watts,width,height):
    bpy.ops.object.light_add(type='AREA',location=pos)
    lamp=bpy.context.object
    lamp.name=name
    lamp.data.shape='RECTANGLE'
    lamp.data.energy=watts
    lamp.data.size=width
    lamp.data.size_y=height
    aim(lamp,target)


def surface(z,labels,rgb,camera,collection,mat,parts):
    h,w=z.shape
    y,x=np.mgrid[:h:2,:w:2]
    depth=z[y,x]
    xyz=np.stack(((x-camera['cx'])*depth/camera['fx'],(camera['cy']-y)*depth/camera['fx'],-depth),-1)
    xyz=xyz.reshape(-1,3)
    colors=rgb[y,x].reshape(-1,3)/255.
    colors=np.where(colors<=.04045,colors/12.92,((colors+.055)/1.055)**2.4)
    index=np.arange(depth.size).reshape(depth.shape)
    quads=np.stack((index[:-1,:-1],index[1:,:-1],index[1:,1:],index[:-1,1:]),axis=2).reshape(-1,4)
    faces=np.concatenate((quads[:,[0,1,2]],quads[:,[0,2,3]]))
    tri=depth.ravel()[faces]
    # Avoid curtain geometry across depth jumps. No back faces are inferred.
    ok=(tri.min(1)>0)&(np.ptp(tri,axis=1)<.032*tri.min(1))
    faces=faces[ok]
    regions=labels[y,x].ravel()[faces]
    groups=np.where(regions[:,1]==regions[:,2],regions[:,1],regions[:,0])
    total=0
    for k in np.unique(groups):
        selection=faces[groups==k]
        ids,local=np.unique(selection.ravel(),return_inverse=True)
        name=f'{int(k):02} '+parts[k-1]['role']
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(xyz[ids].tolist(),[],local.reshape(-1,3).tolist())
        mesh.update()
        obj=bpy.data.objects.new(name,mesh)
        collection.objects.link(obj)
        attr=mesh.color_attributes.new(name='Observed',type='FLOAT_COLOR',domain='POINT')
        rgba=np.column_stack((colors[ids],np.ones(len(ids)))).astype('float32')
        attr.data.foreach_set('color',rgba.ravel())
        mesh.materials.append(mat)
        mesh.polygons.foreach_set('use_smooth',np.ones(len(selection),dtype=bool))
        obj['scope']='Visible surface fragment. Color includes capture lighting. No inferred interior.'
        total+=len(selection)
    return total


def stereo(s):
    c=spec['camera']
    w,h=c['width'],c['height']
    s.render.resolution_x=w
    s.render.resolution_y=h
    bpy.ops.object.camera_add(location=(0,0,0))
    cam=s.camera=bpy.context.object
    cam.name='Calibrated left'
    cam.rotation_euler=(0,0,0)
    cam.data.sensor_fit='HORIZONTAL'
    cam.data.lens=c['fx']*cam.data.sensor_width/w
    cam.data.shift_x=(w/2-c['cx']-.5)/w
    cam.data.shift_y=(c['cy']+.5-h/2)/w
    mat=material('Appearance study',(.5,.5,.5))
    tree=mat.node_tree
    vert=tree.nodes.new('ShaderNodeVertexColor')
    vert.layer_name='Observed'
    vert.location=(-600,300)
    tree.links.new(vert.outputs['Color'],tree.nodes.get('Principled BSDF').inputs['Base Color'])
    with np.load(out/'surfaces.npz',allow_pickle=False) as data:
        z=data['depth']
        distance=float(np.median(z[z>0]))
        for field,title in [('initial','First pass'),('depth','Recovered')]:
            cl=bpy.data.collections.new(title)
            s.collection.children.link(cl)
            depth=data[field]
            labels=data['labels'] if field=='depth' else np.ones_like(depth,dtype='uint8')
            parts=spec['parts'] if field=='depth' else [dict(role='raw matching')]
            surface(depth,labels,data['colors'],c,cl,mat,parts)
            cl.hide_render=cl.hide_viewport=field=='initial'
    # A shallow arc tests disocclusion while retaining the calibrated starting view.
    target=(0,0,-distance)
    span=distance*w/c['fx']
    for f,dx in [(1,0),(13,-.055),(25,0),(37,.055),(49,0)]:
        cam.location=(dx*span,0,0)
        cam.rotation_euler=(0,math.atan2(dx*span,distance),0)
        cam.keyframe_insert(data_path='location',frame=f)
        cam.keyframe_insert(data_path='rotation_euler',frame=f)
    light('Broad source',(-span,.8*span,-distance+2*span),target,105*span**2,2*span,2*span)
    light('Fill',(.7*span,-.25*span,-distance+1.5*span),target,42*span**2,span,1.6*span)
    s.frame_set(1)


def capture(s,name):
    s.render.filepath=str(out/(name+'.png'))
    bpy.ops.render.render(write_still=True)


def verify(s):
    objects=[obj for obj in s.objects if obj.type=='MESH']
    require(objects and all(len(o.data.polygons)>0 and not o.data.validate() for o in objects),
            'Empty or invalid mesh on fresh reopen')
    records=[dict(name=o.name,faces=len(o.data.polygons),vertices=len(o.data.vertices)) for o in objects]
    if mode=='stereo':
        for title in ('First pass','Recovered'):
            for name in ('First pass','Recovered'):
                cl=bpy.data.collections[name]
                cl.hide_render=cl.hide_viewport=title!=name
            s.frame_set(1)
            bpy.context.view_layer.update()
            capture(s,'before' if title=='First pass' else 'after')
        # Isolate geometry from the captured appearance.
        s.frame_set(13)
        s.view_layers[0].material_override=material('Clay diagnostic',(.5,.5,.5))
        capture(s,'clay')
    else:
        from recovery_flat import verify_flat
        verify_flat(s,objects,capture)
    write(out/'native.json',dict(blender=bpy.app.version_string,meshes=records,
          samples=s.cycles.samples,projection=s.camera.data.type,seed=s.cycles.seed))


def guides(s):
    s.frame_end=len(spec['track'])
    s.render.resolution_x,s.render.resolution_y=spec['width'],spec['height']
    bpy.ops.object.camera_add(location=(0,0,2))
    s.camera=bpy.context.object
    s.camera.rotation_euler=(0,0,0)
    s.camera.data.type='ORTHO'
    s.camera.data.ortho_scale=max(spec['width'],spec['height'])/spec['width']
    obj=None
    for row in spec['track']:
        f=row['frame']+1
        if row['event']=='discontinuity' or 'xy' not in row:obj=None
        if 'xy' not in row:continue
        if obj is None:
            bpy.ops.object.empty_add(type='CIRCLE',radius=.025)
            obj=bpy.context.object
            obj.name=f'Track from {f}'
            obj['first']=f
        x,y=row['xy']
        obj.location=(x/spec['width']-.5,(spec['height']/2-y)/spec['width'],0)
        obj['last']=f
        obj.keyframe_insert(data_path='location',frame=f)
    for o in s.objects:
        if o.type=='EMPTY':
            for f,v in [(0,True),(o['first'],False),(o['last']+1,True)]:
                o.hide_viewport=v
                o.keyframe_insert(data_path='hide_viewport',frame=f)
    s.frame_set(1)


def verify_guides(s):
    errors=[]
    for row in spec['track']:
        if 'xy' not in row:continue
        f=row['frame']+1
        s.frame_set(f)
        o=next(o for o in s.objects if o.type=='EMPTY' and o['first']<=f<=o['last'])
        x,y=row['xy']
        errors.append(math.hypot((o.location.x+.5)*spec['width']-x,spec['height']/2-o.location.y*spec['width']-y))
    require(max(errors)<.01,'Guide drift')
    write(out/'native.json',dict(keys=len(errors),reopen_max_px=max(errors),time='frame index only, source timestamps in timeline.json'))


if task=='build':
    scene=setup()
    if mode=='tracks':
        sys.path.insert(0,str(Path(__file__).resolve().parent))
        from motion_guides import create_guides
        create_guides(scene,spec)
    elif mode=='motion':
        guides(scene)
    elif mode=='stereo':
        stereo(scene)
    else:
        sys.path.insert(0,str(Path(__file__).resolve().parent))
        from recovery_flat import build_flat
        build_flat(scene,spec,material,light,aim)
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'study.blend'))
elif task=='verify':
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    bpy.ops.wm.open_mainfile(filepath=str(out/'study.blend'),use_scripts=False,load_ui=False)
    if mode=='tracks':
        from motion_guides import inspect_guides
        write(out/'native.json',inspect_guides(bpy.context.scene,spec))
    elif mode=='motion':verify_guides(bpy.context.scene)
    else:verify(bpy.context.scene)
else:
    raise ValueError('Unknown stage')
