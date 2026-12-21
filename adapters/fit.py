"""Isolated Cycles captures. The source must be a trusted, self-contained studio scene."""
import sys, json
from pathlib import Path
import bpy, bmesh
import numpy as np
from mathutils.bvhtree import BVHTree
sys.path.insert(0, str(Path(__file__).resolve().parent))
from native import open_scene, save_copy, configure, render, shape_info

def check(test, message):
    if not test:
        raise ValueError(message)

def integrity(o):
    bpy.context.view_layer.update()
    obj=o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=obj.to_mesh()
    bm=bmesh.new()
    try:
        bm.from_mesh(mesh)
        bm.transform(obj.matrix_world)
        bm.normal_update()
        stats=shape_info(bm)
        check(stats['closed'] and not stats['incoherent'] and not stats['degenerate']
              and stats['volume']>0,'Need a closed outward-facing mesh')
        tree=BVHTree.FromBMesh(bm)
        bm.faces.ensure_lookup_table()
        for i,j in tree.overlap(tree):
            if i<j and set(bm.faces[i].verts).isdisjoint(bm.faces[j].verts):
                raise ValueError('Nonadjacent faces overlap')
        stats.update(lowest_m=min(v.co.z for v in bm.verts),highest_m=max(v.co.z for v in bm.verts))
        return stats
    finally:
        bm.free()
        obj.to_mesh_clear()

def shape(obj,params):
    # Continuous localized radial corrections in object space. Leave z and support intact.
    coords=np.empty(len(obj.data.vertices)*3,dtype='f')
    obj.data.vertices.foreach_get('co',coords)
    coords=coords.reshape(-1,3)
    z=coords[:,2]
    levels=(z-z.min())/np.ptp(z)
    knots=np.array(params)
    factors=np.interp(levels,knots[:,0],knots[:,1])
    moves=np.column_stack([np.interp(levels,knots[:,0],knots[:,i]) for i in (2,3)])
    check(np.max(np.abs(factors-1))<=.181,'Scale outside correction envelope')
    check(np.max(np.abs(moves))<=.081*np.ptp(z),'Translation outside correction envelope')
    if np.any(factors!=1) or np.any(moves):
        obj.shape_key_add(name='Basis')
        edit=obj.shape_key_add(name='Studio3D profile')
        coords[:,:2]=coords[:,:2]*factors[:,None]+moves
        edit.data.foreach_set('co',coords.ravel())
        edit.value=1
        obj.data.update()
    return [float(z.min()),float(z.max())]

def surface(obj,offset,frequency):
    mat=obj.active_material
    check(mat and mat.node_tree and len(obj.material_slots)==1,'Need one editable active material')
    if offset or frequency!=1:
        obj.active_material=mat.copy()
        mat=obj.active_material
    bsdf,=[n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED']
    check(not mat.node_tree.animation_data,'Animated shader not supported')
    sock=bsdf.inputs['Roughness']
    rough=[sock]
    if sock.is_linked:
        node=sock.links[0].from_node
        check(node.type=='MAP_RANGE' and node.label=='Microsurface spread','Unknown roughness driver')
        rough=[node.inputs[i] for i in ('To Min','To Max')]
    check(all(not k.is_linked and 0<=k.default_value+offset<=1 for k in rough),'Unsafe roughness shift')
    for k in rough:
        if offset: k.default_value+=offset
    textures={}
    for n in mat.node_tree.nodes:
        if n.label in ('Surface breakup','Directional structure','Pores','Mineral interfaces',
                       'Slow growth deflection','Growth around longitudinal axis'):
            val=n.inputs['Scale']
            check(not val.is_linked,'Unknown scale driver')
            if frequency!=1:val.default_value*=frequency
            textures[n.label]=val.default_value
            if frequency!=1 and n.type=='TEX_WAVE':n.inputs['Detail Scale'].default_value*=frequency
        if n.label=='Irregular curvature' and frequency!=1:n.inputs['Scale'].default_value/=frequency
    check(frequency==1 or 'Directional structure' in textures,'No supported procedural frequency')
    return dict(roughness=[k.default_value for k in rough],frequencies=textures,material=mat.name)

def perform(out,job):
    scene=open_scene(job['source'])
    check(scene.unit_settings.scale_length==1 and scene.unit_settings.system!='IMPERIAL','Use metre units')
    obj=scene.objects[job['object']]
    check(obj.type=='MESH' and not obj.hide_render and not obj.library and not obj.data.library
          and obj.data.users==1 and not obj.data.shape_keys and not obj.animation_data and not obj.parent
          and not obj.constraints and not obj.data.animation_data,'Need a static single-user mesh without shape keys')
    check(all(m.type=='SUBSURF' and m.levels==m.render_levels and m.show_viewport==m.show_render
              for m in obj.modifiers),'Apply other modifiers or match subdivision levels')
    check(all(abs(obj.matrix_world[i][j]-float(i==j))<1e-5 for i in range(3) for j in range(3)),
          'Apply scale and rotation first')
    check(not any(p and not p.packed_file and p.source=='FILE' for p in bpy.data.images)
          and not bpy.data.libraries,'Pack external dependencies first')
    before=integrity(obj)
    z=shape(obj,job['knots'])
    surface_info=surface(obj,job['roughness'],job['frequency'])
    after=integrity(obj)
    check(abs(before['lowest_m']-after['lowest_m'])<1e-6 and before['faces']==after['faces'],'Lost support or topology')
    check(.66<=after['volume']/before['volume']<=1.45,'Excessive volume change')
    if job['save']:save_copy(out/'candidate.blend')
    # Keep the file editable with original cameras, lights, render settings and surrounding geometry.
    for other in scene.objects:
        if other!=obj and other.type not in ('CAMERA','LIGHT'):other.hide_render=True
    configure(scene,job['width'],job['samples'])
    r=scene.render
    r.resolution_y=job['width']
    r.pixel_aspect_x=r.pixel_aspect_y=1
    r.film_transparent=True
    r.image_settings.color_mode='RGBA'
    r.use_persistent_data=True
    views=[]
    for i,name in enumerate(job['cameras']):
        cam=scene.objects[name]
        check(cam.type=='CAMERA' and cam.data.type=='ORTHO' and not cam.data.dof.use_dof
              and not cam.data.shift_x and not cam.data.shift_y,'Use centered orthographic cameras with DOF off')
        inv=cam.matrix_world.inverted()
        right,up=[cam.matrix_world.to_3x3().col[j].normalized() for j in range(2)]
        check(up.z>.999999 and abs(right.z)<1e-5 and all(abs(v-1)<1e-5 for v in cam.matrix_world.to_scale()),
              'Camera must be level, upright, with scale applied')
        center=inv@obj.matrix_world.translation
        px=job['width']/cam.data.ortho_scale
        meta=render(scene,name,out/f'view-{i}.png')
        views.append(dict(meta,px_per_m=px,origin_y_px=job['width']/2-center.y*px,right=list(right.xy)))
    return dict(before=before,after=after,local_z=z,surface=surface_info,views=views,version=bpy.app.version_string)
out=Path(sys.argv[-1])
result=perform(out,json.loads((out/'job.json').read_text()))
(out/'fit.json').write_text(json.dumps(result,allow_nan=False,indent=2))
