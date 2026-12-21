"""Fixed Blender-side compare-and-swap operation. No caller code, names scoped by launcher."""
from pathlib import Path
import sys

import bpy

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from studio3d.base import digest,require,stamp,write


def open_(source):
    bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False,use_scripts=False)
    return bpy.context.scene


def state(sc,name):
    return dict(objects=[(o.name,o.type,o.data.name if o.data else None,
                          [list(r) for r in o.matrix_world]) for o in sorted(sc.objects,key=lambda o:o.name)],
                lights=[(o.name,o.data.type,o.data.shape if o.data.type=='AREA' else None,o.data.color[:],
                         o.data.energy if o.name!=name else None) for o in sorted(sc.objects,key=lambda o:o.name) if o.type=='LIGHT'],
                cameras=[(o.name,o.data.type,o.data.lens,o.data.sensor_width,o.data.shift_x,o.data.shift_y,
                          o.data.dof.use_dof) for o in sc.objects if o.type=='CAMERA'],
                capture=[sc.camera.name if sc.camera else None,sc.render.engine,sc.view_settings.view_transform,
                         sc.view_settings.exposure,sc.render.resolution_x,sc.render.resolution_y,
                         sc.render.resolution_percentage,sc.frame_current])


def run(source,out,name,sha,expected,requested):
    require(not out.exists() and digest(source)==sha,'Derivative target reused or source changed')
    sc=open_(source);obj=sc.objects.get(name)
    require(obj and obj.type=='LIGHT' and obj.data.type=='AREA','Authorized exact AREA light is not present')
    d=obj.data
    t=d.node_tree
    # Blender 5.2 may create a default emission→light-output tree even on a nominal
    # fixed-strength AREA. Inspect the actual graph, not deprecated use_nodes.
    plain=t is None or (not t.library and not t.animation_data and len(t.nodes)==2 and len(t.links)==1
            and t.links[0].from_node.type=='EMISSION' and t.links[0].to_node.type=='OUTPUT_LIGHT'
            and abs(t.links[0].from_node.inputs['Strength'].default_value-1)<1e-6)
    require(d.users==1 and not d.library and not obj.library and not d.animation_data
            and not obj.animation_data and plain,'Use a local unshared static AREA with default light graph')
    original=float(d.energy)
    require(abs(original-expected)<1e-5,'Expected energy differs from reopened light; stale expectation')
    invariants=stamp(state(sc,name))
    out.mkdir()
    d.energy=requested
    require(abs(float(d.energy)-requested)<1e-5 and stamp(state(sc,name))==invariants,'Native assignment readback failed')
    bpy.context.preferences.filepaths.save_version=0
    derivative=out/'Derivative.blend';bpy.ops.wm.save_as_mainfile(filepath=str(derivative),compress=True)
    saved=open_(derivative);after=float(saved.objects[name].data.energy)
    require(abs(after-requested)<1e-5 and stamp(state(saved,name))==invariants,'Native reopen violated measured invariants')
    write(out/'readback.json',dict(status='saved_reopened',light=name,before_w=original,after_w=after,
          source_sha256=sha,derivative_sha256=digest(derivative),scene_invariants_sha256=invariants,
          protection='readback pins named object visibility-independent transforms, other light values, camera/capture settings; not exhaustive'))


if __name__=='__main__':
    s,o,n,h,a,b=sys.argv[sys.argv.index('--')+1:]
    run(Path(s),Path(o),n,h,float(a),float(b))
