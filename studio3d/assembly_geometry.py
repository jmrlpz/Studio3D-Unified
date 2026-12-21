"""Metric parametric solids for the bounded recessed-plate assembly.

Polygons are counterclockwise, unclosed, and represented in metres. The tray
wall shape, negative cutters, and independently removable scoop all derive
from the same dimensions; Blender evaluates their final surfaces.
"""
import math

STEPS = 64


def kidney_outline(center, size, indent, steps=STEPS):
    """Elliptic footprint with one actual inward turn, normalized to an exact AABB."""
    if not 0.08 <= indent <= 0.30 or min(size) <= 0 or steps < 24:
        raise ValueError('Unsupported kidney indentation, dimensions or samples')
    raw = []
    for i in range(steps):
        t = i * math.tau / steps
        delta = (t - math.pi/2 + math.pi) % math.tau - math.pi
        r = 1 - (1.9 * indent) * math.exp(-0.5*(delta/.29)**2)
        raw.append((r*math.cos(t), r*math.sin(t)))
    lo = [min(p[k] for p in raw) for k in range(2)]
    hi = [max(p[k] for p in raw) for k in range(2)]
    mapped = [tuple(center[k]+size[k]*((p[k]-lo[k])/(hi[k]-lo[k])-.5)
                    for k in range(2)) for p in raw]
    if not concave_turns(mapped):
        raise ValueError('A well contour must have a concave side')
    return mapped


def concave_turns(poly):
    return sum((b[0]-a[0])*(c[1]-b[1])-(b[1]-a[1])*(c[0]-b[0]) < -1e-12
               for a,b,c in zip(poly[-1:]+poly[:-1],poly,poly[1:]+poly[:1]))


def rounded_rectangle(length, width, corner, arc=12):
    pts=[]
    for j,(sx,sy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        cx=sx*(length/2-corner)
        cy=sy*(width/2-corner)
        for i in range(arc+1):
            a=(j+i/arc)*math.pi/2
            pts.append((cx+corner*math.cos(a),cy+corner*math.sin(a)))
    return pts


def loft(profile):
    """Closed mesh of ordered polygon rings; first faces down, last faces up."""
    n=len(profile[0][1])
    if n<3 or len(profile)<2 or any(len(ring)!=n for _,ring in profile):
        raise ValueError('Loft requires at least two compatible rings')
    vertices=[(x,y,z) for z,ring in profile for x,y in ring]
    faces=[tuple(reversed(range(n)))]
    for j in range(len(profile)-1):
        for i in range(n):
            k=(i+1)%n
            faces.append((j*n+i,j*n+k,(j+1)*n+k,(j+1)*n+i))
    faces.append(tuple(range(len(vertices)-n,len(vertices))))
    return vertices,faces


def body_mesh(body):
    l,w,h,r=(body[k] for k in ('length_m','width_m','height_m','corner_m'))
    edge=min(.002,h*.16,r*.25)
    shape=[(0,edge),(.08*h,.45*edge),(.21*h,0),
           (.78*h,0),(.94*h,.22*edge),(h,.7*edge)]
    return loft([(z,rounded_rectangle(l-2*d,w-2*d,r-d)) for z,d in shape])


def _well_scales(well, height):
    d=well['depth_m']
    floor=height-d
    return [(floor,.79),(floor+.07*d,.84),(floor+.22*d,.925),
            (height-.20*d,.98),(height,1.0),(height+.005,1.0)]


def _scaled(poly, center, scale):
    x,y=center
    return [(x+(a-x)*scale,y+(b-y)*scale) for a,b in poly]


def _scale_at(profile,z):
    for (a,f),(b,g) in zip(profile,profile[1:]):
        if a-1e-10<=z<=b+1e-10:
            return f+(g-f)*(z-a)/(b-a)
    raise ValueError('Insert ring must be inside the vertical well range')


def well_mesh(well,height):
    center=well['center_m']
    outline=kidney_outline(center,well['size_m'],well['indent'])
    return loft([(z,_scaled(outline,center,scale)) for z,scale in _well_scales(well,height)])


def _normal(a,b):
    x,y=b[0]-a[0],b[1]-a[1]
    n=math.hypot(x,y)
    if not n:
        raise ValueError('Repeated well outline vertex')
    return -y/n,x/n


def _inset(poly,distance):
    pts=[]
    for a,b,c in zip(poly[-1:]+poly[:-1],poly,poly[1:]+poly[:1]):
        n1,n2=_normal(a,b),_normal(b,c)
        q=1+n1[0]*n2[0]+n1[1]*n2[1]
        if q<.15:
            raise ValueError('Well curvature too tight for a stable inset')
        pts.append(tuple(b[k]+distance*(n1[k]+n2[k])/q for k in range(2)))
    return pts


def outline_distance(point,poly):
    """Distance from one point to the polygon boundary, unsigned."""
    distances=[]
    for a,b in zip(poly,poly[1:]+poly[:1]):
        x,y=b[0]-a[0], b[1]-a[1]
        u,v=point[0]-a[0],point[1]-a[1]
        t=max(0,min(1,(u*x+v*y)/(x*x+y*y)))
        distances.append(math.hypot(u-t*x,v-t*y))
    return min(distances)


def inside_outline(point,poly):
    x,y=point;inside=False
    for a,b in zip(poly,poly[1:]+poly[:1]):
        if ((a[1]>y)!=(b[1]>y)) and x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]:
            inside=not inside
    return inside


