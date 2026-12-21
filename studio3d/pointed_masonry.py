"""Observed symmetric two-centre opening, dimensioned stereotomy and native solid meshes.
Shapes the opening, not camera pose. metres; +Y through passage, +Z up.
Only the clear profile is measured; stone bond, orders and wear are authored hypotheses.
"""
from dataclasses import dataclass
import math
import random

@dataclass(frozen=True)
class Opening:
    span: float = 2.4
    spring: float = 2.1
    rise: float = 1.75
    margin: float = 1.6
    depth: float = .86
    def __post_init__(self):
        for x in (self.span,self.spring,self.rise,self.margin,self.depth):
            if isinstance(x,bool) or not math.isfinite(x) or x<=0: raise ValueError('finite positive metre dimensions required')
        if not (.5<=self.span<=10 and .75<=self.spring<=8 and
                self.span*.5<=self.rise<=self.span*1.1 and .95<=self.margin<=4 and .48<=self.depth<=2):
            raise ValueError('outside single-bay pointed/round opening profile or wall support range')
    @property
    def a(self): return self.span/2
    @property
    def c(self): return (self.a*self.a-self.rise*self.rise)/(2*self.a)
    def peak(self,q=0): return self.spring+math.sqrt((self.a-self.c+q)**2-self.c**2)
    def arc(self,u,q):
        # u=-1 left spring to 0 mitred apex to +1 right spring, constant offset to same centres.
        r=self.a-self.c+q
        t=math.acos(-self.c/r)*(1-abs(u))
        return ((1 if u>0 else -1)*(self.c+r*math.cos(t)) if u else 0., self.spring+r*math.sin(t))
    def edge(self,z,q=0):
        if z<=self.spring: return self.a+q
        if z>=self.peak(q): return 0.
        return max(0.,self.c+math.sqrt(max(0.,(self.a-self.c+q)**2-(z-self.spring)**2)))

@dataclass
class Stone:
    name: str
    kind: str
    vertices: list
    faces: list

def shell(name,kind,rings):
    n=len(rings[0]); k=len(rings)
    faces=[tuple(range(n-1,-1,-1)),tuple(range((k-1)*n,k*n))]
    faces.extend((s*n+i,s*n+(i+1)%n,(s+1)*n+(i+1)%n,(s+1)*n+i)
                 for s in range(k-1) for i in range(n))
    return Stone(name,kind,[p for ring in rings for p in ring],faces)

# Linear sweep-profile samples: intrados rebate, engaged roll, undercut and fascia.
ORDER=[(.000,.205, (.01,.025,.16,.30,.43,.57,.72,.84,.94,.985),
                     (.009,.006,.025,.064,.083,.077,.053,.021,.018,.003)),
       (.209,.425, (.01,.08,.25,.43,.50,.58,.64,.77,.89,.985),
                     (.005,.019,.035,.041,.017,.021,.056,.087,.063,.005)),
       (.430,.640, (.01,.08,.16,.25,.44,.62,.73,.84,.91,.985),
                     (.002,.018,.021,.058,.094,.097,.079,.050,.046,.003))]
BASE=[(0,.055),(.052,.055),(.065,.047),(.080,.025),(.105,.025),(.123,.049),(.146,.052),(.167,.033),(.204,.008),(.247,0)]
IMPOST=[(0,.040),(.02,.057),(.048,.055),(.057,.025),(.083,.019),(.11,.030),(.13,.022),(.165,.011),(.205,0)]
def mould(x,profile):
    for (a,fa),(b,fb) in zip(profile,profile[1:]):
        if a<=x<=b:return fa+(fb-fa)*(x-a)/(b-a)
    return 0.

FRONT=[-.047,-.120,-.197]
BACK=.58

