"""Trusted Blender adapter: create editable camera, explicit authoring knots and reusable sampled trajectory."""
import json
from mathutils import Vector
import bpy
from studio3d.cinematic_rail import bake


def create_rail(scene,request,*,name='Studio3D sanctuary tour',activate=False):
    """All points Blender WORLD metres, Z up/Y inland; returns (camera, sampled JSON-compatible rail)."""
    if name in bpy.data.objects:raise ValueError('Named camera already exists: choose new name.')
    samples=bake(request)
    collection=bpy.data.collections.new(name+' | authoring');scene.collection.children.link(collection)
    cam_data=bpy.data.cameras.new(name);cam_data.sensor_width=samples['sensor_mm'];cam_data.sensor_fit='HORIZONTAL'
    cam=bpy.data.objects.new(name,cam_data);collection.objects.link(cam);cam.rotation_mode='QUATERNION'
    cam['scope']='Original authored metric cinematic rail. This is not a recovered scene camera or a navigation route.'
    cam['request']=json.dumps(request,separators=(',',':'))
    prev=None
    for i,s in enumerate(samples['samples']):
        f=i+1;eye=Vector(s['eye']);aim=Vector(s['aim'])
        q=(aim-eye).to_track_quat('-Z','Y')
        if prev is not None:q.make_compatible(prev)
        prev=q.copy();cam.location=eye;cam.rotation_quaternion=q;cam.data.lens=s['lens_mm']
        cam.keyframe_insert(data_path='location',frame=f);cam.keyframe_insert(data_path='rotation_quaternion',frame=f)
        cam.data.keyframe_insert(data_path='lens',frame=f)
    for block in (cam,cam.data):
        for layer in block.animation_data.action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for curve in bag.fcurves:
                        for key in curve.keyframe_points:key.interpolation='LINEAR'
    for index,k in enumerate(request['knots']):
        for field,display in [('eye','PLAIN_AXES'),('aim','SPHERE')]:
            ob=bpy.data.objects.new(f"{name} | {k['id']} {field}",None);collection.objects.link(ob)
            ob.empty_display_type=display;ob.empty_display_size=.1;ob.location=k[field];ob.hide_render=True
            ob['knot']=k['id'];ob['seconds']=k['seconds'];ob['control']=field;ob['lens_mm']=k.get('lens_mm',35)
            ob['note']='Reference handle. Edit camera keys directly or edit original JSON and rebake under a new name.'
    if activate:
        scene.camera=cam;scene.render.fps=samples['fps'];scene.render.fps_base=1
        scene.frame_start=1;scene.frame_end=samples['frames'];scene.frame_set(1)
    return cam,samples
