"""Build attached climbing growth on arbitrary native wall meshes using actual ray hits."""
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from math import sin, cos, pi
import random

def colony(objects, starts, seed=483):
    # Starts define local vertical strips in metres, growth +Z. Cast along +Y.
    vs=[];faces=[]
    for ob in objects:
        offset=len(vs)
        vs.extend(ob.matrix_world@v.co for v in ob.data.vertices)
        faces.extend(tuple(offset+i for i in p.vertices) for p in ob.data.polygons)
    tree=BVHTree.FromPolygons(vs,faces)
    rng=random.Random(seed)
    v=[];f=[];indices=[];contacts=[];tips=[]
    def add(points,material):
        f.append(tuple(range(len(v),len(v)+len(points))))
        v.extend(points);indices.append(material)
    def hit(x,z,y):
        loc,n,_,_=tree.ray_cast(Vector((x,y,z)),Vector((0,1,0)),3.)
        if loc is not None and abs(n.y)>.32:return loc
    for x,y,height in starts:
        for branch in range(8):
            a=rng.uniform(-.35,.35);b=rng.uniform(0,6)
            prev=None
            for i in range(int(height*rng.uniform(16,32))):
                z=.025+i*.032
                q=hit(x+a*z*.46+.081*sin(5*z+b)+.04*sin(9*z+b),z,y)
                if q is None:prev=None;continue
                p=q+Vector((0,-.012,0))
                contacts.append(tuple(q))
                if prev is not None and (p-prev).length<.16:
                    w=Vector((.008,0,0))
                    add([prev-w,prev+w,p+w,p-w],0)
                prev=p
                if rng.random()<.21:continue
                angle=rng.uniform(-1.15,1.15)
                size=rng.uniform(.044,.126)
                tangent=Vector((cos(angle),0,sin(angle)))*size
                axis=Vector((sin(angle),-rng.uniform(.44,1.0),-cos(angle)))*size
                center=p+axis*.4+Vector((0,-.018,0))
                ring=[p,p+tangent*.38-axis*.12,p+tangent*.48+axis*.28,
                      p+tangent*.68+axis*.52,p+tangent*.23+axis*.59,p+axis,
                      p-tangent*.23+axis*.59,p-tangent*.68+axis*.52,
                      p-tangent*.48+axis*.28,p-tangent*.38-axis*.12]
                col=rng.choice([1,1,1,2,2,3])
                for j,point in enumerate(ring):
                    add([center,ring[j-1],point],col)
                tips.append(len(v)-14)
    return v,f,indices,contacts

def strandline(obj,level):
    """Intersect mesh triangles with a water datum. Breaks between coves are preserved."""
    coords=[obj.matrix_world@v.co for v in obj.data.vertices]
    obj.data.calc_loop_triangles()
    for face in obj.data.loop_triangles:
        points=[coords[i] for i in face.vertices];cut=[]
        for j,a in enumerate(points):
            b=points[j-1]
            if (a.z<level)!=(b.z<level):cut.append(a.lerp(b,(level-a.z)/(b.z-a.z)))
        if len(cut)==2 and (cut[0]-cut[1]).length>.001:yield cut
