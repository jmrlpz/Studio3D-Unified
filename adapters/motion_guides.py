"""Create independently keyed screen-plane guides per contiguous observation segment. Blender only."""
import math
import bpy


def setup(scene,spec):
    scene.render.fps=24
    scene.render.fps_base=1.0
    scene.frame_start=1
    scene.frame_end=math.ceil(1+scene.render.fps*spec['track'][-1]['seconds'])
    scene.render.resolution_x,scene.render.resolution_y=spec['width'],spec['height']
    bpy.ops.object.camera_add(location=(0,0,2))
    scene.camera=bpy.context.object;scene.camera.rotation_euler=(0,0,0)
    scene.camera.data.type='ORTHO';scene.camera.data.ortho_scale=max(spec['width'],spec['height'])/spec['width']
    return scene.render.fps


def create_guides(scene,spec):
    fps=setup(scene,spec)
    for key in spec['anchors']:
        obj=None; last_shot=None; end=scene.frame_end+1.
        for row in spec['track']+[{'seconds':(end-1)/fps,'shot':-1,'observations':{key:{}}}]:
            f=1+row['seconds']*fps; observation=row['observations'][key]
            if obj is not None and (row['shot']!=last_shot or 'xy' not in observation):
                obj['stop']=f
                obj.hide_viewport=True;obj.keyframe_insert(data_path='hide_viewport',frame=f);obj=None
            if 'xy' not in observation:continue
            if obj is None:
                bpy.ops.object.empty_add(type='CIRCLE',radius=.018)
                obj=bpy.context.object;obj.name=f'{key} | shot {row["shot"]+1} | source {row["frame"]}'
                obj['subject']=key;obj['first']=f;obj['shot']=row['shot']
                obj.hide_viewport=True;obj.keyframe_insert(data_path='hide_viewport',frame=0)
                obj.hide_viewport=False;obj.keyframe_insert(data_path='hide_viewport',frame=f)
            x,y=observation['xy']
            obj.location=(x/spec['width']-.5,(spec['height']/2-y)/spec['width'],0)
            obj.keyframe_insert(data_path='location',frame=f)
            last_shot=row['shot']
    # Avoid bezier overshoot between actual observations.
    for obj in scene.objects:
        if obj.type!='EMPTY':continue
        action=obj.animation_data.action
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for curve in bag.fcurves:
                        for key in curve.keyframe_points:
                            key.interpolation='CONSTANT' if curve.data_path=='hide_viewport' else 'LINEAR'
    scene.frame_set(1)


def inspect_guides(scene,spec):
    errors=[]; vis=0; hidden=0; fps=scene.render.fps/scene.render.fps_base
    # Small positive epsilon ensures serialized key times round to the intended side of a visibility step.
    for row in spec['track']:
        f=1+row['seconds']*fps
        scene.frame_set(int(f),subframe=min(.9999999,f%1+.00005))
        for k,obs in row['observations'].items():
            real=[o for o in scene.objects if o.type=='EMPTY' and o.get('subject')==k and not o.hide_viewport]
            if 'xy' not in obs:
                if real:raise ValueError('Unsupported visible guide '+k)
                hidden+=1;continue
            if len(real)!=1 or real[0]['shot']!=row['shot']:raise ValueError('Wrong simultaneous guide/shot '+k)
            x,y=obs['xy'];o=real[0]
            err=math.hypot((o.location.x+.5)*spec['width']-x,spec['height']/2-o.location.y*spec['width']-y)
            errors.append(err);vis+=1
    if not errors or max(errors)>.02:raise ValueError('Timestamped guide reprojection drift')
    scene.frame_set(1)
    return dict(reopen_max_px=max(errors),observed=vis,unsupported_hidden=hidden,segments=sum(o.type=='EMPTY' for o in scene.objects),
                fps=fps,first_pts=spec['first_tick'],source_time_base=spec['time_base'],time='source PTS as fractional Blender frames',
                scope='Editable 2D guide segments, no interpolated hidden frames and no claimed metric camera motion.')
