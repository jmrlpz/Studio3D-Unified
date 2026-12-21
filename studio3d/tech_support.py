"""Whole-footprint static support and bounded graded-bed correction (metres)."""
from __future__ import annotations

from collections import defaultdict
import math

EPS = 1e-9
NATIVE_MARGIN = 2e-6


def _check(condition, msg):
    if not condition:
        raise ValueError(msg)


def _cross(a, b, p):
    return (b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0])


def _area(poly):
    if len(poly) < 3:
        return 0.
    return .5*sum(_cross(poly[0], poly[i], poly[i+1]) for i in range(1,len(poly)-1))


def _xy_bounds(poly):
    x,y = zip(*((p[0], p[1]) for p in poly))
    return min(x),min(y),max(x),max(y)


def _positive_intersection(a, b):
    return min(a[2],b[2])-max(a[0],b[0]) > EPS and min(a[3],b[3])-max(a[1],b[1]) > EPS


def _cut(poly, sign):
    """Intersect a convex polygon with the nonnegative affine half-plane."""
    if not poly:
        return []
    out=[]
    a=poly[-1]
    da=sign(a)
    for b in poly:
        db=sign(b)
        if (da>=0) != (db>=0):
            t=da/(da-db)
            out.append((a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t))
        if db>=0:
            out.append(b)
        a,da=b,db
    return out


def _intersection(subject, clipping):
    for a,b in zip(clipping,(*clipping[1:],clipping[0])):
        subject=_cut(subject,lambda p:_cross(a,b,p))
        if len(subject)<3:
            return []
    return subject


def _plane(a,b,c):
    d=_cross(a,b,c)
    u=((b[2]-a[2])*(c[1]-a[1])-(c[2]-a[2])*(b[1]-a[1]))/d
    v=((b[0]-a[0])*(c[2]-a[2])-(c[0]-a[0])*(b[2]-a[2]))/d
    return lambda p: a[2]+(p[0]-a[0])*u+(p[1]-a[1])*v


def _footprint(points):
    _check(3 <= len(points) <= 256 and all(len(p)==3 and all(math.isfinite(x) for x in p)
           for p in points),'Expected 3..256 ordered finite XYZ footprint vertices')
    poly=[tuple(p) for p in points]
    _check(len(set(p[:2] for p in poly))==len(poly),'Repeated projected footprint vertex')
    if _area(poly)<0:
        poly.reverse()
    magnitude=_area(poly)
    _check(magnitude>EPS,'Footprint must project to nonzero XY area')
    for a,b in zip(poly,(*poly[1:],poly[0])):
        _check(math.hypot(b[0]-a[0],b[1]-a[1])>EPS and all(_cross(a,b,p)>=-EPS for p in poly),
               'Footprint must be an ordered convex polygon')
    a,b,c=max(((poly[0],poly[i],poly[i+1]) for i in range(1,len(poly)-1)),key=lambda t:_cross(*t))
    _check(_cross(a,b,c)>EPS,'Degenerate footprint plane')
    plane=_plane(a,b,c)
    _check(all(abs(plane(p)-p[2])<=NATIVE_MARGIN for p in poly),'Vertices do not form one planar base')
    return poly,plane,magnitude


