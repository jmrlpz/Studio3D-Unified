"""Trusted, evaluated mesh-only access witness for the fixed ceramic saddle."""
import hashlib
import math

from mathutils import Vector
from mathutils.bvhtree import BVHTree

from studio3d.assembly_geometry import loft, rounded_rectangle

_EPS=1e-8
_RAYS=[Vector((.933,.307,.185)).normalized(),Vector((-.413,.219,.884)).normalized()]


def _tree(points,polygons):
    return BVHTree.FromPolygons(points,polygons,epsilon=1e-9)


def _shape(size,radius,guard=0.):
    """Extruded rounded XY gauge; inflation is conservative at its z edges."""
    x,y,z=[v+2*guard for v in size]
    loop=rounded_rectangle(x,y,radius+guard,arc=6)
    points,faces=loft([(-z/2,loop),(z/2,loop)])
    triangles=[(f[0],f[i],f[i+1]) for f in faces for i in range(1,len(f)-1)]
    return [Vector(p) for p in points],triangles


def _parity(point,tree,direction):
    start=point.copy()
    hits=0
    for _ in range(64):
        pos,_,_,d=tree.ray_cast(start,direction,.8)
        if pos is None:
            return hits%2==1
        if d<=_EPS:
            return None
        hits+=1
        start=pos+direction*2e-7
    return None


def _enclosed(point,tree):
    hit,_,_,d=tree.find_nearest(point)
    if hit is None or d<=2e-7:
        return False
    return all(_parity(point,tree,ray) is True for ray in _RAYS)


def _inside_pad(point,center,extent,r,extra=0.):
    x,y,z=[abs(point[i]-center[i]) for i in range(3)]
    a,b,c=[v/2+extra for v in extent]
    if x>=a-_EPS or y>=b-_EPS or z>=c-_EPS:
        return False
    n=r+extra
    return math.hypot(max(0,x-(a-n)),max(0,y-(b-n)))<n-_EPS


def _region(owner,point,feature,cut_floor):
    z=point[2]
    if owner=='tray':
        return 'socket_shoulder' if z>=cut_floor else 'socket_wall_below_cut_floor'
    if z<=feature['inner_floor_z_m']+.0002:
        return 'scoop_inner_floor'
    lo,hi=feature['bounds_m']
    if all(lo[i]-.00015<=point[i]<=hi[i]+.00015 for i in range(2)) and z<=hi[2]+.00015:
        return 'pinch_saddle'
    return 'scoop_lip' if z>=cut_floor else 'scoop_wall_below_cut_floor'


def _negative(owner,side,pad,faces,pairs,tree,feature,cut_floor):
    candidates=[]
    for g,_ in pairs:
        vs=[pad[i] for i in faces[g]]
        top=max(p.z for p in vs)
        candidates.append((top,g,vs))
    if not candidates:
        return None
    top,_,vs=min(candidates,key=lambda x:x[0])
    center=sum(vs,Vector((0,0,0)))/len(vs)
    point,_,_,d=tree.find_nearest(center)
    if point is None:
        point=center
    return dict(owner=owner,side=side,point_m=list(point),
        point_basis='nearest evaluated point to centroid of an overlapping gauge triangle',
        nearest_sample_distance_m=d, overlapping_gauge_triangle_z_m=[min(v.z for v in vs),top],
        below_permissible_cut_proven=top<cut_floor-1e-7,
        region=_region(owner,point,feature,cut_floor),collision_kind='surface_bvh')


def _containment(pad_center,tree,points,size,radius,guard=0.):
    # Pad centers and six interior cardinal points in the closed obstacle.
    probes=[pad_center.copy()]
    for a in range(3):
        for sign in (-1,1):
            p=pad_center.copy()
            p[a]+=sign*size[a]*.31
            probes.append(p)
    inside=[p for p in probes if _enclosed(p,tree)]
    # Reverse direction: closed obstacle vertices strictly inside convex pad.
    extra=guard
    for p in points:
        if _inside_pad(p,pad_center,size,radius,extra):
            inside.append(p)
            if len(inside)>=8:
                break
    return len(inside),inside[0] if inside else None


