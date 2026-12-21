"""Run inside Blender on a trusted scene; does not save or render."""
import argparse, json, sys
from pathlib import Path
import bpy
p=argparse.ArgumentParser(); p.add_argument('--out',required=True); a=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
scene=bpy.context.scene
objects=[]
for obj in scene.objects:
    item={'name':obj.name,'type':obj.type,'dimensions':list(obj.dimensions),'scale':list(obj.scale),'materials':[s.material.name if s.material else None for s in obj.material_slots]}
    if obj.type=='MESH': item.update(vertices=len(obj.data.vertices),polygons=len(obj.data.polygons),uv_layers=len(obj.data.uv_layers))
    objects.append(item)
report={'blender_version':bpy.app.version_string,'scene':scene.name,'engine':scene.render.engine,'resolution':[scene.render.resolution_x,scene.render.resolution_y,scene.render.resolution_percentage],'fps':scene.render.fps/scene.render.fps_base,'unit_scale':scene.unit_settings.scale_length,'view_transform':scene.view_settings.view_transform,'camera':scene.camera.name if scene.camera else None,'objects':objects,'images':[{'name':i.name,'size':list(i.size),'color_space':i.colorspace_settings.name,'packed':bool(i.packed_file)} for i in bpy.data.images],'note':'Original mesh counts, not evaluated render geometry; no visual validation.'}
path=Path(a.out); path.parent.mkdir(parents=True,exist_ok=True); path.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