def measure_footprint(footprint, triangles, *, sign=1, threshold_m=0., origin=None):
    """Clip terrain triangles in XY and evaluate signed clearance at all intersection vertices.

    sign=+1 measures the footprint above substrate; sign=-1 measures cover
    above a reference slab. Input triangles represent upwards supporting surfaces.
    Their coverage inside a convex, planar footprint must be single-valued.
    """
    _check(sign in (-1,1) and math.isfinite(threshold_m),'Invalid clearance measurement')
    poly,base,total=_footprint(footprint)
    footprint_xy=[p[:2] for p in poly]
    bounds=_xy_bounds(poly)
    target_tol=max(2e-9,total*2e-7)
    pieces=[]
    minimum,maximum=None,None
    minimum_xy=maximum_xy=None
    scanned=0
    covered=under=0.
    for tri in triangles:
        scanned+=1
        _check(scanned<=1_000_000,'Terrain scan budget exceeded')
        _check(len(tri)==3 and all(len(p)==3 and all(math.isfinite(v) for v in p) for p in tri),
               'Expected finite XYZ terrain triangles')
        if not _positive_intersection(bounds,_xy_bounds(tri)):
            continue
        raw=_cross(*tri)
        if raw<=EPS:
            continue
        xy=[p[:2] for p in tri]
        clipped=_intersection(xy,footprint_xy)
        area=max(0.,_area(clipped))
        if area<=EPS:
            continue
        _check(len(pieces)<4096,'Footprint triangle budget exceeded; subdivide the footprint')
        top=_plane(*tri)
        def gap(p):
            return sign*(base(p)-top(p))
        b=_xy_bounds(clipped)
        pieces.append((b,clipped,tuple(tri)))
        covered+=area
        under+=max(0.,_area(_cut(clipped,lambda p: threshold_m-gap(p)))) if any(
            gap(p)<threshold_m for p in clipped) else 0.
        for p in clipped:
            value=gap(p)
            if minimum is None or value<minimum:
                minimum,minimum_xy=value,p
            if maximum is None or value>maximum:
                maximum,maximum_xy=value,p

    overlap=0.
    active=[]
    pairs=0
    for b,p,_ in sorted(pieces,key=lambda piece:piece[0][0]):
        active=[(q,c) for q,c in active if q[2]-b[0]>EPS]
        for q,c in active:
            pairs+=1
            _check(pairs<=750000,'Footprint overlap budget exceeded; subdivide the footprint')
            if _positive_intersection(b,q):
                overlap+=max(0.,_area(_intersection(p,c)))
                if overlap>target_tol:
                    break
        if overlap>target_tol:
            break
        active.append((b,p))
    # Summed area is a union only after positive-area XY layers are ruled out.
    ambiguous=overlap>target_tol
    missing=None if ambiguous else max(0., total-covered)

    def sample(p):
        if p is None:
            return None
        if any(_cross(a,b,p)<-EPS for a,b in zip(footprint_xy,(*footprint_xy[1:],footprint_xy[0]))):
            return None
        z=[]
        for _,_,tri in pieces:
            a,b,c=tri
            if min(_cross(a,b,p),_cross(b,c,p),_cross(c,a,p))>=-EPS:
                z.append(_plane(*tri)(p))
        if not z or max(z)-min(z)>NATIVE_MARGIN:
            return None
        return sign*(base(p)-sum(z)/len(z))

    def witness(p):
        if p is None:
            return None
        edge=any(abs(_cross(a,b,p))<=max(EPS,math.dist(a,b)*1e-7)
                 for a,b in zip(footprint_xy,(*footprint_xy[1:],footprint_xy[0])))
        return {'xy_m':list(p),'location':'edge' if edge else 'interior'}

    centroid=tuple(sum(p[i] for p in poly)/len(poly) for i in (0,1))
    return {'coverage':'overlapping_layers' if ambiguous else
                       'incomplete' if missing>target_tol else 'complete',
            'footprint_m2':total,'missing_m2':missing,'triangle_pieces':len(pieces),
            'coverage_area_tolerance_m2':target_tol,
            'min_gap_m':minimum,'max_gap_m':maximum,
            'min_gap_witness':witness(minimum_xy),'max_gap_witness':witness(maximum_xy),
            'below_threshold_m2':None if ambiguous else min(total,under),
            'threshold_m':threshold_m,'centroid_gap_m':sample(centroid),
            'corner_gaps_m':[sample(p) for p in footprint_xy],
            'subject_origin_xy_gap_m':sample(origin),
            'origin_z_minus_base_plane_m':None if origin is None else origin[2]-base(origin)}


def _policy(spec, defaults):
    _check(isinstance(spec,dict) and set(spec)<=set(defaults),'Unexpected support settings')
    out={**defaults,**spec}
    _check(all(type(x) in (int,float) and math.isfinite(x) and 0<=x<=10 for x in out.values()),
           'Expect bounded nonnegative numeric metres')
    return out


def _world_triangles(obj, *, facing=1, raw_only=False):
    import bpy
    _check(obj.type=='MESH','Support expects meshes')
    ev=obj if raw_only else obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    m=ev.data if raw_only else ev.to_mesh()
    try:
        m.calc_loop_triangles()
        _check(len(m.loop_triangles)<=1_000_000 and len(m.vertices)<=2_000_000,'Mesh triangle/vertex budget exceeded')
        world=ev.matrix_world
        _check(abs(world.to_3x3().determinant())>1e-12,'Singular mesh transform')
        verts=[tuple(world@v.co) for v in m.vertices]
        _check(all(math.isfinite(x) for v in verts for x in v),'Non-finite mesh geometry')
        for t in m.loop_triangles:
            a,b,c=(verts[i] for i in t.vertices)
            yield (a,b,c) if facing==1 else (c,b,a)
    finally:
        if not raw_only:
            ev.to_mesh_clear()


