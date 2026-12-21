"""Engineering control: actual reopened native meshes; not a native model benchmark."""
import bpy,sys,json
from pathlib import Path
from mathutils.bvhtree import BVHTree
from mathutils import Vector
paths=sys.argv[sys.argv.index('--')+1:]
def probes(file,prefix=()):
    bpy.ops.wm.open_mainfile(filepath=str(file),use_scripts=False,load_ui=False)
    dg=bpy.context.evaluated_depsgraph_get();vs=[];fs=[]
    for obj in bpy.context.scene.objects:
        if obj.type!='MESH' or (prefix and not obj.name.startswith(prefix)):continue
        o=obj.evaluated_get(dg);m=o.to_mesh();m.calc_loop_triangles();n=len(vs)
        vs.extend(tuple(o.matrix_world@v.co) for v in m.vertices)
        fs.extend(tuple(n+i for i in t.vertices) for t in m.loop_triangles)
        o.to_mesh_clear()
    tree=BVHTree.FromPolygons(vs,fs,all_triangles=True)
    def center(x):
        p=tree.ray_cast(Vector((x,.11,.11)),Vector((0,0,1)),15)[0]
        return p.z if p else None
    return {str(x):center(x) for x in (-1.1,-.8,-.4,0,.4,.8,1.1)}
b=probes(paths[0],('Vault','Pier','Reveal','Archivolt'))
f=probes(paths[1]);target=float(paths[2])
r={'note':'Old semicircular author and new pointed stereotomy accept the same span/spring. Actual meshes queried at y=.11m, +Z rays. Only the crown has a measured target; other rays describe shape.',
'prior_centerline_z_m':b,'candidate_centerline_z_m':f,'target_crown_m':target,
'center_error_m':{'old':abs(b['0']-target),'new':abs(f['0']-target)}}
Path(paths[3]).write_text(json.dumps(r,indent=2))
