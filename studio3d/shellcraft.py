"""Pure Python topology for paired breaks in thick, axis-framed native shells."""
from math import isclose, isfinite, tau


def angular_shell(angles, rows, outside, inside, low, high, *, periodic=False,
                  finish=lambda side, a,b: 0, rim_round=.0, rim_steps=5, axis_floor=None, section=None):
    """Return vertices, quads and material IDs for a closed hollow-wall segment.

    Angles are strictly increasing, unwrapped radians. Omit the duplicated endpoint
    when periodic. outside/inside(theta,u) each return a 3-tuple; u is normalized
    height, and low/high(theta) define an evaluated subsurface band. A nonperiodic
    strip has sealed end walls; keep a nonzero tip and avoid umbilical collapse.
    rim_round controls how far caps recede toward their smooth Coons-like profile;
    use zero when the boundary is a newly fractured rather than original surface.
    axis_floor=(lower_xyz, upper_xyz) fan-closes the basin floor for a complete ring.
    section(angle, u, fraction, is_top, base_xyz) may shape cap interiors; endpoints
    stay locked to their actual wall vertices. Geometry callbacks must produce
    monotone, outward-facing surfaces. Validate
    intersections and thickness in the specific receiving scene.
    """
    angles=list(angles)
    if type(rows) is not int or rows<2 or len(angles)<(3 if periodic else 2):
        raise ValueError("at least two height segments and sufficient angles required")
    if (any(not isfinite(a) for a in angles) or angles[-1]-angles[0] >= tau
            or any(b<=a for a,b in zip(angles,angles[1:]))):
        raise ValueError("angles must increase; do not duplicate periodic endpoint")
    if not 0 <= rim_round <= .20 or type(rim_steps) is not int or not 1<=rim_steps<=16:
        raise ValueError("rim_round must be in [0,.20], rim_steps in 1..16")
    n=len(angles);h=rows+1;stride=2*h+(2 if axis_floor is None else 1)*max(0,rim_steps-1)
    if axis_floor is not None and not periodic:
        raise ValueError("axis_floor requires a complete ring")
    verts=[];faces=[];ids=[]
    def add(face,side,a,b):
        faces.append(face);ids.append(finish(side,a,b))
    def blend(a,b,t):
        return tuple((1.0-t)*x+t*y for x,y in zip(a,b))
    def point(p):
        pp=tuple(p)
        if len(pp)!=3 or not all(isfinite(v) for v in pp):
            raise ValueError("each surface point must be finite XYZ")
        return pp
    for angle in angles:
        a,b=low(angle),high(angle)
        if not (0<=a<b<=1) or isclose(a,b,abs_tol=1e-6):
            raise ValueError("each band must have positive extent within [0,1]")
        us=[a+(b-a)*v/rows for v in range(h)]
        q=[point(outside(angle,u)) for u in us]
        p=[point(inside(angle,u)) for u in us]
        verts.extend(q+p)
        for k,ui in ((0,a),(h-1,b)):
            if axis_floor is not None and not k:continue
            # fractional interpolation of wall thickness for cross-section layers.
            for j in range(1,rim_steps):
                f=j/rim_steps
                pt=blend(q[k],p[k],f)
                if rim_round:
                    near=blend(q[1 if k==0 else -2],p[1 if k==0 else -2],f)
                    pt=tuple(x+rim_round*4*f*(1-f)*(x-y) for x,y in zip(pt,near))
                if section is not None:
                    pt=point(section(angle,ui,f,k!=0,pt))
                verts.append(pt)
    def cap(col,top):
        s=col*stride;i=h-1 if top else 0;k=s+2*h+(rim_steps-1 if top and axis_floor is None else 0)
        return [s+i,*range(k,k+rim_steps-1),s+h+i]
    if axis_floor is not None:
        a,b=axis_floor
        centers=[len(verts),len(verts)+1];verts.extend((point(a),point(b)))
    for i in range(n if periodic else n-1):
        j=(i+1)%n;ic=i*stride;jc=j*stride
        a=angles[i];b=angles[j]
        for k in range(rows):
            add((ic+k,jc+k,jc+k+1,ic+k+1),"outside",a,b)
            add((ic+h+k,ic+h+k+1,jc+h+k+1,jc+h+k),"inside",a,b)
        ti,tj=cap(i,True),cap(j,True)
        for k in range(rim_steps):
            add((ti[k],tj[k],tj[k+1],ti[k+1]),"top",a,b)
        if axis_floor is not None:
            add((ic,centers[0],jc),'bottom',a,b)
            add((ic+h,jc+h,centers[1]),'inside',a,b)
            continue
        bi,bj=cap(i,False),cap(j,False)
        for k in range(rim_steps):
            add((bi[k],bi[k+1],bj[k+1],bj[k]),"bottom",a,b)
    if not periodic:
        # A single ngon closes the wall cross-section (typically near planar).
        # The end contour cannot fan quads independently without a T junction.
        def end(col,flip):
            s=col*stride
            seq=[*range(s,s+h-1),*cap(col,True),*range(s+2*h-2,s+h,-1),
                 *list(reversed(cap(col,False)))[:-1]]
            if flip:seq.reverse()
            a=angles[col];add(tuple(seq),"end",a,a)
        end(0,False)
        end(n-1,True)
    return verts,faces,ids
