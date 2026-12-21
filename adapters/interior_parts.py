"""Original dimensioned parts, local metres. No asset imports."""
import math
import random
from math import sin,cos,pi,tau
import bpy
from mathutils import Vector

palette=dict(olive=(.13,.121,.023),brass=(.65,.335,.09),walnut=(.195,.072,.029),jade=(.016,.176,.158),
             clay=(.49,.129,.056),ivory=(.82,.71,.51),wine=(.245,.024,.043),
             navy=(.023,.066,.123),ochre=(.91,.37,.022),paper=(.82,.7,.5),
             sage=(.19,.335,.203),leaf=(.048,.195,.052),ink=(.018,.016,.021),
             oak=(.405,.197,.079),cream=(.9,.77,.54),citrus=(.98,.195,.009),
             coffee=(.042,.009,.003),soil=(.048,.021,.01),teal=(.015,.059,.065),
             linen=(.75,.431,.169),sky=(.56,.72,.8))


from craft_surface import finish


def surface(name,part='',axis=0):
    return finish(name,part,axis,settings,palette)


def part(name,o,mat,loc):
    o.name=root.name+' | '+name
    o.parent=root
    o.location=loc
    axis=0
    if mat in ('walnut','oak') and o.type=='MESH':
        span=[max(v.co[j] for v in o.data.vertices)-min(v.co[j] for v in o.data.vertices) for j in range(3)]
        axis=span.index(max(span))
    o.data.materials.append(surface(mat,name,axis))
    return o


def mesh(name,verts,faces,mat,loc=(0,0,0),smooth=True):
    data=bpy.data.meshes.new(name)
    data.from_pydata(verts,[],faces)
    data.update()
    if smooth:
        for f in data.polygons:
            f.use_smooth=True
    o=bpy.data.objects.new(name,data)
    bpy.context.scene.collection.objects.link(o)
    return part(name,o,mat,loc)


