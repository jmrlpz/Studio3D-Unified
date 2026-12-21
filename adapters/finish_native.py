"""Trusted self-contained Cycles scenes only. Each pass starts from disk."""
import hashlib
import json
import sys
import time
from array import array
from pathlib import Path

import bpy

folder = Path(sys.argv[-2])
job = json.loads((folder / sys.argv[-1]).read_text())
bpy.ops.wm.open_mainfile(filepath=job['source'], use_scripts=False, load_ui=False)
scene = bpy.context.scene
target = scene.objects[job['object']]
slot = target.material_slots[job['slot']]
original = slot.material


def check(ok, message):
    if not ok:
        raise ValueError(message)


def surface(mat):
    check(mat and mat.node_tree and not mat.library, 'Use a local node material')
    tree = mat.node_tree
    check(not tree.animation_data and not mat.animation_data, 'Animated shader, use manual swatches')
    outputs = [n for n in tree.nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output]
    check(len(outputs)==1 and outputs[0].inputs['Surface'].is_linked, 'Require one active surface')
    shader = outputs[0].inputs['Surface'].links[0].from_node
    check(shader.type=='BSDF_PRINCIPLED', 'Require a direct Principled surface')
    for name in ('Roughness','Metallic','Base Color'):
        check(not shader.inputs[name].is_linked, 'Preserve linked '+name+' via manual graph edit')
    return shader.inputs


def parameters(mat):
    inputs = surface(mat)
    return dict(rgb=list(inputs['Base Color'].default_value[:3]), metal=inputs['Metallic'].default_value,
                rough=inputs['Roughness'].default_value)


def camera_state():
    d = scene.camera.data
    return [scene.camera.name,d.type,d.lens,d.ortho_scale,d.dof.use_dof,d.dof.aperture_fstop]


def protected_slot(slot):
    mat=slot.material
    values=[]
    if mat and mat.node_tree:
        for n in mat.node_tree.nodes:
            if n.type=='BSDF_PRINCIPLED':
                values.append([list(n.inputs['Base Color'].default_value),
                               n.inputs['Metallic'].default_value,n.inputs['Roughness'].default_value])
    return [slot.link,mat.name if mat else None,values]


def facts():
    meshes, objects = {}, {}
    for o in scene.objects:
        data = o.data
        if o.type=='MESH' and data.name not in meshes:
            h = hashlib.sha256()
            for items,attr,count,code in ((data.vertices,'co',3,'f'),(data.loops,'vertex_index',1,'i'),
                                          (data.polygons,'loop_start',1,'i'),(data.polygons,'material_index',1,'i')):
                buf = array(code,[0])*(count*len(items))
                items.foreach_get(attr,buf)
                h.update(buf)
            meshes[data.name] = h.hexdigest()
        action = o.animation_data and o.animation_data.action
        objects[o.name] = dict(data=data.name if data else None, parent=o.parent.name if o.parent else None,
            type=o.type, transform=[round(x,6) for row in o.matrix_world for x in row],
            constraints=[[c.type,c.name] for c in o.constraints],
            modifiers=[[m.type,m.name] for m in o.modifiers], action=action.name if action else None,
            light=[data.energy,list(data.color),getattr(data,'size',None)] if o.type=='LIGHT' else None,
            materials=[None if o==target and i==job['slot'] else
                       protected_slot(s) for i,s in enumerate(o.material_slots)])
    return dict(range=[scene.frame_start,scene.frame_end],objects=objects, meshes=meshes, camera=camera_state(), frame=scene.frame_current,
                units=[scene.unit_settings.system,scene.unit_settings.scale_length],
                view=[scene.view_settings.view_transform,scene.view_settings.exposure,scene.view_settings.look],
                fps=[scene.render.fps,scene.render.fps_base],seed=scene.cycles.seed,samples=scene.cycles.samples)


check(target.type=='MESH' and not target.library and not target.override_library, 'Use a local editable mesh')
check(scene.render.engine=='CYCLES' and scene.camera and not scene.render.use_border, 'Use full-frame Cycles')
check(not bpy.data.libraries and not (scene.sequence_editor and scene.sequence_editor.strips),
      'Pack a self-contained scene without sequencer overrides')
check(not any(i.source in {'FILE','SEQUENCE','MOVIE','TILED'} and not i.packed_file for i in bpy.data.images),
      'Pack images before copying')
check(not any(f.filepath and not f.packed_file and f.filepath!="<builtin>" for f in bpy.data.fonts),
      'Pack fonts before copying')
check(not getattr(scene,'node_tree',None), 'Disable external compositor outputs')
check(not bpy.data.movieclips and not bpy.data.volumes and not bpy.data.cache_files,
      'Use a static self-contained asset without external caches')
check(not getattr(scene,'compositing_node_group',None), 'Use a direct render without compositor')
r = scene.render
check(r.resolution_percentage==100 and 64<=r.resolution_x<=768 and 64<=r.resolution_y<=768 and
      1<=scene.cycles.samples<=32, 'Supply 64..768 px, 100 percent scale and 1..32 sample previews')
check(not scene.cycles.use_animated_seed, 'Lock the seed')
check(scene.frame_subframe==0, 'Use a whole start frame')
start = scene.frame_current
scene.frame_set(start)
snapshot = facts()
record = dict(protected=snapshot, material=original.name, users=original.users,
              graph=[n.bl_idname for n in original.node_tree.nodes], sockets=parameters(original),
              link=slot.link, timings={})
if job.get('save'):
    check(len(job['trials'])==1, 'Save only a single proposal')
for trial in job['trials']:
    key = trial['id']
    if 'rough' in trial:
        mat = original.copy()
        mat.name = 'Studio3D | '+original.name
        slot.link = 'OBJECT'
        slot.material = mat
        inputs = surface(mat)
        inputs['Roughness'].default_value = trial['rough']
        inputs['Metallic'].default_value = trial['metal']
        inputs['Base Color'].default_value = (*trial['rgb'],inputs['Base Color'].default_value[3])
        check(parameters(original)==record['sockets'], 'Shared shader changed')
    if job.get('save'):
        check(facts()==snapshot, 'Scene dependencies changed')
        bpy.ops.wm.save_as_mainfile(filepath=str(folder/'trial.blend'),relative_remap=False)
    for frame in job['frames']:
        scene.frame_set(frame)
        r.image_settings.file_format='PNG'
        r.image_settings.color_mode='RGBA'
        r.image_settings.color_depth='8'
        r.use_file_extension=True
        r.filepath=str(folder/f'{key}-{frame}.png')
        then=time.perf_counter()
        bpy.ops.render.render(write_still=True)
        record['timings'][f'{key}-{frame}']=time.perf_counter()-then
    scene.frame_set(start)
    if 'rough' in trial and not job.get('save'):
        slot.material=original
        slot.link=record['link']
        bpy.data.materials.remove(mat)
(folder/job['receipt']).write_text(json.dumps(record,indent=2),encoding='utf8')
