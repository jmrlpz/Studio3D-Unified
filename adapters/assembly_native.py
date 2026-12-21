"""Trusted Blender entrypoint.

-- SPEC_JSON OUT_DIR render|mesh [control|porcelain_readability|scoop_pinchtab]
                                [seated|seated_and_empty]
"""
import hashlib
import json
import math
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from studio3d.assembly_geometry import (
    body_mesh, concave_turns, exterior_samples, insert_mesh, inside_outline,
    kidney_outline, outline_distance, plan_pinchtab, well_mesh,
)


def _object(name,geometry,collection):
    vertices,faces=geometry
    mesh=bpy.data.meshes.new(name+'_mesh')
    mesh.from_pydata(vertices,[],faces)
    mesh.update()
    obj=bpy.data.objects.new(name,mesh)
    collection.objects.link(obj)
    for face in mesh.polygons:
        # Keep planar surfaces legible; curved walls use smooth interpolation.
        face.use_smooth=abs(face.normal.z)<.94
    return obj


def _paint(obj,name,rgba,roughness,coat=0):
    material=bpy.data.materials.new(name)
    material.use_nodes=True
    shader=material.node_tree.nodes['Principled BSDF']
    shader.inputs['Base Color'].default_value=rgba
    shader.inputs['Roughness'].default_value=roughness
    shader.inputs['Coat Weight'].default_value=coat
    obj.data.materials.append(material)


def _camera(s,name,eye,aim,lens):
    data=bpy.data.cameras.new(name)
    data.type='PERSP'
    data.lens=lens
    data.clip_start=.001
    data.clip_end=100
    obj=bpy.data.objects.new(name,data)
    s.collection.objects.link(obj)
    obj.location=eye
    obj.rotation_euler=(Vector(aim)-obj.location).to_track_quat('-Z','Y').to_euler()
    return obj


def _look(s,spec,objects,experiment):
    try:
        from adapters.assembly_look import tune_scene
    except ModuleNotFoundError as exc:
        if exc.name!='adapters.assembly_look':
            raise
    else:
        controls=(tune_scene(s,spec,objects) if experiment=='control'
                  else tune_scene(s,spec,objects,experiment=experiment))
        if s.objects.get('window') is None:
            raise ValueError('Look adapter did not create its named window')
        return controls
    if experiment!='control':
        raise ValueError('Experimental finish requires the trusted assembly look adapter')
    _paint(objects[spec['body']['id']],'Porcelain',(.61,.59,.50,1),.30,.27)
    _paint(objects[spec['insert']['id']],'Celadon',(.20,.34,.27,1),.27,.26)
    world=bpy.data.worlds.new('Cloud sky')
    world.use_nodes=True
    world.node_tree.nodes['Background'].inputs[0].default_value=(.22,.26,.31,1)
    world.node_tree.nodes['Background'].inputs[1].default_value=.38
    s.world=world
    data=bpy.data.lights.new('window','AREA')
    data.energy=13.0
    data.shape='RECTANGLE'
    data.size=.42
    data.size_y=.35
    obj=bpy.data.objects.new('window',data)
    s.collection.objects.link(obj)
    obj.location=(-.32,-.24,.44)
    obj.rotation_euler=(Vector((0,0,.02))-obj.location).to_track_quat('-Z','Y').to_euler()
    return {'recipe':'basic diagnostic lighting pending integrated production look'}


def _evaluated(o,deps):
    ev=o.evaluated_get(deps)
    me=ev.to_mesh()
    vertices=[ev.matrix_world@v.co for v in me.vertices]
    polygons=[tuple(f.vertices) for f in me.polygons]
    bm=bmesh.new()
    bm.from_mesh(me)
    pending=set(bm.verts)
    components=0
    while pending:
        components+=1
        stack=[pending.pop()]
        while stack:
            v=stack.pop()
            for edge in v.link_edges:
                w=edge.other_vert(v)
                if w in pending:
                    pending.remove(w)
                    stack.append(w)
    evidence=dict(id=o.name,components=components,
        bounds_m=[[fn(v[i] for v in vertices) for i in range(3)] for fn in (min,max)],
        vertices=len(vertices), faces=len(polygons),
        open_edges=sum(e.is_boundary for e in bm.edges),
        nonmanifold_edges=sum(not e.is_manifold for e in bm.edges),
        degenerate_faces=sum(f.calc_area()<1e-13 for f in bm.faces))
    bm.free()
    ev.to_mesh_clear()
    return vertices,polygons,evidence