def masonry(opening=Opening(),lod='master',mode='fitted',seed=91):
    if lod not in ('master','runtime') or mode not in ('fitted','flush'):raise ValueError('unknown lod/method')
    o=opening; rng=random.Random(int(seed)); stones=[]; face=-.28
    # Each radial order is a differently deep arch ring: front and rear constructions linked by through beds.
    def sweep(name,kind,a,b,i,mapper,ns):
        q0,q1,fs,hs=ORDER[i]
        shift=rng.uniform(-.005,.005); damage=rng.uniform(.20,.84); hw=rng.uniform(.09,.18)
        strength=rng.uniform(.003,.014); phase=rng.uniform(0,2*math.pi)
        row0=FRONT[i]+.018+shift
        if mode=='flush': row0= -.14
        yback=face+o.depth
        select=([0,1,2,3,4,5,6,7,8,9] if lod=='master' else ([0,2,4,6,8,9] if i!=1 else [0,3,4,7,9]))
        ts=[a+(b-a)*j/ns for j in range(ns+1)]
        if kind=='jamb' and mode=='fitted':
            # Narrow fillets and bevels are vertex rows, not a normal or material effect.
            ts.extend(k for k,_ in BASE+[(o.spring-h,y) for h,y in IMPOST] if a+1e-8<k<b-1e-8)
            ts=sorted(set(ts))
        if a<0<b and not any(abs(x)<1.e-12 for x in ts):ts.append(0);ts.sort()
        rings=[]
        for t in ts:
            v=(t-a)/(b-a)
            loss=max(0,1-abs(v-damage)/hw)
            # Chamfered front arrises, bed shapes identical at the protected depth.
            bevel=.007+strength*loss
            profile=[(q0,row0+.018),(q0+bevel,row0+.001)]
            if mode=='fitted':
                for j in select:
                    f=fs[j]; q=q0+.022+(q1-q0-.044)*f
                    relief=hs[j]*(1.0 if kind=='arch' else .94)
                    wear=strength*loss*(.5+.5*math.cos((f-.45)*math.pi)) if i>0 else 0.
                    relief-=wear
                    local=.0025*math.sin(3.5*v+6*f+phase)*math.sin(math.pi*v)*math.sin(math.pi*f)
                    profile.append((q,row0-relief+local))
            profile.extend([(q1-bevel,row0+.001),(q1,row0+.018)])
            if kind=='jamb' and mode=='fitted':
                foot=mould(t,BASE);cap=mould(o.spring-t,IMPOST)
                profile=[(q, max(face,y-foot-cap)) for q,y in profile]
            if mode=='fitted':
                # Exit side is a quieter dressed rear ring. Its physically cut ovolo and
                # rebate must still read when the player passes the opening.
                rear=[(q1,yback-.055),(q1-.014,yback-.043),(q1-.028,yback-.049)]
                for f,rel in ((.82,.007),(.72,.028),(.55,.039),(.38,.028),(.30,.012),(.19,.010)):
                    rear.append((q0+(q1-q0)*f,yback-.04+rel))
                rear.extend([(q0+.012,yback-.035),(q0,yback-.056)])
                profile.extend(rear)
            else:profile.extend([(q1,yback),(q0,yback)])
            rings.append([mapper(t,q,y) for q,y in profile])
        stones.append(shell(name,kind,rings))
    for i in range(3):
        # Asymmetry fixed in metric space at BOTH LODs; no per-vertex PRNG draws.
        n=15+2*i; weights=[rng.uniform(.83,1.14) for _ in range((n-1)//2)]
        wk=rng.uniform(1.05,1.22); w=weights+[wk]+list(reversed(weights))
        s=[-1.]
        for v in w:s.append(s[-1]+2*v/sum(w))
        for j,(a,b) in enumerate(zip(s,s[1:])):
            mortar=.0016
            def archmap(t,q,y):
                x,z=o.arc(t,q);return (x,y,z)
            sweep('voussoir-%d-%02d'%(i,j),'arch',a+(mortar if j else 0),b-(mortar if j<n-1 else 0),
                  i,archmap,10 if lod=='master' else 3)
        courses=5+i%2
        for sg in (-1,1):
            heights=[rng.uniform(.78,1.22) for _ in range(courses)];edges=[0.]
            for h in heights:edges.append(edges[-1]+o.spring*h/sum(heights))
            for j,(a,b) in enumerate(zip(edges,edges[1:])):
                def jambmap(t,q,y):return (sg*(o.a+q),y,t)
                sweep('jamb-%d-%s-%d'%(i,'L' if sg<0 else 'R',j),'jamb',a+(.003 if j else 0),
                      b-.003,i,jambmap,9 if lod=='master' else 3)
    # Outer wall courses are actually clipped against the ring and meet the extrados.
    # Choose a bed at apex height to avoid intersecting the keystone with a through-block.
    outer=.646; top=o.peak(outer); width=o.a+o.margin; lifts=[0.]
    for run in (o.spring,top-o.spring):
        n=max(2,round(run/.35)); ws=[rng.uniform(.80,1.25) for _ in range(n)]; prev=lifts[-1]
        for h in ws:lifts.append(lifts[-1]+run*h/sum(ws))
    lifts.append(top+.19)
    def wallblock(ident,sg,z0,z1,p0,p1,full=False,cornice=False):
        y0= -.16+rng.uniform(-.024,.024) if not cornice else -.232
        if mode=='flush':y0=-.14
        lean=rng.uniform(-.008,.008)
        seam=.003; rings=[]; ns=8 if lod=='master' else 4
        for i in range(ns+1):
            u=i/ns;z=z0+(z1-z0)*u; inside=o.edge(z,outer) if not full else 0.
            # Vertical perpend joints at a fixed X. Only the first header is scribed to the extrados.
            start=0. if full else o.edge(z0,outer)
            l=(start+(width-start)*p0+seam) if p0 else inside
            h=start+(width-start)*p1-(seam if p1<.9999 else 0)
            # Use boundary shrink at end lifts for real geometry; protects opening and rear plane.
            d=min(.015,(h-l)*.15);dx=d*(1 if i in (0,ns) else 0)
            l+=dx;h-=dx
            f=y0+abs(2*u-1)*lean
            pts=[(l,face+o.depth),(l,f+d),(l+d,f),(h-d,f-.003),(h,f+d),(h,face+o.depth)]
            rings.append([(sg*x,y,z) for x,y in pts])
        return shell(ident,'coping' if cornice else 'ashlar',rings)
    for k,(zl,zh) in enumerate(zip(lifts,lifts[1:])):
        z0=zl+(.003 if k else 0);z1=zh-.003;full=k==len(lifts)-2
        for sg in (-1,1):
            n=max(1,round((width-o.edge((z0+z1)/2,outer))/.62))
            ws=[rng.uniform(.6,1.4) for _ in range(n)]; partitions=[0.]
            for val in ws:partitions.append(partitions[-1]+val/sum(ws))
            for j,(a,b) in enumerate(zip(partitions,partitions[1:])):
                stones.append(wallblock('course-%02d-%s-%02d'%(k,'L' if sg<0 else 'R',j),sg,z0,z1,a,b,full,full))
    return stones

def from_observations(packet,base_z,margin=1.6,depth=.86):
    """Fit only accepted stereo landmarks in a registered metric Z-up world. Never guess the floor."""
    if not isinstance(packet,dict) or packet.get('schema')!='studio3d.metric_landmarks.v1' or packet.get('unit')!='m':
        raise ValueError('expected studio3d.metric_landmarks.v1 with metre world coordinates')
    mat=packet.get('camera_to_world')
    if not isinstance(mat,list) or len(mat)!=4 or any(not isinstance(r,list) or len(r)!=4 or
            any(type(x) not in (int,float) or not math.isfinite(x) for x in r) for r in mat):
        raise ValueError('registered camera_to_world required')
    r=[row[:3] for row in mat[:3]]
    det=(r[0][0]*(r[1][1]*r[2][2]-r[1][2]*r[2][1])-r[0][1]*(r[1][0]*r[2][2]-r[1][2]*r[2][0])+r[0][2]*(r[1][0]*r[2][1]-r[1][1]*r[2][0]))
    if (math.dist(mat[3],[0,0,0,1])>1e-6 or abs(det-1)>1e-6 or
        any(abs(sum(x*y for x,y in zip(r[i],r[j]))-int(i==j))>1e-6 for i in range(3) for j in range(3))):
        raise ValueError('registered rigid right-handed camera_to_world required')
    if not math.isfinite(base_z):raise ValueError('independent finite floor datum required')
    pts=[]
    for name in ('spring_left','spring_right','crown'):
        row=packet.get('landmarks',{}).get(name,{})
        if row.get('status')!='observed' or row.get('support') not in ('base_correspondence','fine_scale_corroborated','fine_scale_recovered'):
            raise ValueError(f'{name} not observed; obtain another calibrated observation')
        P=row.get('world_xyz_m');C=row.get('camera_xyz_m')
        if any(not isinstance(v,list) or len(v)!=3 or not all(type(x) in (int,float) and math.isfinite(x) for x in v) for v in (P,C)):
            raise ValueError('observed finite world and camera XYZ required')
        test=[sum(m*x for m,x in zip(r,C+[1])) for r in mat]
        if abs(test[3]-1)>1e-6 or math.dist(P,test[:3])>.0001:raise ValueError('inconsistent camera/world registration')
        pts.append(P)
    a,b,k=pts;sill=[(p+q)/2 for p,q in zip(a,b)]; dx=b[0]-a[0];dy=b[1]-a[1];span=math.hypot(dx,dy)
    if span<.01:raise ValueError('collapsed span')
    ux,uy=dx/span,dy/span
    if (abs(a[2]-b[2])>.02*span or abs((k[0]-sill[0])*ux+(k[1]-sill[1])*uy)>.035*span or
        abs((k[1]-sill[1])*ux-(k[0]-sill[0])*uy)>.025*span):
        raise ValueError('symmetric planar two-centre model unsupported by observed landmarks')
    o=Opening(span,sill[2]-base_z,k[2]-sill[2],margin,depth)
    return o,dict(asset_origin_world_m=[sill[0],sill[1],base_z],yaw_about_world_z_rad=math.atan2(dy,dx),
        base_z_source='explicit caller-supplied independent floor datum',observation_roles=['spring_left','spring_right','crown'],
        contract='Only the three supplied support labels are measurements; stone depth, bond, mouldings and opposite face are designed.')
