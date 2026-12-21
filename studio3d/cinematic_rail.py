"""Author time-controlled, closed camera rails in Blender's +Z-up, metre convention."""
import math
import re
from .base import require


def _vector(v):
    require(isinstance(v,(list,tuple)) and len(v)==3 and all(isinstance(x,(int,float)) and math.isfinite(x) and abs(x)<1e5 for x in v),'Invalid XYZ in metres.')
    return list(map(float,v))


def prepare(req):
    fps=req['fps'];duration=req['duration_seconds'];keys=req['knots']
    require(isinstance(fps,int) and 1<=fps<=120 and 0<duration<=600 and abs(duration*fps-round(duration*fps))<1e-7,'Duration must be a positive whole number of output frames.')
    require(3<=len(keys)<=96,'Use at least three knots, at most 96.')
    require(8<=req.get('sensor_mm',36)<=100,'Invalid sensor.')
    out=[]
    for k in keys:
        t=float(k['seconds']);name=k['id']
        require(re.fullmatch('[A-Za-z][A-Za-z0-9_-]{0,47}',name) and all(q['id']!=name for q in out),'Use unique short knot IDs.')
        require(math.isfinite(t) and 0<=t<duration and (not out or t>out[-1]['seconds']),'Knot times must increase within [0,duration).')
        lens=float(k.get('lens_mm',35))
        require(math.isfinite(lens) and 12<=lens<=200,'Invalid lens.')
        out.append(dict(id=name,seconds=t,eye=_vector(k['eye']),aim=_vector(k['aim']),lens_mm=[lens]))
    require(out[0]['seconds']==0,'First knot starts at zero.')
    return dict(schema='studio3d.closed-camera-rail.v1',fps=fps,duration_seconds=float(duration),sensor_mm=req.get('sensor_mm',36),knots=out)


def sample(prep,t):
    d=prep['duration_seconds'];ks=prep['knots'];n=len(ks);local=t%d
    i=max(j for j,k in enumerate(ks) if k['seconds']<=local)
    def K(j):
        return ks[j%n],ks[j%n]['seconds']+((j//n)*d)
    before,t0=K(i-1);a,t1=K(i);b,t2=K(i+1);after,t3=K(i+2)
    seg=t2-t1;u=(local-t1)/seg;u2=u*u;u3=u**3
    def interp(key):
        m1=[(end-start)/(t2-t0) for end,start in zip(b[key],before[key])]
        m2=[(end-start)/(t3-t1) for end,start in zip(after[key],a[key])]
        return [(2*u3-3*u2+1)*v0+(u3-2*u2+u)*seg*dv0+(-2*u3+3*u2)*v1+(u3-u2)*seg*dv1
                for v0,dv0,v1,dv1 in zip(a[key],m1,b[key],m2)]
    eye=interp('eye');aim=interp('aim');lens=interp('lens_mm')[0]
    direction=[x-y for x,y in zip(aim,eye)]
    require(math.hypot(*direction)>.02 and math.hypot(direction[0],direction[1])>.02*math.hypot(*direction),'Degenerate or nearly vertical lens direction; reposition an aim/eye knot.')
    require(12<=lens<=200,'Interpolated focal length escaped 12–200mm.')
    return dict(seconds=t,eye=eye,aim=aim,lens_mm=lens,from_knot=a['id'])


def bake(req):
    p=prepare(req);n=round(p['duration_seconds']*p['fps'])
    return dict(schema='studio3d.baked-camera.v1',space='Blender Z-up metres, +Y inland',fps=p['fps'],
           frames=n,duration_seconds=p['duration_seconds'],sensor_mm=p['sensor_mm'],
           samples=[sample(p,i/p['fps']) for i in range(n+1)],loop_endpoint='last redundant control sample; do not render it twice')