def _tree(points,faces):
    return BVHTree.FromPolygons(points,faces,epsilon=1e-9)


def _stamp(data):
    return hashlib.sha256(json.dumps(data,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def _signature(points,faces):
    cardinal=[tuple(round(float(v),9) for v in p) for p in points]
    return _stamp(dict(vertices=sorted(cardinal),
                       faces=sorted(tuple(sorted(cardinal[i] for i in f)) for f in faces)))


def _outside_witness(original,faces,evaluated,polygons):
    tree=_tree(evaluated,polygons)
    samples=exterior_samples(original,faces)
    maximum=0.
    matched=[]
    for p in samples:
        q,_,_,d=tree.find_nearest(Vector(p))
        if q is None:
            raise ValueError('No evaluated matching exterior surface')
        maximum=max(maximum,float(d))
        # Snap only after establishing a concrete distance margin; digest binds
        # matched sample coordinates, not an unsupported exact surface claim.
        matched.append(p if d<=2e-7 else tuple(q))
    return dict(sample_sha256=_stamp(matched),sample_count=len(samples),max_distance_m=maximum,
                method='base exterior and rim vertices, edge midpoints and face centers; BVH nearest; 0.20 um snap')


def _hull(vertices,z):
    pts=sorted({(float(v.x),float(v.y)) for v in vertices if abs(v.z-z)<5e-7})
    def cross(a,b,c):
        return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    def half(sequence):
        result=[]
        for p in sequence:
            while len(result)>=2 and cross(result[-2],result[-1],p)<=1e-14:
                result.pop()
            result.append(p)
        return result
    hull=half(pts)[:-1]+half(reversed(pts))[:-1]
    area=abs(sum(a[0]*b[1]-a[1]*b[0] for a,b in zip(hull,hull[1:]+hull[:1])))*.5
    span=[max(p[i] for p in pts)-min(p[i] for p in pts) for i in range(2)] if pts else [0,0]
    return dict(plane_z_m=z,contact_vertex_count=len(pts),footprint_span_m=span,
                footprint_area_m2=area,points_m=[[x,y,z] for x,y in hull],
                basis='evaluated_body_contact_vertex_convex_hull')


def _mat4(obj):
    return [list(row) for row in obj.matrix_world]


def _camera_info(obj,aim):
    return dict(position_m=list(obj.location),aim_m=list(aim),matrix_world=_mat4(obj),
                lens_mm=obj.data.lens,clip_m=[obj.data.clip_start,obj.data.clip_end],
                projection=obj.data.type,sensor_mm=[obj.data.sensor_width,obj.data.sensor_height],
                sensor_fit=obj.data.sensor_fit,shift=[obj.data.shift_x,obj.data.shift_y])


def _draft(spec,s,experiment):
    body=spec['body']
    h=body['height_m']
    tray=_object(body['id'],body_mesh(body),s.collection)
    cutters=bpy.data.collections.new('well_cutters')
    s.collection.children.link(cutters)
    for w in spec['wells']:
        cutter=_object(w['id'],well_mesh(w,h),cutters)
        cutter.hide_render=True
        cutter.hide_set(True)
        cutter.display_type='WIRE'
        mod=tray.modifiers.new('Recess '+w['id'],'BOOLEAN')
        mod.operation='DIFFERENCE'
        mod.solver='EXACT'
        mod.object=cutter
    insert=spec['insert']
    well=next(w for w in spec['wells'] if w['id']==insert['well_id'])
    points,faces,prediction=insert_mesh(insert,well,h)
    scoop=_object(insert['id'],(points,faces),s.collection)
    scoop['removable']='Separate mesh; lift or toggle off to expose well'
    scoop['well_id']=well['id']
    feature=None
    if experiment in ('scoop_pinchtab','scoop_access_probe'):
        tab_pts,tab_faces,root,info=plan_pinchtab(insert,well,h)
        operand=_object(insert['id']+'__pinch_profile',(tab_pts,tab_faces),cutters)
        operand.hide_render=True
        operand.hide_set(True)
        operand.display_type='WIRE'
        mod=scoop.modifiers.new('Recessed pinch saddle','BOOLEAN')
        mod.operation='UNION'
        mod.solver='EXACT'
        mod.object=operand
        scoop['studio3d_insert_feature']='scoop_pinchtab'
        operand['studio3d_union_target']=scoop.name
        info['operand']=dict(name=operand.name,hidden_render=operand.hide_render,
             hidden_viewport=operand.hide_get(),linked_to=scoop.name,
             modifier_name=mod.name,operation=mod.operation,solver=mod.solver)
        feature=(root,info)
    return tray,scoop,prediction,points,faces,feature


def _arguments(args):
    if not 3 <= len(args) <= 5:
        raise ValueError('Expected spec path, stage directory, mode and optional exact room tokens')
    src,out,mode=args[:3]
    experiment=args[3] if len(args)>3 else 'control'
    state=args[4] if len(args)>4 else 'seated'
    if mode not in ('render','mesh') or experiment not in ('control','porcelain_readability','scoop_pinchtab','scoop_access_probe'):
        raise ValueError('Unsupported build mode or finish experiment')
    if state not in ('seated','seated_and_empty') or (state=='seated_and_empty' and mode!='render'):
        raise ValueError('Empty-well reference is only an optional render state')
    if experiment=='scoop_access_probe' and mode!='mesh':
        raise ValueError('Access diagnostics must use mesh-only mode')
    return Path(src),Path(out),mode,experiment,state=='seated_and_empty'


def _run(src,out,mode,experiment='control',include_empty=False):
    spec=json.loads(src.read_text(encoding='utf-8-sig'))
    if spec['schema_version']!=1 or spec['kind']!='recessed_plate' or spec['units']!='m':
        raise ValueError('Expected metre-based recessed_plate v1')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    s.unit_settings.system='METRIC'
    s.unit_settings.scale_length=1
    tray,scoop,prediction,original,original_faces,feature=_draft(spec,s,experiment)
    bpy.ops.mesh.primitive_cube_add(size=1,location=(0,0,-.013))
    stage=bpy.context.object
    stage.name='stage'
    stage.scale=(.70,.7,.026)
    _paint(stage,'Matte mineral counter',(.105,.107,.102,1),.63)
    c=spec['cameras']
    hero=_camera(s,'camera_hero',c['hero_m'],c['aim_m'],c['lens_mm'])
    alt=_camera(s,'camera_alternate',c['alternate_m'],c['aim_m'],c['lens_mm'])
    s.camera=hero
    bpy.context.view_layer.update()
    look_experiment='control' if experiment in ('scoop_pinchtab','scoop_access_probe') else experiment
    look=_look(s,spec,{tray.name:tray,scoop.name:scoop,'stage':stage},look_experiment)
    s.render.engine='CYCLES'
    s.cycles.device='CPU'
    s.cycles.samples=24
    s.cycles.use_denoising=False
    s.cycles.use_adaptive_sampling=False
    s.cycles.seed=37
    s.render.threads_mode='FIXED'
    s.render.threads=3
    s.render.resolution_x=256
    s.render.resolution_y=192
    s.render.resolution_percentage=100
    s.render.image_settings.file_format='PNG'
    s.view_settings.view_transform='AgX'
    bpy.context.view_layer.update()
    deps=bpy.context.evaluated_depsgraph_get()
    p,f,body=_evaluated(tray,deps)
    q,g,ins=_evaluated(scoop,deps)
    body['geometry_sha256']=_signature(p,f)
    ins['original_geometry_sha256']=_signature(original,original_faces)
    ins['exterior']=_outside_witness(original,original_faces,q,g)
    ins['geometry_sha256']=_signature(q,g)
    ins['feature']=None
    if feature:
        root,info=feature
        if ins['components']!=1 or ins['nonmanifold_edges'] or ins['degenerate_faces']:
            raise ValueError('Pinch saddle union is not one closed, nondegenerate evaluated scoop')
        if ins['exterior']['max_distance_m']>2e-7:
            raise ValueError('Pinch saddle edited the protected exterior witness surface')
        z0=info['inner_floor_z_m']
        observed=[v.z for v in q if v.z>z0+.0002 and (
            inside_outline((v.x,v.y),root) or outline_distance((v.x,v.y),root)<2e-7)]
        if not observed or abs(max(observed)-info['top_z_m'])>2e-7:
            raise ValueError('Cannot verify evaluated pinch saddle tip')
        old_bounds=[[fn(v[i] for v in original) for i in range(3)] for fn in (min,max)]
        if any(abs(a-b)>2e-7 for x,y in zip(ins['bounds_m'],old_bounds) for a,b in zip(x,y)):
            raise ValueError('Pinch saddle changed the protected exterior bounds')
        info.update(evaluated_top_z_m=max(observed),evaluated_sample_vertices=len(observed),
                    evaluated_headroom_m=ins['bounds_m'][1][2]-max(observed))
        ins['feature']=info
    body['support']=_hull(p,body['bounds_m'][0][2])
    solid=_tree(p,f)
    depth=[]
    top=spec['body']['height_m']
    for w in spec['wells']:
        x,y=w['center_m']
        opening=kidney_outline(w['center_m'],w['size_m'],w['indent'])
        probes=[(x,y),(x-.12*w['size_m'][0],y),(x+.12*w['size_m'][0],y)]
        floors=[]
        for a,b in probes:
            z=solid.ray_cast(Vector((a,b,top+.006)),Vector((0,0,-1)),.075)[0]
            floors.append(None if z is None else float(z.z))
        depth.append(dict(id=w['id'],center_m=[x,y],opening_size_m=w['size_m'],
             concave_turns=concave_turns(opening),contour_basis='draft_kidney_polygon',
             draft_depth_m=w['depth_m'],floor_z_m=floors,
             measured_depth_m=top-max(floors) if all(z is not None for z in floors) else None,
             depth_basis='evaluated_world_downward_rays'))
    separation=top-ins['bounds_m'][0][2]+.0015
    sweep=[]
    for i in range(13):
        dz=separation*i/12
        tested=[v+Vector((0,0,dz)) for v in q]
        sweep.append(dict(dz_m=dz,triangle_overlap_pairs=len(solid.overlap(_tree(tested,g)))))
    ins.update(id=spec['insert']['id'],well_id=spec['insert']['well_id'],
        seat_top_m=ins['bounds_m'][1][2],nominal_clearance_m=spec['insert']['clearance_m'],
        mesh_overlap_pairs=sweep[0]['triangle_overlap_pairs'],
        swept_overlap_pairs=sum(r['triangle_overlap_pairs'] for r in sweep),
        sweep_samples=len(sweep),sweep=sweep,**prediction)
    if feature and (ins['swept_overlap_pairs'] or ins['feature']['evaluated_headroom_m']<.0005):
        raise ValueError('Pinch saddle failed seated/sampled fit or protected rim headroom')
    access=None
    if experiment=='scoop_access_probe':
        from studio3d.assembly_access import plan_access
        from adapters.assembly_access_probe import evaluate_access
        path=plan_access(spec)
        if path.get('status') in ('blocked','refused'):
            raise ValueError(path['reason'])
        access=evaluate_access(path,(p,f,body),(q,g,ins),ins['feature'],src)
    window=s.objects['window']
    bg=s.world.node_tree.nodes.get('Background')
    world=dict(color_linear=list(bg.inputs['Color'].default_value),
               strength=bg.inputs['Strength'].default_value)
    controls=dict(cameras={o.name:_camera_info(o,c['aim_m']) for o in (hero,alt)},
        protected=dict(ids=list(spec['protection']),world=world,
            stage=dict(matrix_world=_mat4(stage), dimensions_m=list(stage.dimensions),
                       materials=[m.name for m in stage.data.materials]),
            window=dict(matrix_world=_mat4(window),type=window.data.type,energy=window.data.energy,
                        shape=window.data.shape,size_m=window.data.size,size_y_m=window.data.size_y,
                        color_linear=list(window.data.color))))
    bpy.ops.object.select_all(action='DESELECT')
    tray.select_set(True)
    bpy.context.view_layer.objects.active=tray
    scoop.hide_render=False
    s['studio3d_assembly_saved_state']='seated'
    s['studio3d_assembly_insert_id']=scoop.name
    # Always write the editable, visibly seated source before preview toggles.
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'assembly.blend'),compress=True)
    views={}
    states=dict(seated=dict(id='seated',source_saved=True,scoop_id=scoop.name,
                           scoop_hide_render=False,captures=[]))
    capture_states={}
    def capture(label,file,cam,state):
        s.camera=cam
        bpy.context.view_layer.update()
        s.render.filepath=str(out/file)
        visibility=scoop.hide_render
        bpy.ops.render.render(write_still=True)
        views[label]=file
        capture_states[label]=dict(state=state,camera_id=cam.name,
            camera=_camera_info(cam,c['aim_m']),scoop_hide_render=visibility,
            frame=s.frame_current)
    if mode=='render':
        for label,cam in [('hero',hero),('alternate',alt)]:
            capture(label,label+'.png',cam,'seated')
            states['seated']['captures'].append(label)
        if include_empty:
            saved_visibility=scoop.hide_render
            try:
                scoop.hide_render=True
                capture('alternate_empty','alternate-empty.png',alt,'empty_well')
            finally:
                scoop.hide_render=saved_visibility
                s.camera=hero
                bpy.context.view_layer.update()
            states['empty_well']=dict(id='empty_well',source_saved=False,scoop_id=scoop.name,
                scoop_hide_render=True,only_changed_property='scoop.hide_render',
                capture='alternate_empty',matched_to='alternate',camera_id=alt.name,
                restored_scoop_visible=not scoop.hide_render)
        else:
            s.camera=hero
    artifact=dict(schema_version=1,units='m',scale_length=s.unit_settings.scale_length,
        coordinates='right-handed Z-up',body=body,wells=depth,insert=ins,
        controls=controls,look=look,views=views,experiment=experiment,states=states,capture_states=capture_states,
        renderer=dict(engine=s.render.engine,device=s.cycles.device,width=s.render.resolution_x,
            height=s.render.resolution_y,samples=s.cycles.samples,seed=s.cycles.seed,
            denoising=s.cycles.use_denoising,adaptive_sampling=s.cycles.use_adaptive_sampling,
            color_transform=s.view_settings.view_transform,exposure=s.view_settings.exposure,
            gamma=s.view_settings.gamma,film_transparent=s.render.film_transparent,
            pixel_aspect=[s.render.pixel_aspect_x,s.render.pixel_aspect_y],frame=s.frame_current),
        limitations=['Profile clearance samples are not a continuous signed clearance proof.',
                     'Discrete static BVH intersections do not certify the full insertion path.',
                     'Measured contact footprint is a flat support proxy, not a rocking simulation.',
                     'Concavity described by draft contour, not a fitted native recess contour.'])
    if access is not None:
        artifact['access']=access
    (out/'measurements.json').write_text(json.dumps(artifact,allow_nan=False,indent=2),encoding='utf8')


if __name__=='__main__':
    _run(*_arguments(sys.argv[sys.argv.index('--')+1:]))
