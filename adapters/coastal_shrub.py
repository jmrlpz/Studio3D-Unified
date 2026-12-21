"""Native-meter wind pruned shrubs. Geometry and basal roots remain directly editable."""
import math,random
from mathutils import Vector

def shrubs(section,surface,collection,quality,make_mesh,make_mat):
    rng=random.Random(section.seed+4091);v=[];f=[];indices=[];groves=[];root_ids=[]
    def twig(line,radii,n=5):
        start=len(v)
        for k,p in enumerate(line):
            d=(line[min(k+1,len(line)-1)]-line[max(k-1,0)]).normalized()
            side=d.cross(Vector((0,0,1)))
            if side.length<.05:side=d.cross(Vector((1,0,0)))
            side.normalize();front=d.cross(side).normalized()
            for j in range(n):
                a=j*math.tau/n;v.append(p+radii[k]*(math.cos(a)*side+math.sin(a)*front))
        for k in range(len(line)-1):
            for j in range(n):
                q=start+k*n;f.append((q+j,q+(j+1)%n,q+n+(j+1)%n,q+n+j));indices.append(0)
        f.append(tuple(start+j for j in reversed(range(n))));indices.append(0)
        q=start+(len(line)-1)*n;f.append(tuple(q+j for j in range(n)));indices.append(0)
    def frontleaf(p,a,L,w):
        axis=Vector((math.cos(a),math.sin(a),rng.uniform(-.40,.72))).normalized()
        side=Vector((-axis.y,axis.x,.0)).normalized();t=len(v)
        v.extend((p,p+axis*(L*.46)+side*w,p+axis*(L*.50)+Vector((0,0,w*.29)),p+axis*(L*.46)-side*w,p+axis*L))
        f.extend(((t,t+1,t+2),(t,t+2,t+3),(t+1,t+4,t+2),(t+2,t+4,t+3)));indices.extend([rng.choice((1,2,2,3))]*4)
    for bx,by in [(-6.3,.9),(-3.8,2.1),(3.7,1.4),(6.1,.32),(7.6,2.4),(-7.9,3.0),(-4.9,-1.0),(4.88,2.7)]:
        x=bx+rng.uniform(-.32,.32);y=by+rng.uniform(-.34,.34);hit=surface(x,y)
        if (section.corridor and section.corridor.distance(x,y)<2.75) or not hit or hit[1][2]<.72 or any(b.distance(x,y)<.62 for b in section.seats):continue
        p=Vector((x,y,hit[0]-.09));s=rng.uniform(.60,1.15);groves.append((x,y,hit[0]))
        # Six tapering roots under the trunk, each independently sampled at actual terrain contacts.
        for j in range(6):
            a=j*math.tau/6+rng.uniform(-.31,.31); spread=rng.uniform(.27,.56)*s
            qx=x+spread*math.cos(a);qy=y+spread*math.sin(a);qh=surface(qx,qy)
            if not qh:continue
            tip=Vector((qx,qy,qh[0]-.033));mid=p.lerp(tip,.45);mid.z=max(p.z,tip.z)+.075*s
            twig([p+Vector((0,0,.15*s)),mid,tip],[.064*s,.033*s,.006*s],5)
            root_ids.append((qx,qy,tip.z))
        def branch(start,direction,L,r,depth):
            mid=start+direction*(.41*L)+Vector((0,0,.105*L))
            tip=start+direction*(.81*L)+Vector((.22*L,.065*L,.125*L))
            twig([start,mid,tip],[r,.75*r,.44*r],6 if depth>1 else 4)
            if depth>0:
                for j in range(3 if depth==1 else 2):
                    tipbase=mid.lerp(tip,rng.uniform(.24,.99))
                    a=math.atan2(direction.y,direction.x)+(1 if j%2 else -1)*rng.uniform(.42,1.45)
                    lod=Vector((.30+math.cos(a),math.sin(a),rng.uniform(.09,.72))).normalized()
                    branch(tipbase,lod,L*rng.uniform(.53,.80),r*.49,depth-1)
            else:
                for j in range(10 if quality=='master' else 5):
                    pos=mid.lerp(tip,rng.uniform(.03,1.0));aa=rng.uniform(0,math.tau);q=pos+Vector((math.cos(aa)*.025,math.sin(aa)*.025,0))
                    frontleaf(q,aa,rng.uniform(.055,.10)*s,.014*s)
        for j in range(4):
            a=rng.uniform(0,math.tau)
            branch(p,Vector((.28+.43*math.cos(a),.52*math.sin(a),rng.uniform(.56,1.12))).normalized(),s*rng.uniform(.59,.88),s*.061,3)
    ob=make_mesh("ENV.WindPruned_SaltScrub",v,f,collection);ob["s3d_role"]="vegetation"
    for name,c,r in [("lichen_branch",(.108,.084,.054),.78),("salt_leaf_shadow",(.079,.132,.061),.58),("salt_leaf",(.092,.171,.069),.56),("salt_leaf_underside",(.151,.189,.109),.67)]:
        ob.data.materials.append(make_mat("coastal."+name,c,r))
    for p,i in zip(ob.data.polygons,indices):p.material_index=i
    return ob,groves,root_ids