def _profile_samples(poly):
    return poly+[((a[0]+b[0])/2,(a[1]+b[1])/2)
                 for a,b in zip(poly,poly[1:]+poly[:1])]


def insert_mesh(insert,well,height):
    """Hollow scoop. Actual collisions are checked on the evaluated meshes."""
    shape=_well_scales(well,height)
    floor=shape[0][0]
    top=insert['seated_top_m']
    bottom=floor+.00022
    if top-bottom<.0024 or top>height+.00045:
        raise ValueError('Insufficient insert depth or excessive rim height')
    center=well['center_m']
    outline=kidney_outline(center,well['size_m'],well['indent'])
    gap=insert['clearance_m']
    wall=min(.00125,well['depth_m']*.21)
    bottom_thickness=min(.00120,(top-bottom)*.30)
    # Exterior, lip turn and inner floor form one closed shell, not an
    # intersecting collection of parts. Width changes only with the cavity.
    outer_heights=[bottom]+[z for z,_ in shape if bottom<z<top-.0004]+[top-.00025,top]
    exterior=[(z,gap+(wall*.34 if j==0 else 0))
              for j,z in enumerate(outer_heights)]
    interior=[(top,gap+wall),(top-.00048,gap+wall*1.08),
              (bottom+bottom_thickness+.00028,gap+wall*1.20),
              (bottom+bottom_thickness,gap+wall*1.45)]
    # Keep rings in monotone path on each side of the lip even for shallow wells.
    profile=[]
    closest=float('inf')
    for z,offset in exterior+interior:
        cavity=_scaled(outline,center,_scale_at(shape,min(z,height)))
        ring=_inset(cavity,offset)
        samples=_profile_samples(ring)
        distance=min(outline_distance(p,cavity) for p in samples)
        if distance<gap*.74 or not all(inside_outline(p,cavity) for p in samples):
            raise ValueError('Requested inset leaves insufficient physical clearance')
        profile.append((z,ring))
        if offset<=gap+wall*.34:
            closest=min(closest,distance)
    vertices,faces=loft(profile)
    return vertices,faces,dict(profile_sample_clearance_m=closest,
        clearance_measurement_basis='outer ring vertices and edge midpoints vs matching analytic cavity cross sections',
        vertical_floor_gap_m=bottom-floor, floor_thickness_m=bottom_thickness,
        nominal_wall_thickness_m=wall)


def _axis_loop(length, width, radius, center, major):
    poly=rounded_rectangle(length,width,radius,arc=8)
    if major:
        # Rotate rather than mirror the polygon so the loft stays CCW.
        return [(center[0]-v,center[1]+u) for u,v in poly]
    return [(center[0]+u,center[1]+v) for u,v in poly]


def _corridors(poly, center, axis, length, pinch_width):
    other=1-axis
    values=[[],[]]
    for place in [-.2,0,.2]:
        x=center[axis]+place*length
        hits=[]
        for a,b in zip(poly,poly[1:]+poly[:1]):
            if (a[axis]>x)!=(b[axis]>x):
                t=(x-a[axis])/(b[axis]-a[axis])
                hits.append(a[other]+t*(b[other]-a[other]))
        below=[y for y in hits if y<center[other]]
        above=[y for y in hits if y>center[other]]
        if not below or not above:
            return [0.,0.]
        values[0].append(center[other]-max(below)-pinch_width/2)
        values[1].append(min(above)-center[other]-pinch_width/2)
    return [min(v) for v in values]


