"""Independent Blender object-space raycasts on the saved mesh transforms (no planner imports)."""
import json
from pathlib import Path
import sys
import bpy
from mathutils import Vector

report_path = Path(sys.argv[sys.argv.index('--')+1]).resolve()
m = json.loads(report_path.read_text(encoding='utf8'))
s = m['settings']
sc = bpy.context.scene
terrain = sc.objects[m['terrain']].evaluated_get(bpy.context.evaluated_depsgraph_get())
proto = sc.objects[m['prototype']]
g = bpy.data.collections[m['collection']]
inv = terrain.matrix_world.inverted()
local_direction = (inv.to_3x3() @ Vector((0,0,-1))).normalized()
normal_matrix = inv.to_3x3().transposed()
top = max((terrain.matrix_world @ v.co).z for v in terrain.data.vertices)+2
rows, contact, centers = [], [], []
pos_max, neg_max = 0., 0.
ids = s['basal_vertices']
assert len(g.objects) == m['placed'] and len(set(o.data.as_pointer() for o in g.objects)) == 1
assert all(o.data == proto.data for o in g.objects)
for ob in sorted(g.objects,key=lambda o:o['studio3d_scatter_index']):
    w = ob.matrix_world
    pts = [w @ ob.data.vertices[i].co for i in ids]
    center = sum(pts,Vector((0,0,0)))/len(pts)
    radius = max((p-center).length for p in pts)
    x,y = center.x,center.y
    a,b,c,d = s['bounds_xy_m']
    assert a <= x-radius+1e-6 and x+radius <= c+1e-6 and b <= y-radius+1e-6 and y+radius <= d+1e-6
    for a,b,c,d in s['exclusions_xy_m']:
        assert (x-min(c,max(a,x)))**2+(y-min(d,max(b,y)))**2 >= (radius-1e-6)**2
    for u,v,r in centers:
        assert (x-u)**2+(y-v)**2+1e-6 >= max(r+radius,s['min_spacing_m'])**2
    centers.append((x,y,radius))
    gaps = []
    for p in pts:
        ray_from = inv @ Vector((p.x,p.y,top))
        ok,pt,n,_ = terrain.ray_cast(ray_from,local_direction)
        assert ok, 'Unsupported foot in reopened scene'
        world_normal = (normal_matrix @ n).normalized()
        slope = world_normal.angle(Vector((0,0,1)))*57.295779513
        assert slope <= s['max_slope_deg']+.0001
        h = (terrain.matrix_world @ pt).z
        gaps.append(p.z-h)
    rows += gaps
    contact.append(min(map(abs,gaps)))
    pos_max = max(pos_max,max(gaps))
    neg_max = max(neg_max,-min(gaps))
eps = .00001
assert len(rows) and pos_max <= s['max_gap_m']+eps and neg_max <= eps and max(contact) <= eps
out = {'status':'pass', 'method':'reopened derivative; per-vertex object-space Object.ray_cast; independent of solver',
       'objects':len(g.objects),'basal_probes':len(rows),'shared_meshes':1,
       'max_float_m':pos_max,'max_penetration_m':neg_max,'worst_nearest_contact_m':max(contact),
       'mean_abs_gap_m':sum(map(abs,rows))/len(rows),'all_footprints_exclusions_and_spacing_valid':True}
dest = report_path.parent/'reopen.json'
with dest.open('x',encoding='utf8') as f:
    json.dump(out,f,indent=2)
    f.write('\n')
print(json.dumps(out))

