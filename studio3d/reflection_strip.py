"""Place an editable rectangular emitter for a chosen specular witness point."""
import argparse
import math
from pathlib import Path
import sys

from .base import encode, read, require


def _vector(x, name):
    require(isinstance(x,(list,tuple)) and len(x)==3
            and all(type(v) in (float,int) and -10_000. <= v <= 10_000. for v in x),
            'Expected finite three-vector '+name)
    return tuple(map(float,x))


def _dot(a,b):
    return sum(x*y for x,y in zip(a,b,strict=True))


def _mul(a,s):
    return tuple(x*s for x in a)


def _sub(a,b):
    return tuple(x-y for x,y in zip(a,b,strict=True))


def _cross(a,b):
    return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])


def _unit(v, minimum, problem):
    size=math.hypot(*v)
    require(size>=minimum,problem)
    return _mul(v,1/size)


def _number(x, lo, hi, name):
    require(type(x) in (float,int) and lo<=x<=hi, 'Out of range '+name)
    return float(x)


def plan(request):
    """World coordinates in metres; output local X/Y/Z basis columns for Blender."""
    require(isinstance(request,dict) and request.keys()=={
        'version','surface_point','surface_normal','eye','major_axis','distance_m','short_deg','long_deg'
    } and type(request['version']) is int and request['version']==1, 'Expected a reflection-strip v1 request')
    p=_vector(request['surface_point'],'surface_point')
    n=_unit(_vector(request['surface_normal'],'surface_normal'),1e-8,'Surface normal is degenerate')
    v=_unit(_sub(_vector(request['eye'],'eye'),p),.001,'Camera eye coincides with witness point')
    hint=_unit(_vector(request['major_axis'],'major_axis'),1e-8,'Long-axis hint is degenerate')
    distance=_number(request['distance_m'],.03,50.,'distance_m')
    short=_number(request['short_deg'],1.,70.,'short_deg')
    long=_number(request['long_deg'],short,100.,'long_deg')
    cosine=_dot(n,v)
    require(cosine>=.12,'Witness is back-facing or too grazing; choose a stable front-facing patch')
    # Reverse the camera sightline across the surface tangent plane. The lamp
    # then points local -Z toward the witness; choose a long axis in its plane.
    z=_unit(_sub(_mul(n,2*cosine),v),1e-8,'Unstable reflection direction')
    y=_unit(_sub(hint,_mul(z,_dot(hint,z))),.09,'Long-axis hint is almost parallel to light direction')
    x=_cross(y,z)
    pos=_sub(p,_mul(z,-distance))
    dims=[2*distance*math.tan(math.radians(deg)*.5) for deg in (short,long)]
    return dict(status='planned_only', model='paraxial_mirror_witness', center_m=list(pos),
                basis_xyz=[list(x),list(y),list(z)], dimensions_m=dims, incidence_cosine=cosine,
                visual_review='required', assumptions=['unobstructed light and camera rays',
                'one local surface normal', 'camera eye is a perspective point', 'radiance and power unset'])


def predict_source_reflection(planned, sample):
    """Advisory mirror ray versus one finite rectangular emitter; no raycasting."""
    require(isinstance(sample,dict) and sample.keys()=={'id','eye','surface_point','surface_normal'}
            and type(sample['id']) is str and 1<=len(sample['id'])<=120,
            'Expected named protected ray with eye, surface point and normal')
    p=_vector(sample['surface_point'],'surface_point')
    v=_unit(_sub(_vector(sample['eye'],'eye'),p),.001,'Protected eye coincides with sample')
    n=_unit(_vector(sample['surface_normal'],'surface_normal'),1e-8,'Degenerate protected normal')
    incidence=_dot(n,v)
    if incidence<.12:
        return dict(id=sample['id'],status='not_evaluable',mirror_hit=None,incidence_cosine=incidence)
    view_ray=_sub(_mul(n,2*incidence),v)
    x,y,z=planned['basis_xyz']
    denom=_dot(z,view_ray)
    if denom<=1e-9:
        return dict(id=sample['id'],status='outside_emitting_front',mirror_hit=False)
    ray_distance=_dot(z,_sub(planned['center_m'],p))/denom
    if ray_distance<=0.:
        return dict(id=sample['id'],status='behind_sample',mirror_hit=False)
    diff=_sub(_sub(p,_mul(view_ray,-ray_distance)),planned['center_m'])
    u,v=_dot(x,diff),_dot(y,diff)
    dx,dy=planned['dimensions_m']
    edge=max(abs(u)/(dx*.5),abs(v)/(dy*.5))
    return dict(id=sample['id'],status='inside_rectangle' if edge<=1. else 'outside_rectangle',
                mirror_hit=edge<=1., projected_xy_m=[u,v], rectangle_extent_ratio=edge)


def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('request',type=Path)
    ap.add_argument('--protect',type=Path,help='optional JSON array of named mirror witness rays')
    a=ap.parse_args(argv)
    try:
        r=plan(read(a.request))
        if a.protect:
            samples=read(a.protect)
            require(isinstance(samples,list) and 1<=len(samples)<=24,'Supply 1..24 protected samples')
            rows=[predict_source_reflection(r,s) for s in samples]
            require(len({s['id'] for s in rows})==len(rows),'Use unique protected witness IDs')
            r['protected_rays']=rows
        print(encode(r))
    except (OSError,TypeError,ValueError) as e:
        print(encode(dict(error=str(e))),file=sys.stderr)
        return 2
    return 0


if __name__=='__main__':
    raise SystemExit(main())
