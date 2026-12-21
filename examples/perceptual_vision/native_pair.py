"""Capture matched views of two actual editable stereo outputs at a fixed resource budget."""
import bpy,sys,json,math
from pathlib import Path
from mathutils import Vector
args=sys.argv[sys.argv.index('--')+1:]; root=Path(args[0]); calibration=None
for arm in (args[1:] or ['base-Cable','frozen-Cable']):
    p=root/arm
    bpy.ops.wm.open_mainfile(filepath=str(p/'study.blend'),use_scripts=False,load_ui=False)
    s=bpy.context.scene; s.cycles.device='CPU';s.cycles.samples=4;s.cycles.seed=41
    s.render.resolution_percentage=50;s.cycles.use_denoising=False
    cl=bpy.data.collections['Recovered'];cl.hide_render=cl.hide_viewport=False
    cl0=bpy.data.collections['First pass'];cl0.hide_render=cl0.hide_viewport=True
    objects=list(cl.objects); assert objects and all(not o.data.validate() for o in objects)
    native=dict(reopened=True,faces=sum(len(o.data.polygons) for o in objects),vertices=sum(len(o.data.vertices) for o in objects),
                subgroups=len(objects),blender=bpy.app.version_string,renderer='CYCLES',device=s.cycles.device)
    frames=[];snap=[]
    for frame,role in [(1,'appearance'),(13,'held-clay')]:
        s.frame_set(frame);bpy.context.view_layer.update()
        if calibration is None:
            snap.append({o.name:(o.matrix_world.copy(),o.data.energy if o.type=='LIGHT' else None,
                                 o.data.size if o.type=='LIGHT' else None,
                                 o.data.size_y if o.type=='LIGHT' else None)
                         for o in s.objects if o.type in ('CAMERA','LIGHT')})
        else:
            for name,(mat,energy,x,y) in calibration[len(frames)].items():
                o=s.objects[name];o.matrix_world=mat
                if energy is not None: o.data.energy=energy;o.data.size=x;o.data.size_y=y
        if role=='held-clay':
            m=bpy.data.materials.new('Neutral clay');m.diffuse_color=(.5,.5,.5,1);s.view_layers[0].material_override=m
        s.render.filepath=str(p/('matched-'+role+'.png'));
        if not Path(s.render.filepath).exists(): bpy.ops.render.render(write_still=True)
        frames.append({'role':role,'matrix':list(map(list,s.camera.matrix_world))})
    if calibration is None:calibration=snap
    native['captures']=frames;(p/'matched-readback.json').write_text(json.dumps(native,indent=2))

