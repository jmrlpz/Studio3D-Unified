"""Blender-only stages for the first-party ceramic relief bench. No external assets."""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from studio3d.base import digest, read, write, require

HERO='Inspection lens'; WIDE='Bench overview'; PANEL='Curved panel'
SURFACE='Terrace soil'; PROTO='Leaf master'; PLANTS='Grounded plants'; MARK='Brass witness'
MAT='Earthenware glaze'; WIDTH=256; HEIGHT=192
PLINTH='Walnut garden box'; TRIM='Front brass reveal'
SUPPORT=dict(min_cover_m=.02,embed_m=.001,max_lower_m=.20,max_fill_m=.30)


def open_scene(path):
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
    return bpy.context.scene


def save_scene(path):
    require(not path.exists(),'Refusing to overwrite native scene')
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)


def orient(obj,at):
    obj.rotation_euler=(Vector(at)-obj.location).to_track_quat('-Z','Y').to_euler()


def mesh(name,vertices,faces,mat):
    data=bpy.data.meshes.new(name); data.from_pydata(vertices,[],faces); data.update()
    ob=bpy.data.objects.new(name,data); bpy.context.scene.collection.objects.link(ob)
    data.materials.append(mat)
    return ob


def material(name,rgb,rough=.58,metal=0):
    m=bpy.data.materials.new(name); m.diffuse_color=(*rgb,1); m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF'); p.distribution='GGX'
    for k,v in [('Base Color',(*rgb,1)),('Roughness',rough),('Metallic',metal)]:
        p.inputs[k].default_value=v
    return m,p


def block(name,loc,size,mat,bevel=.012):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc)
    ob=bpy.context.object; ob.name=name
    for v in ob.data.vertices:
        v.co=Vector(tuple(a*b for a,b in zip(v.co,size)))
    ob.data.materials.append(mat)
    mod=ob.modifiers.new('Soft milled edge','BEVEL');mod.width=bevel;mod.segments=3
    ob.modifiers.new('Corner normals','WEIGHTED_NORMAL')
    return ob


def lamp(name,loc,at,energy,size,color):
    l=bpy.data.lights.new(name,'AREA'); l.energy=energy;l.shape='DISK';l.size=size;l.color=color
    ob=bpy.data.objects.new(name,l);bpy.context.scene.collection.objects.link(ob);ob.location=loc;orient(ob,at)


def camera(name,loc,at,mm):
    data=bpy.data.cameras.new(name);data.lens=mm;data.sensor_fit='HORIZONTAL';data.sensor_width=36
    cam=bpy.data.objects.new(name,data);bpy.context.scene.collection.objects.link(cam);cam.location=loc;orient(cam,at)
    return cam


