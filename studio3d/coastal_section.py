"""Fractured coastal foundation in local metres (X east, Y inland, Z up).
An authored, joint-controlled coastal cross-section, NOT a geological time simulation.
Closed mesh consists of top, face, bottom and explicitly labelled end/inland cuts.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

def sat(x): return min(1., max(0., x))
def smooth(x):
    x=sat(x)
    return x*x*(3-2*x)
def bell(v, width): return math.exp(-(v/width)**2)
def mix(a,b,u): return a+(b-a)*u

@dataclass(frozen=True)
class Footing:
    xmin: float
    xmax: float
    ymin: float
    ymax: float
    z: float=0.
    def __post_init__(self):
        if not all(math.isfinite(v) for v in vars(self).values()) or self.xmin>=self.xmax or self.ymin>=self.ymax:
            raise ValueError("Footing must be a finite, ordered closed rectangle")
    def distance(self,x,y):
        return math.hypot(max(self.xmin-x,0,x-self.xmax),max(self.ymin-y,0,y-self.ymax))

SEATS=(Footing(-2.8,-1.2,-.28,.58),Footing(1.2,2.8,-.28,.58))

@dataclass(frozen=True)
class ServiceCorridor:
    """Author-specified excavated bearing strip; rock below the final walkable slab, not a new path."""
    xmin: float=-2.66
    xmax: float=2.66
    ymin: float=-5.25
    ymax: float=6.1
    top_limit: float=-.09
    nominal_depth: float=.11
    def __post_init__(self):
        if not all(math.isfinite(v) for v in vars(self).values()) or self.xmin>=self.xmax or self.ymin>=self.ymax or not (.02<=self.nominal_depth<=.65):
            raise ValueError("Invalid excavated corridor")
    def distance(self,x,y):
        return math.hypot(max(self.xmin-x,0,x-self.xmax),max(self.ymin-y,0,y-self.ymax))

class CoastalSection:
    """Editable parametric joint traces and erodibility beds. Use immutable seed/inputs for comparison."""
    def __init__(self,seed=43,footings=SEATS,length=19.,inland=6.,tide=-2.15,corridor=None):
        if type(seed) is not int or not (0<=seed<2**31) or not(8<=length<=100 and 3<=inland<=40 and -8<tide<-.2):
            raise ValueError("Unsupported extent, tide or seed")
        self.seed,self.length,self.inland,self.tide=seed,length,inland,tide
        self.seats=tuple(footings);self.corridor=corridor;r=random.Random(seed)
        if corridor and not (-length*.5+1.0<corridor.xmin<corridor.xmax<length*.5-1.0 and corridor.ymax+.6<inland and corridor.ymin<0):
            raise ValueError("Corridor exceeds domain or extends beyond usable coastal grade")
        if corridor and any(a.z>corridor.top_limit and corridor.distance((a.xmin+a.xmax)*.5,(a.ymin+a.ymax)*.5)<1 for a in self.seats):
            raise ValueError("Bearing datum conflicts with protected shoe clearance; set it to the foundation bottom")
        if len(self.seats)>32: raise ValueError("Too many bearing pads")
        for a in self.seats:
            if not (-length*.5+.35<a.xmin<a.xmax<length*.5-.35 and a.ymax+.35<inland and -1.08<a.ymin):
                raise ValueError("Footing outside supported landward bearing zone")
            for b in self.seats:
                if a is not b and a.z!=b.z and not (a.xmin>b.xmax+1.8 or a.xmax<b.xmin-1.8 or a.ymin>b.ymax+1.8 or a.ymax<b.ymin-1.8):
                    raise ValueError("Conflicting nearby bearing elevations")
        self.phi=r.uniform(-1.5,1.5)
        self.joints=[]
        x=-length*.5-3
        while x<length*.5+3:
            # Fracture intersection drifts with depth; controlled heave on each block.
            self.joints.append((x,r.uniform(-.33,.33),r.uniform(.14,.30),r.uniform(.37,1.45),r.uniform(-.58,.59),r.uniform(-.23,.26)))
            x+=r.uniform(.95,2.75)
        # Keep main beds from the same random stream; secondary brittle spall zones get their own stable stream.
        rr=random.Random(seed+2903)
        self.spalls=[(rr.uniform(-length*.54,length*.54),rr.uniform(-3.5,.54),
                      rr.uniform(.33,1.55),rr.uniform(.18,.77),rr.uniform(-.7,.55),
                      rr.uniform(.12,.51),rr.uniform(.35,.90),rr.uniform(-.85,.85))
                     for _ in range(round(length*4.5))]
        self.beds=[]
        h=-6.
        while h<2:
            self.beds.append((h,r.uniform(-.12,.13),r.uniform(.16,.42),r.uniform(-.9,.32),r.uniform(-1,1)))
            h+=r.uniform(.42,1.08)
    def _blocks(self,x,z):
        a=self.phi
        traces=[q[0]+q[1]*z+.033*math.sin(2.7*z+q[0]+a) for q in self.joints]
        # High-dip families may locally cross. Crossing is resolved by taking strongest gouge.
        k=min(range(len(traces)),key=lambda i:abs(x-traces[i]))
        d=x-traces[k]; q=self.joints[k];v=abs(d)/q[2]
        cut=q[3]*(1.-sat(v))**1.35
        left=max((t,i) for i,t in enumerate(traces) if t<=x) if min(traces)<=x else (traces[0],0)
        i=left[1];p=self.joints[i]
        offset=mix(q[4],self.joints[max(0,k-1)][4],1.-smooth((d+.065)/.13))
        return cut,(p[4] if abs(d)>.065 else offset),p[5],sat(1.-v)
    def front(self,x):
        p=self.phi
        base=-3.15-.42*math.sin(.74*x+p)-.25*math.cos(1.12*x-p)+.7*bell(x+2.3-p,1.48)-1.12*bell(x-4.2+p,1.37)
        if self.corridor:
            c=self.corridor
            w=1-smooth((max(c.xmin-x,0.,x-c.xmax)-.62)/2.1)
            return mix(base,min(base,c.ymin-2.04-.13*math.sin(.65*x+p)),w)
        return base
    def height(self,x,y,mode='fracture'):
        p=self.phi; dx=y-self.front(x)
        z=.16+.105*math.sin(.58*x+.35*y+p)+.085*math.cos(.94*y-.63*x)+.12*math.sin(.29*x+.82*y)
        if mode in ('fracture','weathered'):
            cut,off,throw,_=self._blocks(x,.0)
            z+=(throw-.28*cut)*math.exp(-max(0.,dx)*.95)
            z+=.036*math.sin(1.12*x+1.48*y+p)*math.sin(.6*x-.35*y)
        if mode=="weathered":
            # Cut converging discontinuities onto the crest instead of embossing a band on all edges.
            _,off,throw,joint=self._blocks(x+.23*max(0,dx),-.3*max(0.,dx))
            crest=(.67*throw+.14*off-.37*joint)*(1-smooth((dx-.38)/2.0))
            scab=max(0.,1-abs(.56*x+1.1*dx+self.phi-1.82*round((.56*x+1.1*dx+self.phi)/1.82))/.18)
            z+=crest-.084*scab*max(0.,1-dx/2)+.064*math.sin(2.1*x+.41*y)*math.cos(.92*x-2*y)
        if self.corridor:
            c=self.corridor
            subgrade=c.top_limit-c.nominal_depth*(1.25+.55*math.sin(.49*x+.68*y+self.phi)+.29*math.cos(.86*y-.34*x))
            d=c.distance(x,y)
            z=mix(subgrade,z,smooth((d-.65)/1.05))
        if self.seats:
            foot=min(self.seats,key=lambda f:f.distance(x,y))
            # Entire planned foot plus a sampling margin is exactly planar.
            z=mix(foot.z,z,smooth((foot.distance(x,y)-.47)/.62))
        return z
    def face(self,x,t,mode='fracture'):
        p=self.phi; f=self.front(x)
        if mode=='native':
            z=mix(self.height(x,f,'native'),-4.15,t)
            y=f-.9*t+.13*math.sin(2.8*x+t*5)*math.sin(math.pi*t)
            return x,y,z,0.,0.
        cut0,off0,tr0,_=self._blocks(x,0)
        r=f+off0*.40+cut0*.55
        z=mix(self.height(x,r,mode),-4.15,t)
        cut,off,throw,weather=self._blocks(x,z)
        strain=.16*math.sin(.43*x+p)+.11*math.cos(.92*x+z*.2-p)
        relief=0.; band=0.
        for j,(h,dip,width,projection,phase) in enumerate(self.beds):
            u=(z-(h+dip*x+throw+strain+.09*math.sin(x*.8+phase)))/width
            # Brittle ledge edge and longer talus face; local bed pinches out laterally.
            w=max(0.,1.-abs(u)*(1.9 if u>0 else .62))
            pinch=smooth(.58+.52*math.sin(.45*x+3.2*phase+j*.8))
            relief+=projection*w*(.25+.75*pinch)
            band=max(band,w*(.4+.6*pinch))
        notch=.79*bell(z-(self.tide+.17+.11*math.sin(.76*x)),.48)*(.45+.55*smooth(.6+.5*math.sin(.53*x+p)))
        toe=-.64*math.exp(-((z+3.38)/.52)**2)*(.6+.4*math.cos(.51*x+p))
        y=f+off*.47+cut*.94+relief+notch+toe-.13*t
        if mode=="weathered":
            # Local planar slips: three oblique boundaries clip each peeling lens.
            # Unaffiliated blocks never share one global perimeter relief.
            chip=0.;flake=0.
            for u,h,w,th,dip,depth,skew,tw in self.spalls:
                dx=(x-u)/w
                if abs(dx)>1.6:continue
                dh=(z-h-dip*(x-u))/th
                k=min(.96-abs(dx+.27*dh),1.1-abs(dh-skew*dx),1+.58*dx+tw*dh)
                if k>0:
                    chip=max(chip,depth*min(1.,k*3.2)*(.72+.25*dx+.12*dh))
                    flake=max(flake,(1.-min(1.,k*5.3))*.085*(1.-abs(dx)*.51))
            y+=chip-flake+.055*math.sin(1.6*z+2.5*x)*math.cos(2.35*z-.4*x)
            relief_cut=.12*math.sin(3.5*x+1.18*z+p)*(.55+.45*math.cos(x+.9*z))
            y+=relief_cut
        y=mix(r,y,smooth(t/.105))
        return x,y,z,weather,band
    def mesh(self,mode="fracture",nx=144,nz=44,ntop=30):
        if mode not in ("native","fracture","weathered") or not (12<=nx<=640 and 6<=nz<=180 and 4<=ntop<=180):
            raise ValueError("Invalid method or sampling budget")
        verts=[]; attrs=[]; faces=[]; tags=[]
        def v(x,y,z,weather=0.,bed=0.):
            verts.append((x,y,z));attrs.append((sat(weather),sat(1-(z-self.tide)/1.1),sat(bed)))
            return len(verts)-1
        def quad(a,b,c,d,tag,rev):
            pair=[(a,b,c),(a,c,d)] if (a+c)%3 else [(a,b,d),(b,c,d)]
            for f in pair:faces.append(f[::-1] if rev else f);tags.append(tag)
        # Folded open cross-section: start inland then traverse rim, face, and submerged toe.
        cols=[]
        for i in range(nx+1):
            x=self.length*(i/nx-.5); rim=self.face(x,0,mode); col=[]
            for k in range(ntop):
                y=mix(self.inland,rim[1],k/ntop)
                col.append(v(x,y,self.height(x,y,mode),.22+.25*math.sin(.6*x+1.2*y)*math.cos(y*.47),0))
            for k in range(nz+1):col.append(v(*self.face(x,k/nz,mode)))
            col.append(v(x,self.inland,-4.15))
            cols.append(col)
        for i in range(nx):
            a,b=cols[i],cols[i+1]
            for j in range(len(a)):
                k=(j+1)%len(a)
                quad(a[j],b[j],b[k],a[k], "land" if j<ntop else "face" if j<ntop+nz else "cut",True)
        # Cap ends with fans triangulated in YZ using a guaranteed interior strip point by same-depth slab slices.
        for idx in [0,nx]:
            col=cols[idx];x=self.length*(idx/nx-.5)
            # extend inland TOP samples down to y-chain z=-4.15; split side into top strip and near/face bands.
            # fan to interior requires positive visibility; use evaluated face-to-inland wedges at each height instead.
            # Boundary triangulation by ear clipping handles true reachback/concave shoreline.
            sub=_end_cap([verts[k][1:] for k in col])
            for poly in sub:
                fi=tuple(col[q] for q in poly)
                faces.append(fi if idx==nx else fi[::-1]);tags.append('cut')
        return verts,faces,attrs,tags

def _end_cap(p):
    # 2D CCW simple polygon, boundary points MUST remain (no topological T-junctions).
    signed=sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(p,p[1:]+p[:1]))
    idx=list(range(len(p)))
    if signed<0: idx.reverse()
    def area(a,b,c):return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    out=[]
    while len(idx)>3:
        for j in range(len(idx)):
            i,k=idx[j-1],idx[(j+1)%len(idx)];b=idx[j];t=(p[i],p[b],p[k]);s=area(*t)
            if s<1e-10:continue
            if any(min(area(t[0],t[1],p[n]),area(t[1],t[2],p[n]),area(t[2],t[0],p[n]))>=-1e-9 for n in idx if n not in (i,b,k)):continue
            out.append((i,b,k));idx.pop(j);break
        else:raise ValueError("Non-simple or degenerate clipped section; reduce terrain extent or resample")
    out.append(tuple(idx));return out
