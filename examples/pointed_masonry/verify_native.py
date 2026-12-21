"""Run in Blender background with --disable-autoexec; compares independently reopened actual meshes."""
import bpy,bmesh,json,sys,math
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
master,runtime,output=map(Path,sys.argv[sys.argv.index('--')+1:])
def scan(path):
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
    coll=bpy.data.collections['Sanctuary.Masonry'];verts=[];tris=[];invalid=uv_missing=0;minvol=999
    for ob in coll.objects:
        me=ob.data;bm=bmesh.new();bm.from_mesh(me);invalid+=sum(not e.is_manifold for e in bm.edges)
        v=bm.calc_volume(signed=True);minvol=min(v,minvol);bm.free()
        uv_missing+=not bool(me.uv_layers);me.calc_loop_triangles();n=len(verts)
        verts.extend(tuple(ob.matrix_world@v.co) for v in me.vertices)
        tris.extend(tuple(n+x for x in f.vertices) for f in me.loop_triangles)
    bvh=BVHTree.FromPolygons(verts,tris,all_triangles=True)
    def cast(p,d):return bvh.ray_cast(Vector(p),Vector(d),20.0)[0]
    xr=[-0.75+.015*x for x in range(101)];zr=[.025+.025*z for z in range(96)]
    hits=sum(cast((x,-1,z),(0,1,0)) is not None for x in xr for z in zr)
    floors=sum(cast((x,-.1,-.1),(0,0,1)) is not None for x in [-2.72,-2.45,-2.22,-1.9,-1.63,-1.34,1.34,1.63,1.9,2.22,2.45,2.72])
    profile=[]
    for i in range(87):
        x=-1.18+2.36*i/86; hit=cast((x,.2,.1),(0,0,1))
        profile.append(float(hit.z) if hit is not None else None)
    # Frontal relief across a stone at z~1m, interpolated from cast rather than authored profile.
    Ys=[cast((x/1000,-1,1.),(0,1,0)) for x in range(1201,1840)];Ys=[p.y for p in Ys if p is not None]
    return dict(objects=len(coll.objects),triangles=len(tris),nonmanifold_edges=invalid,uv_missing=uv_missing,
        smallest_signed_mesh_volume_m3=minvol,clear_passage=(len(xr)*len(zr)-hits),passage_probes=len(xr)*len(zr),
        bearing_hits=floors,bearing_probes=12,profile=profile,jamb_front_depth_range_m=max(Ys)-min(Ys))
a=scan(master);b=scan(runtime);d=[abs(x-y) for x,y in zip(a['profile'],b['profile']) if x is not None and y is not None]
print_output={'master':a,'runtime':b,'common_intrados_stations':len(d),'all_stations':len(a['profile']),
    'max_intrados_delta_mm':max(d)*1000,'triangle_fraction':b['triangles']/a['triangles'],
    'scope':'Z-up aperture ray comparison on 87 X stations at fixed y=.2; mortar may open a ray, not full Hausdorff or arbitrary camera guarantee.'}
assert all(k['nonmanifold_edges']==k['uv_missing']==0 and k['smallest_signed_mesh_volume_m3']>0 and
 k['clear_passage']==k['passage_probes'] and k['bearing_hits']==12 for k in (a,b)),print_output
assert len(d)>=80 and max(d)<.01 and print_output['triangle_fraction']<=.65,print_output
output.write_text(json.dumps(print_output,indent=2))