def plan_pinchtab(insert,well,height):
    """Draft a rooted internal pinch saddle; never expand the insert exterior.

    The artificial 7 mm discs are conservative horizontal access witnesses
    against the inner-floor outline, not a 3D fingertip or comfort test.
    """
    verts,faces,base=insert_mesh(insert,well,height)
    inner_floor=[verts[j] for j in faces[-1]]
    floor=inner_floor[0][2]
    outline=[(p[0],p[1]) for p in inner_floor]
    rim=insert['seated_top_m']
    relief=min(.0034,rim-floor-.00065)
    if relief<.0025:
        raise ValueError('Insert too shallow for a 2.5 mm saddle below the protected rim')
    major=int(well['size_m'][1]>well['size_m'][0])
    pinch=1-major
    length=.015
    width=.004
    pad_r=.0035
    pad_offset=width/2+pad_r+.00030
    root_margin=.00060
    site=None
    for bias in (.22,.18,.26,.14):
        candidate=list(well['center_m'])
        candidate[major]+=bias*well['size_m'][major]
        root=_axis_loop(.0166,.005,.0022,candidate,major)
        points=_profile_samples(root)
        if not all(inside_outline(p,outline) and outline_distance(p,outline)>=root_margin
                   for p in points):
            continue
        corridors=_corridors(outline,candidate,major,length,width)
        if min(corridors)<2*pad_r+.00030:
            continue
        pad_margin=float('inf')
        for sign in (-1,1):
            c=candidate.copy()
            c[pinch]+=sign*pad_offset
            samples=[(c[0]+pad_r*math.cos(i*math.tau/32),c[1]+pad_r*math.sin(i*math.tau/32))
                     for i in range(32)]
            if not all(inside_outline(p,outline) for p in samples):
                break
            pad_margin=min(pad_margin,min(outline_distance(p,outline) for p in samples))
        else:
            if pad_margin>=.00015:
                site=(candidate,root,corridors,pad_margin)
                break
    if site is None:
        raise ValueError('Insert inner floor or opposed approach corridors are too narrow for the saddle')
    center,root,corridors,pad_margin=site
    embed=min(.00050,.44*base['floor_thickness_m'])
    foot=floor-embed
    top=floor+relief
    fillet=min(.00070,.24*relief)
    profile=[
        (foot,root),
        (floor+fillet*.13,root),
        (floor+fillet,_axis_loop(length,width,.0016,center,major)),
        (top-fillet,_axis_loop(length,width,.0016,center,major)),
        (top-fillet*.34,_axis_loop(.0147,.0037,.0015,center,major)),
        (top,_axis_loop(.0138,.00285,.0013,center,major)),
    ]
    points,polygons=loft(profile)
    rec=dict(id='scoop_pinchtab',target_id=insert['id'],union='EXACT',
        bounds_m=[[fn(p[i] for p in points) for i in range(3)] for fn in (min,max)],
        major_axis='xy'[major],center_m=center,length_m=length,pinch_width_m=width,
        root_length_m=.0166,root_width_m=.005,root_embed_m=embed,
        inner_floor_z_m=floor,top_z_m=top,headroom_m=rim-top,
        height_above_inner_floor_m=relief,accessible_face_height_m=relief-2*fillet,
        short_axis_clearance_m=corridors,
        artificial_pad_proxy=dict(checked=True,diameter_m=2*pad_r,clearance_m=pad_margin,
            basis='two 32-point horizontal discs in conservative inner-floor outline, not hand kinematics'))
    return points,polygons,root,rec


def exterior_samples(vertices,faces):
    """Deterministic witnesses of outside shell plus its lip, excluding bowl floor."""
    n=len(faces[0])
    outside_rings=len(vertices)//n - 4  # insert_mesh appends four inside rings.
    if outside_rings<2:
        raise ValueError('Insert exterior requires explicit outer sections')
    result=[]
    for f in faces[:1+outside_rings*n]:
        points=[vertices[i] for i in f]
        result.extend(points)
        result.extend(tuple((a[k]+b[k])*.5 for k in range(3))
                      for a,b in zip(points,points[1:]+points[:1]))
        result.append(tuple(sum(p[k] for p in points)/len(points) for k in range(3)))
    return sorted(set(result))