def audit_planar_support(terrain, subject, spec):
    """Native audit of a rigid object's explicit ordered planar base."""
    _check(terrain!=subject and subject.type=='MESH','Use two distinct meshes')
    ids=spec.get('base_vertices')
    _check(isinstance(ids,(list,tuple)) and len(ids)>=3 and all(
        type(i) is int and 0<=i<len(subject.data.vertices) for i in ids) and len(set(ids))==len(ids),
        'Select ordered base_vertices from the mesh')
    _check(not subject.modifiers and not subject.data.shape_keys,'Apply base mesh modifiers and shape keys first')
    policy=_policy({k:v for k,v in spec.items() if k!='base_vertices'},
                   {'max_float_m':.005,'max_embed_m':.001,'max_translation_m':.05})
    world=subject.matrix_world
    footprint=[tuple(world@subject.data.vertices[i].co) for i in ids]
    r=measure_footprint(footprint,_world_triangles(terrain),origin=tuple(world.translation))
    a,b=r['min_gap_m'],r['max_gap_m']
    if r['coverage']!='complete':
        status=r['coverage']
    elif a < -policy['max_embed_m']-NATIVE_MARGIN:
        status='penetration'
    elif a > policy['max_float_m']+NATIVE_MARGIN:
        status='floating'
    elif b > policy['max_float_m']+NATIVE_MARGIN:
        status='partial_contact'
    else:
        status='within_tolerance'
    r.update(classification=status,policy=policy)
    return r


def _movement_allowed(objects):
    _check(len(set(objects))==len(objects), 'Repeated movable object')
    for obj in objects:
        _check(not obj.parent and not obj.children and not obj.constraints and not obj.animation_data,
               f'{obj.name}: animated, constrained or parented assemblies need explicit manual correction')


def correct_planar_support(terrain, subject, spec):
    """Seat close-fitting rigid feet; never lift over a ridge and leave unsupported corners."""
    import bpy
    before=audit_planar_support(terrain,subject,spec)
    p=before['policy']
    if before['classification']=='within_tolerance':
        return {'before':before,'after':before,'correction':'not_needed','translation_z_m':0.}
    _check(before['coverage']=='complete','Refuse corrective motion on incomplete or layered terrain')
    gap=before['min_gap_m']
    delta=-gap
    _check(abs(delta)<=p['max_translation_m']+NATIVE_MARGIN,'Corrective lift or drop exceeds movement limit')
    _check(before['max_gap_m']+delta<=p['max_float_m']+NATIVE_MARGIN,
           'Moving this rigid foot would leave unsupported areas; reshape the bed or author a foundation')
    _movement_allowed((subject,))
    previous=subject.matrix_world.copy()
    try:
        subject.location.z+=delta
        bpy.context.view_layer.update()
        after=audit_planar_support(terrain,subject,spec)
        _check(after['classification']=='within_tolerance','Native verification failed after motion')
    except Exception:
        subject.matrix_world=previous
        bpy.context.view_layer.update()
        raise
    return {'before':before,'after':after,'correction':'seated','translation_z_m':delta}


def _bed_policy(spec):
    p=_policy(spec,{'min_cover_m':.02,'embed_m':.001,'max_lower_m':.2,'max_fill_m':.3})
    _check(p['min_cover_m']>NATIVE_MARGIN and p['embed_m']>NATIVE_MARGIN,
           'Use positive minimum cover and explicit positive basal embed')
    return p


def _box_top(plinth, ids):
    import bpy
    _check(plinth.type=='MESH','Use a rigid plinth mesh')
    ev=plinth.evaluated_get(bpy.context.evaluated_depsgraph_get())
    m=ev.to_mesh()
    try:
        _check(len(m.vertices)<=16000 and len(m.polygons)<=16000,'Plinth geometry budget exceeded')
        xyz=[tuple(ev.matrix_world@v.co) for v in m.vertices]
        _check(xyz and all(math.isfinite(x) for p in xyz for x in p),'Invalid plinth')
        peak=max(z for _,_,z in xyz)
        floor=min(z for _,_,z in xyz)
        if ids is None:
            tops=[tuple(p.vertices) for p in m.polygons if all(abs(xyz[i][2]-peak)<=NATIVE_MARGIN
                                                                for i in p.vertices)]
            _check(len(tops)==1,'Select ordered evaluated plinth_top_indices for a split top')
            ids=tops[0]
    finally:
        ev.to_mesh_clear()
    _check(isinstance(ids,(list,tuple)) and len(set(ids))==len(ids) and all(
        type(i) is int and 0<=i<len(xyz) and abs(xyz[i][2]-peak)<=NATIVE_MARGIN for i in ids),
        'Select ordered plinth top vertices at the highest horizontal plane')
    poly,_,_=_footprint([(xyz[i][0],xyz[i][1],peak) for i in ids])
    return poly,peak,peak-floor


