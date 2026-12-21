"""Site-specific courses with reusable ray-attached growth and tide sampling."""
import math
from mathutils import Vector
from surface_colony import colony, strandline

def detail(bpy,scene,mesh,mat,Stones,stones,rock,ground,foam,rng,sets):
    def block(name,x,y,bottom,w,d,h,m,group="Masonry"):
        vs=[(x+i*w/2,y+j*d/2,bottom+k*h) for k in (0,1) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
        fs=[(3,2,1,0),(4,5,6,7)]+[(j,(j+1)%4,4+(j+1)%4,j+4) for j in range(4)]
        return mesh(name,vs,fs,m,group)
    # Continuous bearing through bevel gaps, incl. behind the side courses.
    block('Terrace backing',0,1.04,-1.1,5.62,12.70,1.056,ground)
    for s,h in [(-1,3.67),(1,2.71)]:
        block('Lime course core',s*2.59,1.32,-.45,.48,1.85,h+.4,ground)
        block('Undercroft',s*2.57,3.3,-1.22,.83,6.0,1.225,rock)
    block('Chancel plinth',0,6.1,-1.34,5.55,1.58,1.78,rock)
    stairs=[]
    for i in range(4):
        y=3.32+i*.38;top=(i+1)*.144
        stairs.append([y,top])
        block('Stair bed',0,(6.13+y)/2,-.09,4.65,6.13-y,top+.048,ground)
        t=Stones('Worn sanctuary riser','Approach',stones)
        n=6-i%2
        for j in range(n):
            # The battered front must never overhang the declared riser.
            t.prism((j+.5-n/2)*4.63/n,y+.201,top-.167,4.63/n-.006,.386,.167,0,.05)
        if i==3:
            for j in range(8):
                t.prism((j-3.5)*.568,5.47,top-.13,.561,1.27,.13,0,.06)
        t.close()
    # Support the entire back of the elevated landing, including its outer joints.
    block('Landing bedding',0,5.33,.38,4.62,1.60,.151,ground)
    # Remnant lancets around a circular carved oculus. Jambs founded within the site.
    back=Stones('East arcade and broken buttresses','Masonry',stones)
    for s in (-1,1):
        for x,y,count,d in ((1.01,6.32,16,.73),(2.19,6.32,11,.85),(2.83,1.28,9,1.06),(2.91,4.81,7,.98)):
            block('Buttress spread footing',s*x,y,-1.08,1.03,d+.12,1.09,rock)
            for i in range(count):
                back.prism(s*x,y,i*.287,.84 if i<2 else .64,d,.288,0,.12)
                if i in (1,7,15):back.prism(s*x,y,i*.287+.186,.83,d+.1,.103,0,.08)
        for i in range(5):
            back.prism(s*1.59,6.36,.29*i,.59,.62,.30)
        for i in range(4):
            back.prism(s*.34,6.31,.28*i,.70,.63,.29)
    back.close()
    # Recessed radial stone tracery with actual voids.
    def ring(x,z,r,b,y,depth,count):
        vs=[];fs=[]
        for i in range(count):
            a=i*math.tau/count
            vs.extend((x+math.cos(a)*R,y+u,z+math.sin(a)*R) for u,R in ((0,r-b),(0,r+b),(depth,r+b),(depth,r-b)))
        for i in range(count):
            for j in range(4):
                p=i*4+j; q=i*4+(j+1)%4
                fs.append((p,(p+4)%len(vs),(q+4)%len(vs),q))
        mesh('Carved quatrefoil',vs,fs,stones[2],'Masonry')
    for r,b,y,d in [(1.07,.147,6.11,.45),(.941,.045,6.05,.08),(1.19,.04,6.01,.10),(.23,.047,6.18,.2)]:
        ring(0,3.87,r,b,y,d,48)
    for i in range(8):
        a=math.tau*i/8
        ring(.60*math.cos(a),3.87+.60*math.sin(a),.289,.054,6.21,.18,20)
    block('Offering table',0,5.94,.53,1.32,.65,.71,stones[0])
    for s in [-1,1]:
        block('Fluted altar foot',s*.505,5.55,.57,.164,.15,.68,stones[2])
        block('Votive shelf',s*.47,5.90,1.338,.23,.23,.13,stones[1])
    block('Salt worn mensa',0,5.92,1.21,1.55,.72,.13,stones[3])
    bpy.context.view_layer.update()
    arches=[o for o in scene.objects if o.type=='MESH' and o.get('assembly_role')=='arch']
    samples=[]
    if arches:
        vs,fs,mi,samples=colony(arches,[(-2.51,-1.65,4.71),(-2.14,-1.65,3.1),(-1.93,-1.65,1.24),(2.12,-1.65,.74),(2.46,-1.65,1.91)])
        if not samples:raise ValueError('No facade support detected')
        ivy=mesh('Atlantic ivy on measured ashlar',vs,fs,ground,'Habitat')
        for i,c in enumerate([(.038,.086,.021),(.089,.145,.035),(.17,.21,.06)]):
            ivy.data.materials.append(mat('Ivy leaf '+str(i),c,.56,.22,18,.001))
        ivy.data.polygons.foreach_set('material_index',mi)
    # Wind-polished grasses. Each blade root uses the final evaluated ground.
    from mathutils.bvhtree import BVHTree
    from mathutils import noise
    blades=[];triangles=[];missing=0
    turf=mat('Wind combed sedge',(.115,.138,.036),.69,.51,7,.003)
    for ob in list(scene.objects):
        if ob.type!='MESH' or not ob.name.startswith('ENV.Fractured'):continue
        tree=BVHTree.FromObject(ob,bpy.context.evaluated_depsgraph_get())
        for _ in range(2950):
            x=rng.choice([-1,1])*rng.uniform(2.94,8.23)
            y=rng.uniform(-6.5,6.85)
            if noise.noise(Vector((x*.87,y*.87,1.31)))+rng.random()*.32<.19:continue
            for k in range(7):
                loc=Vector((x+rng.uniform(-.11,.11),y+rng.uniform(-.11,.11),6))
                p,n,_,_=tree.ray_cast(ob.matrix_world.inverted()@loc,Vector((0,0,-1)))
                if p is None or n.z<.62:missing+=1;continue
                p=ob.matrix_world@p
                if p.z<-.61:continue
                i=len(blades);h=rng.uniform(.08,.34)
                w=Vector((.012,rng.uniform(-.022,.022),0))
                lean=Vector((rng.uniform(-.2,.95),rng.uniform(-.47,.47),1))*h
                mid=p+lean*.48+Vector((-.02,0,.034))
                blades.extend((p-w,p+w,mid+w*.56,mid-w*.56,p+lean))
                triangles.extend(((i,i+1,i+2,i+3),(i+3,i+2,i+4)))
    if blades:mesh('Shore grasses',blades,triangles,turf,'Habitat')
    # Moss spreads in recessed joints at each damp footing.
    moss=mat('Saxicolous moss',(.082,.11,.023),.93,.53,26,.01)
    bed=Stones('Moss cushions in paving joints','Habitat',[moss,ground])
    for _ in range(440):
        y=rng.uniform(-5.15,3.28)
        x=rng.choice([-1,1])*(1.3+.92*math.sqrt(rng.random()))
        if abs(y)<.6 or math.sin(2*y+3*x)<-.62:continue
        bed.prism(x,y,-.052,rng.uniform(.053,.212),rng.uniform(.06,.17),rng.uniform(.041,.092),rng.random(),.5)
    bed.close()
    shore=[];vs=[];fs=[]
    for obj in scene.objects:
        if obj.type!='MESH' or not obj.name.startswith('ENV.Fractured'):continue
        for a,b in strandline(obj,-2.55):
            shore.append([list(a),list(b)])
            # Widen only at wave contact. Broken foam in the master.
            if rng.random()<.38:continue
            mid=(a+b)/2
            for i in range(4):
                p=a.lerp(b,i/4)
                offset=Vector((rng.uniform(-.09,.09),rng.uniform(-.22,.02),.05))
                j=len(vs);r=rng.uniform(.015,.074)
                vs.extend([p+offset+Vector((r*math.cos(k),r*.61*math.sin(k),.008*math.sin(2*k))) for k in range(6)])
                fs.append(tuple(range(j,j+6)))
    if vs:mesh('Wave contact froth',vs,fs,foam,'Water')
    # A stone that is visually separate still needs a filled bed joint below.
    for ob in sets['Masonry'].objects:
        if ob.name.startswith('Original chapel'):
            for i,vert in enumerate(ob.data.vertices):
                if i%32<8:vert.co.z-=.019
    return dict(stairs=stairs,wall_contacts=len(samples),blades=len(blades)//5,
                rejected_footings=missing,shore_segments=shore,sea_level=-2.55)
