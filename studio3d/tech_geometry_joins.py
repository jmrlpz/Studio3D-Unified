"""Authored signed engagement guards for local native geometry corrections."""
import math

from .base import require


def validate_joins(rows, edited, number):
    require(isinstance(rows,list) and 1 <= len(rows) <= 12, "Expected 1–12 explicit join probes")
    used=set()
    for row in rows:
        keys={"id","other","moving_role","start_m","end_m","engagement_m"}
        require(isinstance(row,dict) and set(row)==keys, "Unexpected join probe fields")
        for n in ("id","other"):
            require(isinstance(row[n],str) and 0 < len(row[n]) <= 120, "Invalid join probe "+n)
        require(row["id"] not in used and row["other"] != edited, "Join IDs must be unique and meshes distinct")
        used.add(row["id"])
        require(row["moving_role"] in ("insert","receiver"), "Moving role must be insert or receiver")
        a,b=row["start_m"],row["end_m"]
        for xyz in (a,b):
            require(isinstance(xyz,list) and len(xyz)==3 and all(number(x) and abs(x)<=1e4 for x in xyz),
                    "Expected finite world-space join segment in metres")
        length=math.dist(a,b)
        require(1e-4 <= length <= 50, "Join segment length must be 0.1 mm to 50 m")
        v=row["engagement_m"]
        require(isinstance(v,list) and len(v)==2 and all(number(x) and abs(x) < length for x in v)
                and v[0] <= v[1], "Invalid signed engagement interval")


def span(tree,a,b,label):
    """First and second oriented crossings of one simple local solid, with no other hits."""
    d=(b-a).normalized()
    total=(b-a).length
    eps=max(1e-8,total*1e-6)
    distances=[]
    for orientation in (-1,1):
        hit,normal,_,_=tree.ray_cast(a+d*(distances[-1]+eps) if distances else a,d,
                                     total-distances[-1]-eps if distances else total)
        require(hit is not None and normal.dot(d)*orientation >= .1, "Ambiguous/missing solid crossing: "+label)
        t=(hit-a).dot(d)
        require(eps<t<total-eps, "Join segment endpoints must lie outside both solids: "+label)
        distances.append(float(t))
    require(distances[1]-distances[0] > eps*4, "Near-tangential or too-thin join crossing: "+label)
    t=distances[1]+eps
    hit,_,_,_=tree.ray_cast(a+d*t,d,total-t)
    require(hit is None, "Join ray crossed multiple intervals; choose a local solid probe: "+label)
    return distances


def prepare(scene,dep,rows):
    """Snapshot other meshes, never edit their data; Blender imports stay behind this boundary."""
    from mathutils.bvhtree import BVHTree

    trees={}
    for row in rows:
        n=row["other"]
        if n in trees:
            continue
        peer=scene.objects.get(n)
        require(peer and peer.type=="MESH", "Missing join counterpart mesh: "+n)
        peer=peer.evaluated_get(dep)
        data=peer.data
        require(4 <= len(data.vertices) <= 100000 and len(data.loops) <= 600000,
                "Unsupported join counterpart size: "+n)
        data.calc_loop_triangles()
        tri=[t.vertices[:] for t in data.loop_triangles]
        require(4 <= len(tri) <= 200000,"Unsupported join counterpart triangles: "+n)
        coords=[peer.matrix_world@v.co for v in data.vertices]
        trees[n]=BVHTree.FromPolygons(coords,tri,all_triangles=True)
    return trees


def measure(rows,other_trees,tri,positions):
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree

    if not rows:
        return {}
    tree=BVHTree.FromPolygons(positions.tolist(),tri.tolist(),all_triangles=True)
    out={}
    for r in rows:
        a,b=Vector(r["start_m"]),Vector(r["end_m"])
        ident=r["id"]
        moving=span(tree,a,b,ident+" (edited)")
        fixed=span(other_trees[r["other"]],a,b,ident+" ("+r["other"]+")")
        insert,receiver=(moving,fixed) if r["moving_role"]=="insert" else (fixed,moving)
        require(insert[0]<receiver[0] and insert[1]<receiver[1],
                "Join orientation or local solid ordering invalid: "+ident)
        signed=insert[1]-receiver[0]
        lo,hi=r["engagement_m"]
        out[ident]=dict(signed_engagement_m=signed,allowed_m=[lo,hi],in_range=lo<=signed<=hi,
                       insert_crossings_m=insert,receiver_crossings_m=receiver)
    return out


def guard(rows):
    for ident,stats in rows.items():
        require(stats["in_range"], "Signed join outside authored engagement: "+ident)