def _soil_shell(soil):
    _check(soil.type=='MESH' and not soil.modifiers and not soil.data.shape_keys,
           'Use an applied soil mesh, no topology or deformation modifiers')
    m=soil.data
    _check(0<len(m.polygons)<=4096 and 0<len(m.vertices)<=8192,'Graded bed mesh budget exceeded')
    verts=[tuple(soil.matrix_world@v.co) for v in m.vertices]
    _check(all(math.isfinite(x) for p in verts for x in p),'Invalid soil geometry')
    edges=defaultdict(list)
    m.calc_loop_triangles()
    for f in m.polygons:
        ids=tuple(f.vertices)
        for a,b in zip(ids,(*ids[1:],ids[0])):
            edges[min(a,b),max(a,b)].append((a,b))
    _check(len({v for pair in edges for v in pair})==len(verts),'Soil has loose or unused vertices')
    if not any(len(x)==1 for x in edges.values()):
        _check(all(len(x)==2 and x[0]==x[1][::-1] for x in edges.values()),'Invalid closed soil winding')
        return verts,None
    _check(all(len(x)==1 or (len(x)==2 and x[0]==x[1][::-1]) for x in edges.values()),
           'Soil top must be a consistently wound manifold disk')
    xy=[(a,b) for ns in edges.values() if len(ns)==1 for a,b in ns]
    following=dict(xy)
    _check(len(following)==len(xy) and len(set(following.values()))==len(xy),
           'Soil has branched boundary')
    start=next(iter(following))
    ids=[start]
    for _ in range(len(xy)-1):
        nxt=following[ids[-1]]
        _check(nxt!=start,'Soil must have one outer boundary and no holes')
        ids.append(nxt)
    _check(following[ids[-1]]==start and len(set(ids))==len(xy),'Soil must have a single ring')
    _check(all(_cross(*(verts[i] for i in t.vertices))>EPS for t in m.loop_triangles),
           'Open grade must consist entirely of upward top triangles')
    return verts,ids


def _grade_domain(verts, ring, floor):
    template=verts if ring is None else [verts[i] for i in ring]
    pts=sorted(set((p[0],p[1]) for p in template))
    _check(len(pts)>=3,'Invalid soil extent')
    def chain(points):
        out=[]
        for p in points:
            while len(out)>1 and _cross(out[-2],out[-1],p)<=EPS:
                out.pop()
            out.append(p)
        return out
    hull=chain(pts)[:-1]+chain(reversed(pts))[:-1]
    poly=[(*p,floor) for p in hull]
    if ring is not None:
        original=[(*verts[i][:2],floor) for i in ring]
        _footprint(original)
        _check(abs(_area(original)-_area(poly))<=max(EPS,_area(poly)*2e-7),
               'Open soil requires convex footprint; segment more complex beds')
    return poly


def audit_graded_bed(soil, plinth, spec, *, plinth_top_indices=None):
    """Distinguish missing soil cover from seat/ground float and intentional embed."""
    _check(soil!=plinth,'Soil and plinth must be distinct')
    policy=_bed_policy(spec)
    plate,plate_z,thickness=_box_top(plinth,plinth_top_indices)
    verts,ring=_soil_shell(soil)
    q=_grade_domain(verts,ring,plate_z)
    plate_overlap=_area(_intersection([p[:2] for p in q],[p[:2] for p in plate]))
    cover=measure_footprint(q,_world_triangles(soil,raw_only=True),sign=-1,threshold_m=policy['min_cover_m'])
    bottom=None
    if ring is None:
        # Downward-facing surface(s), turned CCW for identical projected analysis.
        bottom=measure_footprint(q,_world_triangles(soil,facing=-1,raw_only=True))
    flat_support=measure_footprint(q,(t for t in _world_triangles(plinth) if
                                    all(abs(v[2]-plate_z)<=NATIVE_MARGIN for v in t)))
    has_full_substrate=(_area(q)-plate_overlap<=max(2e-9,_area(q)*2e-7)
                        and flat_support['coverage']=='complete')
    missing=cover['coverage']!='complete'
    if missing or not has_full_substrate:
        classification='invalid_grade_domain' if missing else 'unsupported_grade_overhang'
    elif cover['min_gap_m']<policy['min_cover_m']-NATIVE_MARGIN:
        classification='exposed_plinth' if cover['min_gap_m'] < -NATIVE_MARGIN else 'insufficient_cover'
    elif bottom is None:
        classification='open_grade_surface'
    elif bottom['coverage']!='complete':
        classification='unverified_soil_base'
    elif bottom['min_gap_m'] < -NATIVE_MARGIN:
        classification='floating_soil'
    elif (bottom['max_gap_m']>policy['embed_m']+NATIVE_MARGIN or
          bottom['min_gap_m']<policy['embed_m']-NATIVE_MARGIN):
        classification='unexpected_baseline_embed'
    else:
        classification='supported_with_intentional_embed'
    penetration=measure_footprint(q,_world_triangles(soil,raw_only=True),sign=-1)
    return {'classification':classification,'cover':cover,'soil_base':bottom,'plinth_top_m':plate_z,
            'plinth_thickness_m':thickness,'plinth_exposed_m2':penetration['below_threshold_m2'],
            'soil_plan_area_m2':_area(q),'plinth_supported_area_m2':plate_overlap,
            'evaluated_flat_plinth_support':flat_support,'policy':policy,
            'soil':soil.name,'plinth':plinth.name}