def create(root):
    sc=open_scene(ROOT/'examples/tech_geometry/panel.blend')
    sc.name='Ceramic relief bench';sc.unit_settings.system='METRIC';sc.unit_settings.scale_length=1
    sc.render.resolution_x=WIDTH;sc.render.resolution_y=HEIGHT;sc.render.resolution_percentage=100
    sc.render.fps=30;sc.render.fps_base=1;sc.frame_start=1;sc.frame_end=120
    sc.render.engine='CYCLES';sc.cycles.device='CPU';sc.cycles.samples=24;sc.cycles.seed=19
    sc.cycles.use_denoising=False;sc.render.threads_mode='FIXED';sc.render.threads=2
    sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGB'
    sc.view_settings.view_transform='AgX'
    mb=read(ROOT/'examples/tech_materials/request.json')['initial']
    panel=sc.objects[PANEL];glaze,p=material(MAT,mb['base_rgb'],mb['roughness'])
    p.inputs['IOR'].default_value=mb['ior'];panel.data.materials[0]=glaze
    walnut,_=material('Oiled walnut',(.10,.043,.018),.34)
    brass,_=material('Brushed brass',(.43,.26,.074),.28,.84)
    soil,s=material('Granular dark earth',(.056,.036,.018),.9)
    tree=soil.node_tree
    noise=tree.nodes.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=145
    bump=tree.nodes.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.3;bump.inputs['Distance'].default_value=.009
    tree.links.new(noise.outputs['Fac'],bump.inputs['Height']);tree.links.new(bump.outputs['Normal'],s.inputs['Normal'])
    # The grade is an explicit plane; independent four-foot contact can be recomputed after reopen.
    terrain_xy=[(-1.55,-1.05),(1.55,-1.05),(1.55,1.08),(-1.55,1.08)]
    top=[(x,y,soil_z(x,y)) for x,y in terrain_xy]
    # Preserve the real failure for the support operator: level wooden backing pokes
    # through a top-only sloping grade. Do not manually pre-lower the plinth or fill it.
    mesh(SURFACE,top,[(0,1,2,3)],soil)
    block(PLINTH,(0,.015,-.68),(3.19,2.23,.20),walnut,.036)
    block(TRIM,(0,-1.107,-.635),(3.12,.012,.022),brass,.004)
    block('Display foot',(.18,.23,-.495),(1.32,.28,.135),walnut,.026)
    for x in (-.30,.64): block('Ceramic support',(x,.315,-.335),(.055,.065,.32),brass)
    # An actual fixed gauge provides high-frequency detail at the inspection plane.
    nickel,_=material('Satin gauge metal',(.36,.35,.30),.38,.55)
    ink,_=material('Recess dark enamel',(.008,.011,.012),.63)
    block('Witness gauge foot',(-.151,.12,-.414),(.098,.182,.042),brass,.008)
    block('Inspection scale',(-.151,.065,-.121),(.065,.022,.582),nickel,.004)
    marks=[];quads=[]
    for j in range(23):
        z=-.359+j*.022;length=.044 if j%5==0 else (.032 if j%2==0 else .021)
        x=-.181; y=.053;start=len(marks)
        marks.extend([(x,y,z),(x+length,y,z),(x+length,y,z+.004),(x,y,z+.004)])
        quads.append(tuple(range(start,start+4)))
    mesh('Scale divisions',marks,quads,ink)
    backdrop,_=material('Blue-grey studio sweep',(.039,.058,.064),.81)
    floor_z=min(pt[2] for pt in top)-SUPPORT['min_cover_m']-.20
    block('Sweep floor',(0,.4,floor_z-.025),(100,100,.05),backdrop)
    leaf,_=material('Sage leaf',(.115,.205,.073),.53);heart,_=material('Young leaf',(.22,.34,.092),.45)
    verts=[(-.014,-.012,0),(.014,-.012,0),(.014,.012,0),(-.014,.012,0)]
    faces=[(0,1,2,3)]
    for j in range(9):
        phi=j*2.4;dx,dy=math.cos(phi),math.sin(phi)
        h=.115+.012*(j%4); reach=.085+.008*(j%3);w=.016
        i=len(verts)
        verts += [(0,0,.002),(reach*.52*dx-w*dy,reach*.52*dy+w*dx,h*.61),
                  (reach*.47*dx,reach*.47*dy,h*.72),(reach*.52*dx+w*dy,reach*.52*dy-w*dx,h*.61),
                  (reach*dx,reach*dy,h)]
        faces += [(i,i+1,i+2),(i,i+2,i+3),(i+1,i+4,i+2),(i+2,i+4,i+3)]
    proto=mesh(PROTO,verts,faces,leaf);proto.data.materials.append(heart);proto.location=(0,0,-8)
    for face in proto.data.polygons:
        face.material_index=int(face.index>0 and (face.index-1)//4%3==0)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32,ring_count=16,radius=.095,location=(.61,-.28,-.28))
    marker=bpy.context.object;marker.name=MARK;marker.data.materials.append(brass)
    for face in marker.data.polygons:face.use_smooth=True
    focus=Vector((.14,.18,.04));eye=focus+Vector((.18,-1,.12)).normalized()*1.24
    cam=camera(HERO,eye,focus,55);cam.data.dof.use_dof=True
    before=read(ROOT/'examples/tech_optics/native-request.json')['baseline']
    cam.data.dof.focus_distance=before['focus_m'];cam.data.dof.aperture_fstop=before['f_number']
    camera(WIDE,(2.05,-4.1,1.6),(0,.03,-.18),47)
    lamp('Warm softbox',(-1.6,-1.55,2.4),(0,0,0),125,1.45,(1,.78,.54))
    lamp('Cool rim',(1.4,.96,1.25),(0,0,-.1),120,1.1,(.65,.82,1))
    sc.camera=sc.objects[WIDE];sc.frame_set(1)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                area.spaces.active.region_3d.view_perspective='CAMERA'
                area.spaces.active.shading.color_type='MATERIAL'
    save_scene(root/'baseline.blend')


def soil_z(x,y):return -.56+.028*x+.046*y


def signed_support(sc):
    """Independent oracle for THIS known fixture only: level top and rectangular planar grade."""
    soil,plinth=sc.objects[SURFACE],sc.objects[PLINTH]
    verts=[soil.matrix_world@v.co for v in soil.data.vertices]
    upper=[p for p in verts if abs(p.z-soil_z(p.x,p.y))<.00001]
    require(len(upper)==4,'Expected the four authored grade corners')
    cx=sum(p.x for p in upper)/4;cy=sum(p.y for p in upper)/4
    upper.sort(key=lambda p:math.atan2(p.y-cy,p.x-cx))
    evaluated=plinth.evaluated_get(bpy.context.evaluated_depsgraph_get())
    backing=[evaluated.matrix_world@v.co for v in evaluated.data.vertices]
    z=max(p.z for p in backing);top=[p for p in backing if abs(p.z-z)<1e-5]
    # Axis-aligned top face after the known bevel: real extrema (not object.dimensions).
    # The corner tips may be rounded. Nominal original overlap is checked with rays below.
    def ray(p):
        inv=evaluated.matrix_world.inverted();origin=inv@Vector((p.x,p.y,z+1))
        d=inv.to_3x3()@Vector((0,0,-1));ok,loc,*_=evaluated.ray_cast(origin,d)
        require(ok,'Plinth missing below grade corner')
        return (evaluated.matrix_world@loc).z
    corner_z=[ray(p) for p in upper]
    require(max(abs(h-z) for h in corner_z)<1e-5,'Footprint is not fully above the unrounded horizontal top')
    rows=[(p.x,p.y,p.z-z) for p in upper]
    def area(ring):
        return .5*abs(sum(p[0]*q[1]-q[0]*p[1] for p,q in zip(ring,ring[1:]+ring[:1])))
    def below(threshold):
        clipped=[]
        for a,b in zip(rows,rows[1:]+rows[:1]):
            if a[2]<threshold:clipped.append(a)
            if (a[2]<threshold)!=(b[2]<threshold):
                t=(threshold-a[2])/(b[2]-a[2]);clipped.append(tuple(x+t*(y-x) for x,y in zip(a,b)))
        return area(clipped)/area(rows)
    bottom=[p.z-z for p in verts if abs(p.z-soil_z(p.x,p.y))>=.00001]
    return dict(independent_model='measured horizontal top; linear grade; clipped world-space footprint area',
                cover_min_m=min(p[2] for p in rows),cover_max_m=max(p[2] for p in rows),
                plinth_top_m=z,overlap_area_m2=area(rows),fraction_obscured=below(0),
                fraction_below_design_cover=below(SUPPORT['min_cover_m']),fully_supported_footprint=True,
                soil_has_bottom=bool(bottom),bottom_gap_min_m=min(bottom,default=None),
                bottom_gap_max_m=max(bottom,default=None))


def snapshot(sc):
    # A hold must leave ALL original object poses, mesh datablocks and coordinates intact.
    return {o.name:(tuple(v for row in o.matrix_world for v in row),o.data.name if o.data else '',
                    tuple(tuple(v.co) for v in o.data.vertices) if o.type=='MESH' else ())
            for o in sc.objects}


def support(root, demo=False):
    from studio3d import tech_support
    from studio3d.tech_support import audit_graded_bed,correct_graded_bed
    original=(ROOT/'examples/tech_integrated/evidence/rejected-01/baseline.blend' if demo
              else root/'environment/scene.blend')
    sc=open_scene(original);soil,plinth,trim=sc.objects[SURFACE],sc.objects[PLINTH],sc.objects[TRIM]
    before=signed_support(sc)
    require(before['cover_min_m']<0<before['cover_max_m'] and before['fraction_obscured']>.1 and not before['soil_has_bottom'],
            'Known failure was not independently reproduced')
    diag=audit_graded_bed(soil,plinth,dict(SUPPORT))
    require(diag['classification']=='exposed_plinth' and abs(diag['cover']['min_gap_m']-before['cover_min_m'])<1e-5
            and abs(diag['plinth_exposed_m2']/before['overlap_area_m2']-before['fraction_obscured'])<1e-5
            and abs(diag['cover']['below_threshold_m2']/before['overlap_area_m2']-before['fraction_below_design_cover'])<1e-5,
            'General diagnostic disagrees with the independently measured sign or occluded area')
    locks=snapshot(sc);holds={}
    for k,limit in [('max_lower_m',.005),('max_fill_m',.005)]:
        spec=dict(SUPPORT);spec[k]=limit
        try:
            attempted=correct_graded_bed(soil,plinth,spec,attached=(trim,))
        except ValueError as exc:attempted=dict(status='held',reason=str(exc))
        require(snapshot(sc)==locks,'Refused support proposal mutated scene: '+k)
        reason=attempted.get('reason','').lower()
        require(attempted.get('status')=='held' and (('lower' in reason) if k=='max_lower_m' else
                ('fill' in reason or 'thick' in reason)), 'Expected the specific bounded refusal: '+k)
        holds[k]=attempted
    old_trim=(trim.matrix_world.translation-plinth.matrix_world.translation).copy()
    corrected=correct_graded_bed(soil,plinth,dict(SUPPORT),attached=(trim,))
    bpy.context.view_layer.update()
    require((old_trim-(trim.matrix_world.translation-plinth.matrix_world.translation)).length<.00001,'Attached trim drifted')
    here=signed_support(sc)
    require(here['cover_min_m']>=SUPPORT['min_cover_m']-1e-5 and here['fraction_obscured']==0
            and here['soil_has_bottom'] and
            max(abs(here[k]+SUPPORT['embed_m']) for k in ('bottom_gap_min_m','bottom_gap_max_m'))<.00001,
            'Cover, closed bottom or signed seating did not pass')
    unchanged=snapshot(sc)
    audit_again=audit_graded_bed(soil,plinth,dict(SUPPORT))
    noop=correct_graded_bed(soil,plinth,dict(SUPPORT),attached=(trim,))
    require(noop['correction']=='not_needed' and snapshot(sc)==unchanged,'Seated positive control was re-edited')
    save_scene(root/'supported-scene.blend')
    write(root/'support-check.json',dict(source_sha256=digest(original),derivative_sha256=digest(root/'supported-scene.blend'),
          operator_sha256=digest(Path(tech_support.__file__)),
          original_reason='Graded soil crosses the horizontal plinth top; no physical soil bottom.',
          independent_before=before,diagnosis=diag,held=holds,correction=corrected,independent_after=here,
          correctly_seated_audit=audit_again,positive_control_action=noop['correction'],held_and_audit_poses_unchanged=True))


def confirm_support(root):
    sc=open_scene(root/'supported-scene.blend')
    state=signed_support(sc);previous=read(root/'support-check.json')['independent_after']
    require(state==previous,'Support metrics changed after native save/reopen')
    write(root/'native-support-reopen.json',state)


def apply(root):
    from studio3d.tech_materials import apply_principled
    from studio3d.tech_optics import apply_native_dof
    from studio3d.tech_dynamics import apply_track
    sc=open_scene(root/'supported-scene.blend')
    require(sc.camera.name==WIDE,'Unexpected active camera after upstream derivatives')
    m=read(root/'materials.receipt.json')['result'];o=read(root/'optics.receipt.json')['result']
    dyn=read(root/'dynamics.receipt.json')['result']
    require(m['status']=='accepted' and o['status']=='recommended' and dyn['status']=='pass','Upstream operator declined')
    apply_principled(sc.objects[PANEL].data.materials[0],m)
    sc.camera=sc.objects[HERO]
    apply_native_dof(sc,sc.camera,read(ROOT/'examples/tech_optics/native-request.json'),o)
    sc.camera=sc.objects[WIDE]
    apply_track(sc.objects[MARK],read(root/'dynamics'/'controls.json'),'platform_m',relative=True)
    sc.frame_set(1)
    save_scene(root/'Ceramic-relief-bench.blend')


def state(sc):
    cam=sc.objects[HERO].data
    surf=sc.objects[PANEL].data.materials[0].node_tree.nodes.get('Principled BSDF')
    return dict(objects=set(sc.objects.keys()),modes=[sc.render.engine,sc.cycles.device,sc.cycles.samples,
                sc.cycles.seed,sc.view_settings.view_transform,sc.view_settings.look,
                sc.view_settings.exposure,sc.view_settings.gamma,sc.render.resolution_x,sc.render.resolution_y,
                sc.render.resolution_percentage,sc.render.fps,sc.render.fps_base],
                cameras={n:([list(r) for r in sc.objects[n].matrix_world],
                            [(getattr(sc.objects[n].data,k)) for k in ('type','lens','sensor_fit','sensor_width',
                              'sensor_height','shift_x','shift_y','ortho_scale')]) for n in
                         (HERO,WIDE,'Registration L','Registration R','Witness')},
                material=dict(roughness=surf.inputs['Roughness'].default_value,ior=surf.inputs['IOR'].default_value,
                              base_rgb=list(surf.inputs['Base Color'].default_value[:3])),
                optical=dict(focus_m=cam.dof.focus_distance,f_number=cam.dof.aperture_fstop),
                marker=list(sc.objects[MARK].matrix_world.translation))


def inspect(root):
    rq=read(root/'geometry.json');er=read(root/'environment.json');dr=read(root/'motion.json')
    baseline=open_scene(root/'baseline.blend');before=state(baseline)
    source_mesh=[v.co.copy() for v in baseline.objects[PANEL].data.vertices]
    after_scene=open_scene(root/'Ceramic-relief-bench.blend');after=state(after_scene)
    supp=signed_support(after_scene)
    require(supp==read(root/'support-check.json')['independent_after'],'Supported foundation lost during later stages')
    require(after_scene.camera.name==WIDE and before['modes']==after['modes'] and before['cameras']==after['cameras'],
            'Capture controls/camera pose changed')
    require(before['objects']<=after['objects'],'An original object disappeared')
    p=after_scene.objects[PANEL];key=p.data.shape_keys.key_blocks['Studio3D local landmarks']
    require(key.value==1 and len(source_mesh)==len(key.data)==338,'Missing or disabled editable shape key')
    require(all(source_mesh[i]==key.data[i].co for i in range(169,338)), 'Detached shell moved')
    def witness(verts):
        errors=[]
        for name,targets in rq['holdout'].items():
            for i,uv in zip(rq['anchors'],targets):
                pt=world_to_camera_view(after_scene,after_scene.objects[name],p.matrix_world@verts[i])
                errors.append(math.hypot(pt.x*rq['width']-uv[0],(1-pt.y)*rq['height']-uv[1]))
        return max(errors)
    before_px=witness(source_mesh);after_px=witness([v.co for v in key.data])
    require(after_px<rq['tolerance_px'] and after_px<before_px,'Reopened geometry misses registered witness')
    mp=read(root/'materials.receipt.json')['result']['selected'];op=read(root/'optics.receipt.json')['result']['recommended_settings']
    material_error=max([abs(after['material'][k]-mp[k]) for k in ('roughness','ior')]+
                       [abs(x-y) for x,y in zip(after['material']['base_rgb'],mp['base_rgb'])])
    optics_error=max(abs(after['optical'][k]-op[k]) for k in op)
    require(material_error<1e-5 and optics_error<1e-5,'Native material or optics readback mismatch')
    coll=bpy.data.collections[PLANTS];proto=after_scene.objects[PROTO];places=[];gaps=[]
    for ob in coll.objects:
        require(ob.data==proto.data,'A plant does not share the source leaf mesh')
        feet=[ob.matrix_world@ob.data.vertices[i].co for i in er['settings']['basal_vertices']]
        gaps.extend(v.z-soil_z(v.x,v.y) for v in feet);places.append(sum(feet,Vector((0,0,0)))/len(feet))
    spacing=min(math.hypot(a.x-b.x,a.y-b.y) for i,a in enumerate(places) for b in places[:i])
    require(len(places)==er['settings']['count'] and max(map(abs,gaps))<.00002 and
            spacing>=er['settings']['min_spacing_m']-.00002,'Native instance contacts/spacing missed')
    marker=after_scene.objects[MARK];base=Vector(before['marker']);start=Vector(dr['keys'][0]['platform_m'])
    errors=[]
    for h in dr['holdout']:
        f=1+h['tick']*dr['fps']/dr['tick_hz'];after_scene.frame_set(math.floor(f),subframe=f%1)
        errors.append((marker.matrix_world.translation-(base+Vector(h['platform_m'])-start)).length)
    after_scene.frame_set(121);seam=(marker.matrix_world.translation-base).length
    require(max(errors)<dr['holdout_tolerance_m'] and seam<1e-5,'Motion or seam failed after reopening')
    after_scene.frame_set(1)
    return dict(status='passed',native=bpy.app.version_string,scene=after_scene.name,
                baseline_objects=len(before['objects']),final_objects=len(after['objects']),source_names_preserved=True,
                heldout_max_px_before=before_px,heldout_max_px_after=after_px,protected_shell_vertices=169,
                shape_key=key.name,material_before=before['material'],material_after=after['material'],
                camera_before=before['optical'],camera_after=after['optical'],plant_instances=len(places),
                basal_checks=len(gaps),max_abs_foot_gap_m=max(map(abs,gaps)),nearest_spacing_m=spacing,
                motion_samples=len(errors),max_motion_error_m=max(errors),loop_seam_m=seam,capture_controls=after['modes'],
                support_after=supp,
                camera_pose_unchanged=True, calibration='Transferred synthetic controls; not measurements of unknown production assets.')


def capture(root):
    for tag,path in [('before',root/'baseline.blend'),('after',root/'Ceramic-relief-bench.blend')]:
        sc=open_scene(path)
        for label,camera_name,frame in [('wide',WIDE,31),('detail',HERO,1)]:
            sc.frame_set(frame);sc.camera=sc.objects[camera_name]
            sc.render.filepath=str(root/f'{tag}-{label}.png');bpy.ops.render.render(write_still=True)
    # In-memory ablation: only lens DOF settings change against the final detail frame.
    # Native scene and accepted derivative stay unmodified on disk.
    require(sc.camera.name==HERO and sc.frame_current==1,'Use the final matched detail exposure')
    before=read(ROOT/'examples/tech_optics/native-request.json')['baseline']
    sc.camera.data.dof.focus_distance=before['focus_m'];sc.camera.data.dof.aperture_fstop=before['f_number']
    sc.render.filepath=str(root/'focus-before-control.png');bpy.ops.render.render(write_still=True)
    points=[]
    for j in range(23):
        z=-.359+j*.022+.002
        row=[]
        for x in (-.176,-.172,-.168):
            triplet=[]
            for dz in (-.008,0,.008):
                q=world_to_camera_view(sc,sc.camera,Vector((x,.053,z+dz)))
                triplet.append([q.x*WIDTH-.5,(1-q.y)*HEIGHT-.5])
            row.append(triplet)
        if all(2<u<WIDTH-3 and 2<v<HEIGHT-3 for tri in row for u,v in tri):points.append(row)
    write(root/'gauge-samples.json',points)


if __name__=='__main__':
    op,folder=sys.argv[sys.argv.index('--')+1:];folder=Path(folder).resolve()
    if op=='author':create(folder)
    elif op=='support':support(folder)
    elif op=='support-demo':support(folder,demo=True)
    elif op=='support-reopen':confirm_support(folder)
    elif op=='apply':apply(folder)
    elif op=='inspect':write(folder/'reopen.json',inspect(folder))
    elif op=='capture':capture(folder)
    else:raise ValueError('Unknown first-party native stage')