def evaluate_access(path, body, scoop, feature, src):
    """Evaluate the exact locked timeline against actual evaluated solids.

    Inputs body/scoop are (world points, polygons, proof dict) from the binder.
    Surface testing, guard padding and closed-volume witnesses are sampled;
    there is no actual clinical or human-fingertip claim.
    """
    extent=path['pad']['size_m']
    radius=path['pad']['xy_corner_radius_m']
    minimum=path['policy']['minimum_clearance_m']
    cut_floor=path['relief_limits']['min_cut_z_m']
    pad,pad_faces=_shape(extent,radius)
    guard,guard_faces=_shape(extent,radius,minimum)
    actual={k:(points,proof['id'],_tree(points,faces))
            for k,(points,faces,proof) in [('tray',body),('scoop',scoop)]}
    out=[]
    first=None
    below=[]
    for p in path['samples']:
        centers=[Vector(p['left_center_m']),Vector(p['right_center_m'])]
        gauge_points=[[v+c for v in pad] for c in centers]
        shapes=[_tree(v,pad_faces) for v in gauge_points]
        guards=[_tree([v+c for v in guard],guard_faces) for c in centers]
        stats={}
        witnesses=[]
        nearest=float('inf')
        for owner,(points,object_id,solid) in actual.items():
            surface=contained=expanded=0
            for side_i,side in enumerate(('left','right')):
                hits=shapes[side_i].overlap(solid)
                surface+=len(hits)
                witness=_negative(owner,side,gauge_points[side_i],pad_faces,hits,solid,feature,cut_floor)
                if witness:
                    witnesses.append(dict(witness,object_id=object_id))
                else:
                    num,pt=_containment(centers[side_i],solid,points,extent,radius)
                    contained+=num
                    if num:
                        witnesses.append(dict(owner=owner,object_id=object_id,side=side,point_m=list(pt),
                            collision_kind='sampled_containment',region=_region(owner,pt,feature,cut_floor),
                            below_permissible_cut_proven=pt.z<cut_floor-1e-7))
                expanded+=len(guards[side_i].overlap(solid))
                # These distances alone are not a surface-wide minimum.
                for v in gauge_points[side_i]:
                    d=solid.find_nearest(v)[3]
                    if d is not None:
                        nearest=min(nearest,d)
            stats[owner]=dict(surface_pairs=surface,containment_hits=contained,guard_surface_pairs=expanded)
        paired=shapes[0].overlap(shapes[1])
        paired_guard=guards[0].overlap(guards[1])
        stats['paired_gauges']=dict(surface_pairs=len(paired),containment_hits=0,
                                   guard_surface_pairs=len(paired_guard))
        # The peer gauges share shape/height and translate only along the
        # pinch axis. They cannot fully contain one another at distinct pose.
        ok=all(not any(c.values()) for c in stats.values())
        if not ok and not witnesses:
            owner=next(k for k,v in stats.items() if any(v.values()))
            witnesses.append(dict(owner=owner,object_id=actual[owner][1] if owner in actual else None,
                side=None,region='sampled_guard_band',point_m=None,
                collision_kind='guard_or_paired_surface',below_permissible_cut_proven=False))
        if not ok and first is None:
            w=witnesses[0]
            first=dict(index=p['index'],phase=p['phase'],travel_m=p['path_distance_m'],
                has_triangle_overlap=stats[w['owner']]['surface_pairs']>0,**w)
        for w in witnesses:
            if w['below_permissible_cut_proven']:
                below.append(dict(index=p['index'],phase=p['phase'],travel_m=p['path_distance_m'],**w))
        out.append(dict(index=p['index'],phase=p['phase'],travel_m=p['path_distance_m'],
             centers_m=[list(c) for c in centers],pairs=stats,pass_proxy=ok,
             clearance_m=0. if any(row['surface_pairs'] or row['containment_hits'] for row in stats.values())
                         else nearest if math.isfinite(nearest) else None,
             witnesses=witnesses))
    decision=dict(status='unresolved',candidate_authorized=False,cut_floor_min_m=cut_floor)
    if first is None:
        decision.update(status='no_cut_needed',reason='Unchanged sampled trajectory clears both evaluated solids.')
    elif first['region'] in ('pinch_saddle','scoop_inner_floor','scoop_wall_below_cut_floor',
                              'socket_wall_below_cut_floor') or below:
        decision.update(status='fit_blocked',
            reason='Fixed gauge hits the saddle/floor or a verified collision lies below permissible relief stock.',
            blocking_witness=below[0] if below else first)
    else:
        decision.update(status='needs_stock_gate',
            reason='Rim/shoulder contact alone does not authorize material removal. Establish all collision depths and safe ligaments.')
    return dict(schema_version=1,mode='scoop_access_probe',
       source_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),policy_id=path['policy_id'],
       plan_sha256=path['policy_sha256'],policy_sha256=path['policy_sha256'],policy=path['policy'],
       rim_z_m=path['rim_z_m'],face_center_z_m=path['face_center_z_m'],pad=path['pad'],
       section_preflight=path['section_preflight'],relief_limits=path['relief_limits'],
       proxy_extent_m=[path['pad']['span_across_m'],path['pad']['span_along_m'],path['pad']['height_m']],
       samples=out,first_block=first,retreat_sample_indices=path['retreat_sample_indices'],
       status='pass' if first is None else 'blocked',pass_proxy=first is None,
       relief_decision=decision,below_cut_witness_count=len(below),
       containment_method='two oblique closed mesh parity rays for seven interior gauge probes plus obstacle vertices inside rounded gauge',
       clearance_basis='gauge vertex distances and conservative expanded-gauge surface check; not a continuous minimum',
       retreat_basis='same locked poses in reverse, static obstacles only; sampled results reused')