def correct_graded_bed(soil, plinth, spec, *, attached=(), plinth_top_indices=None):
    """Lower a horizontal plinth if needed, and close the original grade over it.

    Only open convex soil surfaces are automatically converted. A closed bed
    with ambiguous gaps or depths is diagnosed but never silently reshaped.
    """
    import bpy
    import bmesh
    from mathutils import Vector

    before=audit_graded_bed(soil,plinth,spec,plinth_top_indices=plinth_top_indices)
    if before['classification']=='supported_with_intentional_embed':
        return {'before':before,'after':before,'correction':'not_needed'}
    _check(before['classification'] in ('exposed_plinth','insufficient_cover','open_grade_surface')
           and before['soil_base'] is None,'Only valid, fully supported open soil surfaces can be closed automatically')
    p=before['policy']
    verts,ring=_soil_shell(soil)
    delta=min(0.,before['cover']['min_gap_m']-p['min_cover_m']-NATIVE_MARGIN)
    _check(-delta<=p['max_lower_m'],'Required plinth lowering exceeds limit')
    _check(p['embed_m']<before['plinth_thickness_m']-NATIVE_MARGIN,'Intentional embed exceeds plinth thickness')
    lower=before['plinth_top_m']+delta-p['embed_m']
    fill=max(z for _,_,z in verts)-lower
    _check(fill<=p['max_fill_m'],'Generated soil thickness would exceed limit')
    attached=tuple(attached)
    _movement_allowed((soil,plinth,*attached))
    original=soil.data
    specimen=original.copy()
    specimen.name=original.name+' (graded volume)'
    bm=bmesh.new()
    prev=[obj.matrix_world.copy() for obj in (plinth,*attached)]
    try:
        bm.from_mesh(specimen)
        bm.verts.ensure_lookup_table()
        ordered=[bm.verts[i] for i in ring]
        inv=soil.matrix_world.inverted()
        below=[bm.verts.new(inv@Vector((*verts[i][:2],lower))) for i in ring]
        material_index=original.polygons[0].material_index
        bm.faces.new(tuple(reversed(below))).material_index=material_index
        for i in range(len(ring)):
            j=(i+1)%len(ring)
            bm.faces.new((ordered[j],ordered[i],below[i],below[j])).material_index=material_index
        bm.to_mesh(specimen)
        specimen.update()
        soil.data=specimen
        for obj in (plinth,*attached):
            obj.location.z+=delta
        bpy.context.view_layer.update()
        after=audit_graded_bed(soil,plinth,spec,plinth_top_indices=plinth_top_indices)
        _check(after['classification']=='supported_with_intentional_embed','Corrected soil failed native validation')
        matched=all(math.dist(tuple(soil.matrix_world@v.co),xyz)<=NATIVE_MARGIN
                    for v,xyz in zip(specimen.vertices[:len(verts)],verts))
        _check(matched,'Original soil vertices changed unexpectedly')
    except Exception:
        soil.data=original
        for obj,matrix in zip((plinth,*attached),prev):
            obj.matrix_world=matrix
        bpy.data.meshes.remove(specimen)
        bpy.context.view_layer.update()
        raise
    finally:
        bm.free()
    return {'before':before,'after':after,'correction':'lower_and_fill_open_grade',
            'translation_z_m':delta,'generated_depth_m':fill,'original_top_vertices_preserved':len(verts),
            'attached_moved':[obj.name for obj in attached]}