def box(name,loc,size,mat,edge=.001):
    x,y,z=[a/2 for a in size]
    verts=[(i*x,j*y,k*z) for k in (-1,1) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
    o=mesh(name,verts,[(3,2,1,0),(4,5,6,7)]+[(i,(i+1)%4,4+(i+1)%4,4+i) for i in range(4)],mat,loc,False)
    if edge:
        m=o.modifiers.new('Radius','BEVEL')
        m.width=min(edge,min(size)*.44)
        m.segments=4
        o.modifiers.new('Weighted','WEIGHTED_NORMAL')
    return o


def turn(name,profile,mat,loc=(0,0,0),flutes=0,amount=0,hollow=False):
    n=max(96,flutes*(4 if mat=='linen' else 8))
    verts=[]
    for r,z in profile:
        for i in range(n):
            a=tau*i/n
            amplitude=amount
            if name=='Fluted body':
                amplitude*=max(0,min(1,(z-.009)/.014,(.19-z)/.045))
            radius=r*(1+amplitude*cos(a*flutes))
            verts.append((radius*cos(a),radius*sin(a),z))
    faces=[]
    for j in range(0,len(verts)-n,n):
        for i in range(n):
            a,b=j+i,j+(i+1)%n
            faces.append((a,b,b+n,a+n))
    if hollow:
        end=len(verts)-n
        faces.extend((end+i,end+(i+1)%n,(i+1)%n,i) for i in range(n))
    else:
        faces.extend([list(reversed(range(n))),list(range(len(verts)-n,len(verts)))])
    o=mesh(name,verts,faces,mat,loc)
    if mat in ('ivory','jade'):
        pool=o.data.attributes.new('pool','FLOAT','POINT')
        for j,(r,z) in enumerate(profile):
            for i in range(n):
                groove=(1-cos(tau*i*flutes/n))/2 if flutes else 0
                depth=.52*groove*(max(0,min(1,(.19-z)/.045)) if name=='Fluted body' else 1)+.48*math.exp(-abs(z-.009)/.006)
                pool.data[j*n+i].value=depth
    if not hollow:
        for i in [-1,-2]:
            o.data.polygons[i].use_smooth=False
    return o


def rod(name,points,radius,mat):
    curve=bpy.data.curves.new(name,'CURVE')
    curve.dimensions='3D'
    curve.bevel_depth=radius
    curve.bevel_resolution=4
    curve.use_fill_caps=True
    sp=curve.splines.new('POLY')
    sp.points.add(len(points)-1)
    for p,v in zip(sp.points,points):
        p.co=(*v,1)
    o=bpy.data.objects.new(name,curve)
    bpy.context.scene.collection.objects.link(o)
    return part(name,o,mat,(0,0,0))


def group(name,loc=(0,0,0),scale=1,angle=0):
    global root
    root=bpy.data.objects.new(name,None)
    bpy.context.scene.collection.objects.link(root)
    root.empty_display_size=.025
    root.location=loc
    root.rotation_euler.z=math.radians(angle)
    root.scale=(scale,)*3
    return root


def setting(doc):
    global settings
    settings=doc['craft']
    group('Room')
    room=doc['setting']
    wood='walnut' if room=='study' else 'oak'
    for i in range(-12,12):
        box('Worktop boards',(.1*sin(19*i),(i-5.5)*.1,-.021),(6,.09985,.042),wood,.00038)
    box('Wall',(0,.623,.4),(6,.04,3),'teal' if room=='study' else 'cream')
    box('Skirting',(0,.595,.021),(6,.018,.042),wood,.003)
    if room=='kitchen':
        for i in range(-15,16):
            for j in range(5):
                box('Glaze',(i*.15,.598,.081+j*.078),(.148,.009,.076),'sage' if (i+j)%4 else 'ivory',.002)
    else:
        for i in range(-12,13):
            box('Stile',(i*.22,.595,.35),(.026,.019,.7),'teal' if room=='study' else 'oak',.003)
        box('Dado',(0,.59,.41),(6,.027,.038),wood,.004)


def foliage(rng,variation):
    # A tuft of arching lanceolate leaves, carried by individual petioles.
    for i in range(23):
        rank=i/22
        a=i*2.39996+rng.uniform(-.21,.21)*variation
        length=(.099-.072*rank**2)*(1+variation*rng.uniform(-.13,.055))
        height=(.09+.078*rank)*(1+variation*rng.uniform(-.13,.03))
        droop=.083*(1-rank)**1.3
        width=(.019-.005*rank)*(1+variation*rng.uniform(-.27,.24))
        twist=variation*rng.uniform(-.74,.74)
        curl=variation*rng.uniform(-.82,.82)
        petiole=[]
        pts=[]
        ribs=[]
        for j in range(29):
            t=j/28
            b=a+twist*t*t
            span=.008+length*(1-cos(pi*t/2))
            z=.094+height*sin(t*pi*.55)-droop*t**3
            x,y=span*cos(b),span*sin(b)
            if j<=6:
                petiole.append((x,y,z))
            if j<6:
                continue
            u=(j-6)/22
            ribs.append((x,y,z+.0003))
            half=width*(.025+sin(pi*u)**.72)*(1-.27*u)
            for k in range(-3,4):
                v=k/3
                lateral=v*half*(1+.047*sin(23*u+i))
                fold=(.29*abs(v)**1.6+.09*sin(19*u+i)*v*v)*half
                pts.append((x-lateral*sin(b),y+lateral*cos(b),z+fold+curl*lateral*u))
        faces=[(j,j+7,j+8,j+1) for j in range(22*7) if j%7!=6]
        blade=mesh('Blade',pts,faces,'leaf' if i%6 else 'sage')
        blade.modifiers.new('Lamina','SOLIDIFY').thickness=.00024
        rod('Stem',petiole,.00115,'leaf')
        rib=rod('Midrib',ribs,.00047,'sage')
        for j,p in enumerate(rib.data.splines[0].points):
            p.radius=1-.9*j/22


def citrus(rng,variation,mat):
    # Shoulder and button dimple. Small flat seat stays fixed under deformation.
    h=.075+variation*rng.uniform(-.006,.004)
    r=.038+variation*rng.uniform(-.002,.001)
    phase=variation*rng.uniform(-pi,pi)
    lean=variation*rng.uniform(-.002,.002)
    profile=[(.006,0),(.009,.00025)]
    for i in range(1,38):
        a=pi*(.07+.86*i/38)
        profile.append((r*sin(a)*(1+.025*cos(a)),h*(1-cos(a))/2))
    profile.extend([(.007,h-.0011),(.004,h-.0023),(.0025,h-.0039),(.0008,h-.004)])
    peel=turn('Peel',profile,mat)
    for v in peel.data.vertices:
        x,y,z=v.co
        a=math.atan2(y,x)
        rho=1+variation*(.018*sin(3*a+phase)+.009*cos(7*a-.8+phase)+.012*cos(2*a+phase))
        v.co.x=x*rho+lean*(z/h)**2
        v.co.y=y*rho
        v.co.z+=variation*.00082*sin(4*a+phase)*sin(pi*z/h)
    peel.data.update()
    turn('Calyx',[(.002,h-.004),(.0045,h-.002),(.002,h-.001)],'leaf',(lean,0,0),5,.24)
    rod('Stem',[(lean,0,h-.002),(lean+.001*cos(phase),.001*sin(phase),h+.0015)],.0012,'olive')
    if rng.random()<.58*variation:
        pts=[]
        for i in range(17):
            t=i/16
            for j in (-1,0,1):
                w=j*(.0001+.006*sin(t*pi))
                d=.032*t
                pts.append((lean+d*cos(phase)-w*sin(phase),d*sin(phase)+w*cos(phase),
                            h+.0005+.004*sin(t*pi)-.009*t*t+.21*abs(w)))
        leaf=mesh('Blade',pts,[(j,j+3,j+4,j+1) for j in range(48) if j%3<2],'leaf')
        leaf.modifiers.new('Lamina','SOLIDIFY').thickness=.00025
        rod('Midrib',pts[1::3],.00035,'sage')


def mug(mat):
    center=(-.016,0,0)
    profile=[(.023,.0032),(.026,.0028),(.027,.0004),(.028,0),(.031,0),(.032,.001),(.032,.004),
        (.035,.006),(.039,.009),(.042,.014),(.043,.019),(.044,.026),(.045,.05),(.046,.076),
        (.0469,.09),(.047,.0938),(.0466,.0952),(.0455,.096),(.0445,.096),(.0435,.0954),
        (.043,.094),(.0428,.09),(.041,.03),(.04,.02),(.037,.014),(.031,.011),(.021,.01)]
    turn('Glaze',profile,mat,center)
    turn('Lip',[(.04692,.0905),(.04706,.0907),(.04709,.0916),(.047,.0917),(.0468,.091)],'brass',center,hollow=True)
    turn('Espresso',[(.0426,.08),(.0427,.083),(.0424,.0834),(.0419,.0828),(.04,.08245),(.033,.08243)],'coffee',center)
    turn('Crema',[(.0415,.08268),(.0419,.08288),(.0409,.08278),(.0404,.08257)],'oak',center,11,.006,True)
    # Oval swept handle with broadened roots, terminating inside the ceramic wall.
    pts=[]
    for j in range(49):
        a=pi*j/48
        x=.028+.035*sin(a)+.001*cos(a)
        z=.05+.028*cos(a)
        n=Vector((.028*sin(a),0,.035*cos(a)-.001*sin(a))).normalized()
        wide=1+.52*abs(cos(a))**22
        for k in range(20):
            b=tau*k/20
            pts.append((x+n.x*.0055*wide*cos(b),.007*wide*sin(b),z+n.z*.0055*wide*cos(b)))
    faces=[]
    for j in range(48):
        for k in range(20):
            u,v=20*j+k,20*j+(k+1)%20
            faces.append((u,u+20,v+20,v))
    faces.extend([list(range(19,-1,-1)),list(range(960,980))])
    o=mesh('Pulled handle',pts,faces,mat)
    # Cap winding follows the open end loops.
    for f in list(o.data.polygons)[-2:]:
        f.flip()


def binding(rng,variation,m):
    # Separate page signatures with a slight fore-edge swell, exposed on three sides.
    for j in range(18):
        width=.188+variation*rng.uniform(-.0014,.0014)
        depth=.137+variation*rng.uniform(-.001,.001)
        z=.0035+(j+.5)*.025/18
        o=box('Signature',(0,.0008,z),(width,depth,.025/18),'paper' if j%4 else 'cream',.00018)
        for v in o.data.vertices:
            if v.co.y>0:
                v.co.y+=.0015*sin(pi*j/17)
    for z in (.00175,.03025):
        box('Linen case',(0,0,z),(.196,.146,.0035),m,.0013)
        box('Hinge',(0,-.063,z),(.192,.0013,.00365),m,.0005)
    # Bent quarter binding, convex towards the reader.
    steps=24
    verts=[]
    for j in range(steps+1):
        t=j/steps
        for sign in (-1,1):
            verts.append((sign*.097,-.068-.005*sin(pi*t)**.64,.001+.03*t))
    spine=mesh('Spine',verts,[(i,i+1,i+3,i+2) for i in range(0,2*steps,2)],m)
    spine.modifiers.new('Book cloth','SOLIDIFY').thickness=.001
    for x in (-.084,-.078,-.049,.049,.078,.084):
        points=[(x,-.0682-.005*sin(pi*j/steps)**.64,.001+.03*j/steps) for j in range(steps+1)]
        rod('Gilt band',points,.00065,'brass')
    for z in (.010,.022):
        rod('Frame',[(-.035,-.07255,z),(.035,-.07255,z)],.00041,'brass')
    for x in (-.035,.035):
        rod('Frame',[(x,-.0683-.005*sin(pi*j/steps)**.64,.001+.03*j/steps) for j in range(7,18)],.00038,'brass')
    for k in (-1,1):
        box('Foil rule',(k*.086,0,.032),(.0009,.113,.0001),'brass')
        box('Foil rule',(0,k*.056,.032),(.172,.0009,.0001),'brass')
    rays=rng.choice((12,16,20)) if variation else 16
    for i in range(rays):
        a=tau*i/rays
        box('Sunburst',(.019*cos(a),.019*sin(a),.032),(.02 if i%2 else .012,.001,.00012),'brass').rotation_euler.z=a



def build(item,seed):
    name=item['name']
    kind=item['kind']
    m=item['material']
    rng=random.Random(str(seed)+name)
    g=group(name,item['base'],item['scale'],item['angle'])
    g['purpose']=kind
    if kind=='tray':
        box('Bed',(0,0,.003),(.256,.194,.006),m,.003)
        for sign in (-1,1):
            box('Rail',(0,sign*.093,.014),(.256,.008,.016),m,.003)
            box('End',(sign*.124,0,.014),(.008,.178,.016),m,.003)
            box('Inlay',(0,sign*.093,.0219),(.244,.001,.0003),'brass')
    variation=settings['variation']
    if kind=='cup':
        mug(m)
    if kind=='book':
        binding(rng,variation,m)
    if kind=='lamp':
        turn('Cast foot',[(.075,0),(.078,.0005),(.0797,.0015),(.08,.003),(.08,.008),(.0797,.01),(.078,.012),(.067,.013),(.065,.014),(.063,.022),
             (.039,.028),(.027,.035),(.022,.05),(.016,.052),(.012,.061),(.01,.19),
             (.015,.196),(.015,.206),(.024,.22),(.023,.24)],m)
        for z,r in [(.013,.074),(.057,.017),(.18,.013),(.191,.014),(.237,.025)]:
            turn('Collar',[(r,z),(r+.001,z+.002),(r,z+.004)],m)
        # Joined outer and inner folds, approximately 0.6 mm shell thickness.
        shade=turn('Pleated silk',[(.116,.222),(.115,.226),(.069,.375),(.068,.377),(.0674,.377),(.0684,.375),(.1144,.226),(.1154,.222)],'linen',
             flutes=44,amount=.025,hollow=True)
        # Fold valleys transmit less light. Keep the rib structure editable.
        valley=shade.data.materials[0].copy()
        valley.name='Silk shadow'
        valley.node_tree.nodes.get('Principled BSDF').inputs['Emission Strength'].default_value=.48
        shade.data.materials.append(valley)
        for face in shade.data.polygons:
            face.material_index=int(face.index%4 in (1,2))
            face.use_smooth=False
        for r,z in [(.119,.222),(.071,.376)]:
            turn('Binding',[(r,z),(r,z+.004),(r-.005,z+.004),(r-.005,z)],m,hollow=True)
        for a in (0,tau/3,2*tau/3):
            rod('Spider',[(0,0,.366),(.069*cos(a),.069*sin(a),.378)],.0011,m)
        turn('Finial',[(.004,.238),(.004,.38),(.009,.384),(.007,.392),(.002,.395)],m)
    if kind=='card':
        box('Envelope',(0,0,.00045),(.158,.104,.0009),m)
        for sign in (-1,1):
            rod('Paper seam',[(sign*.078,.051,.001),(0,-.018,.001)],.00038,'oak')
        mesh('Fold',[(-.078,.051,.001),(0,-.018,.001),(.078,.051,.001)],[(0,1,2)],'cream')
        turn('Seal',[(.011,.001),(.012,.002),(.011,.003),(.009,.0034),(.008,.0026)],'wine',(0,-.015,0),7,.065)
        for i in range(6):
            a=i*pi/3
            rod('Wax impression',[(.002*cos(a),-.015+.002*sin(a),.00265),
                (.006*cos(a),-.015+.006*sin(a),.00265)],.00065,'wine')
    if kind=='pencil':
        rod('Barrel',[(-.072,0,.0045),(.073,0,.0045)],.0045,m)
        rod('Eraser',[(-.089,0,.0045),(-.082,0,.0045)],.00445,'clay')
        rod('Ferrule',[(-.082,0,.0045),(-.072,0,.0045)],.00449,'brass')
        turn('Cedar',[(.0045,0),(.001,.014)],'oak',(.073,0,.0045)).rotation_euler.y=pi/2
        rod('Graphite',[(.087,0,.0045),(.09,0,.0045)],.001,'ink')
    if kind=='bottle':
        turn('Fluted body',[(.024,.003),(.027,.002),(.028,0),(.033,0),(.034,.001),(.035,.005),
             (.039,.008),(.041,.012),(.042,.021),(.042,.122),(.0417,.136),(.04,.146),(.038,.153),
             (.034,.16),(.025,.172),(.02,.18),(.017,.188),(.016,.196),(.016,.222),(.017,.226),
             (.019,.228),(.019,.229),(.017,.23),(.017,.233),(.019,.235),(.019,.238),(.017,.24),
             (.014,.24),(.013,.239),(.013,.233),(.012,.218)],m,flutes=22,amount=.039)
        turn('Bare foot',[(.028,.0001),(.034,.0001),(.0355,.0038),(.034,.0045),(.028,.004)],'clay',hollow=True)
        turn('Stopper',[(.0128,.219),(.013,.239),(.016,.2402),(.016,.244),(.015,.245)],'walnut')
    if kind=='jar':
        turn('Canister',[(.041,0),(.05,.004),(.052,.017),(.052,.096),(.049,.109),(.045,.112)],m)
        turn('Lid',[(.052,.112),(.053,.113),(.053,.118),(.052,.120),(.049,.122),(.017,.125),(.01,.127),(.008,.132),(.012,.136),(.012,.139),(.01,.14)],'walnut')
    if kind=='orange':
        citrus(rng,variation,m)
    if kind=='plant':
        turn('Pot',[(.042,0),(.045,.002),(.058,.092),(.062,.094),(.062,.108),(.054,.109),(.053,.085)],m)
        turn('Compost',[(.052,.09),(.054,.099)],'soil')
        foliage(rng,variation)
    return g
