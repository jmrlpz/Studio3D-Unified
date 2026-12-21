"""North Sound | editable tabletop, metric geometry. Run using Blender --factory-startup."""
from pathlib import Path
from math import pi,sin,cos,radians,atan2
import json,sys,time
import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

args=sys.argv[sys.argv.index('--')+1:]
art,out=map(lambda p:Path(p).resolve(),args[:2])
out.mkdir()
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.render.engine='CYCLES'
s.cycles.samples=6
s.cycles.max_bounces=5
s.cycles.diffuse_bounces=2
s.cycles.seed=31
s.cycles.use_denoising=True
s.render.resolution_x,s.render.resolution_y=480,320
s.render.resolution_percentage=100
s.render.fps=24
s.frame_start=1
s.frame_end=72
s.view_settings.view_transform='AgX'
s.view_settings.look='AgX - Medium High Contrast'
s.world=bpy.data.worlds.new('Blue hour')
s.world.color=(.14,.17,.23)
scene=s.collection
def add(o,mat=None,parent=None):
    if mat:o.data.materials.append(mat)
    if parent:o.parent=parent
    return o
def origin(name,x,y,z,theta=0):
    obj=bpy.data.objects.new(name,None)
    scene.objects.link(obj)
    obj.location=(x,y,z)
    obj.rotation_euler.z=radians(theta)
    obj.empty_display_size=.02
    return obj

def finish(name,color,rough,metal=0,coat=0,grain=None):
    mat=bpy.data.materials.new(name)
    if not mat.node_tree:mat.use_nodes=True
    tree=mat.node_tree
    surf=tree.nodes.get('Principled BSDF')
    surf.inputs['Base Color'].default_value=(*color,1)
    surf.inputs['Roughness'].default_value=rough
    surf.inputs['Metallic'].default_value=metal
    surf.inputs['Coat Weight'].default_value=coat
    surf.inputs['Coat Roughness'].default_value=.14
    if grain:
        size,depth,contrast=grain
        def node(k,x,y):
            n=tree.nodes.new('ShaderNode'+k)
            n.location=(x,y)
            return n
        def link(a,i,b,j):tree.links.new(a.outputs[i],b.inputs[j])
        coords=node('TexCoord',-1100,50)
        mapping=node('VectorMath',-890,50)
        mapping.operation='MULTIPLY'
        mapping.inputs[1].default_value=size
        link(coords,'Object',mapping,0)
        noise=node('TexNoise',-670,50)
        noise.inputs['Scale'].default_value=1
        noise.inputs['Detail'].default_value=5
        noise.inputs['Roughness'].default_value=.61
        noise.inputs['Distortion'].default_value=.23
        link(mapping,0,noise,0)
        ramp=node('ValToRGB',-405,175)
        for i,g in enumerate([1-contrast,1+contrast]):
            el=ramp.color_ramp.elements[i]
            el.position=.31+.38*i
            el.color=(*(v*g for v in color),1)
        link(noise,0,ramp,0)
        link(ramp,0,surf,'Base Color')
        bump=node('Bump',-210,-200)
        bump.inputs['Strength'].default_value=.48
        bump.inputs['Distance'].default_value=depth
        link(noise,0,bump,'Height')
        link(bump,0,surf,'Normal')
    return mat

def printed(name,file,rough):
    mat=finish(name,(1,1,1),rough)
    tree=mat.node_tree
    tex=tree.nodes.new('ShaderNodeTexImage')
    tex.image=bpy.data.images.load(str(art/file))
    tex.location=(-430,120)
    tree.links.new(tex.outputs[0],tree.nodes.get('Principled BSDF').inputs['Base Color'])
    return mat

def mesh(name,v,f,mat,parent=None,smooth=False):
    data=bpy.data.meshes.new(name)
    data.from_pydata(v,[],f)
    data.update()
    o=bpy.data.objects.new(name,data)
    scene.objects.link(o)
    if smooth:
        for p in data.polygons:p.use_smooth=True
    return add(o,mat,parent)

def lathe(name,path,mat,parent=None,n=144,teeth=0):
    vertices=[]
    for r,z in path:
        for i in range(n):
            a=2*pi*i/n
            rad=r+(teeth if i%2 else 0)
            vertices.append((rad*cos(a),rad*sin(a),z))
    faces=[]
    for j in range(len(path)):
        for i in range(n):
            k=(i+1)%n
            q=(j+1)%len(path)
            faces.append((j*n+i,j*n+k,q*n+k,q*n+i))
    return mesh(name,vertices,faces,mat,parent,not teeth)

def bevel(o,r):
    if r:
        b=o.modifiers.new('Edge roll','BEVEL')
        b.width=r
        b.segments=4
        b.harden_normals=True
        o.modifiers.new('Face normals','WEIGHTED_NORMAL')
    return o

def box(name,center,size,mat,parent=None,r=0):
    bpy.ops.mesh.primitive_cube_add(size=1,location=center)
    o=bpy.context.object
    o.name=name
    o.dimensions=size
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    return add(bevel(o,r),mat,parent)

def disk(name,xyz,r,h,mat,parent=None,b=0,n=128):
    bpy.ops.mesh.primitive_cylinder_add(vertices=n,radius=r,depth=h,location=xyz)
    o=bpy.context.object
    o.name=name
    return add(bevel(o,b),mat,parent)

def torus(name,xyz,r,small,mat,parent=None):
    bpy.ops.mesh.primitive_torus_add(location=xyz,major_radius=r,minor_radius=small,major_segments=144,minor_segments=12)
    o=bpy.context.object
    o.name=name
    for p in o.data.polygons:p.use_smooth=True
    return add(o,mat,parent)

def face(name,z,rx,ry,mat,parent,round=False):
    pts=[(cos(2*pi*i/192),sin(2*pi*i/192)) for i in range(192)] if round else [(-1,-1),(1,-1),(1,1),(-1,1)]
    o=mesh(name,[(u*rx,v*ry,z) for u,v in pts],[tuple(range(len(pts)))],mat,parent)
    uv=o.data.uv_layers.new()
    for i,(u,v) in enumerate(pts):uv.data[i].uv=((u+1)*.5,(v+1)*.5)
    return o

def line(name,pts,width,mat,parent):
    c=bpy.data.curves.new(name,'CURVE')
    c.dimensions='3D'
    c.bevel_depth=width
    c.bevel_resolution=3
    sp=c.splines.new('POLY')
    sp.points.add(len(pts)-1)
    for a,p in zip(sp.points,pts):a.co=(*p,1)
    o=bpy.data.objects.new(name,c)
    scene.objects.link(o)
    return add(o,mat,parent)

wood=finish('Oil | quarter sawn',(.132,.056,.022),.45,grain=((8,520,83),.00026,.72))
hide=finish('Oxblood hide',(.19,.038,.014),.46,grain=((1720,1720,900),.00032,.32))
edge=finish('Cut edges',(.55,.36,.155),.68,grain=((10,10,3600),.00018,.28))
cord=finish('Waxed flax',(.68,.43,.21),.58)
glaze=finish('Sea bottle | fired glaze',(.015,.135,.126),.24,coat=.36,grain=((135,135,186),.00013,.66))
porcelain=finish('Kaolin',(.78,.72,.56),.22,coat=.32)
coffee=finish('Dark roast',(.019,.006,.002),.135,coat=.27)
dark=finish('Ebonite',(.008,.013,.015),.29)
red=finish('Vermilion lacquer',(.69,.021,.009),.21,.17,.35)
silver=finish('Satin nickel',(.59,.61,.64),.24,.93)
gold=finish('Burnished fittings',(.69,.345,.079),.23,.94)
patina=finish('Oxidized scallops',(.24,.116,.035),.37,.75,grain=((690,690,980),.00006,.45))
plain=finish('Shop wax | shared',(.38,.16,.04),.59)
for j in range(-5,6):
    box('Walnut plank',(0,j*.117,-.018),(.98,.1167,.036),wood,r=.0006)

chart=origin('Survey sheet',-.041,.005,0,-14)
sheet=face('Contour print',.00032,.185,.13875,printed('Soundings','chart.png',.72),chart)
sheet.modifiers.new('Paper stock','SOLIDIFY').thickness=.00032
comp=origin('North Sound • 07',-.022,-.019,.00032,9)
body=lathe('Bezel',[(.043,0),(.051,0),(.052,.0003),(.0528,.0013),(.053,.002),(.053,.012),
    (.0527,.013),(.052,.0138),(.052,.014),(.052,.0158),(.0515,.0168),(.0508,.0173),
    (.0503,.01745),(.046,.01745),(.045,.01735),(.044,.0167),(.043,.0152),(.043,.013)],plain,comp,192)
disk('Case floor',(0,0,.003),.0434,.006,dark,comp,.00045)
lathe('Diamond grip',[(.0528,.004),(.0531,.004),(.0531,.010),(.0528,.010)],patina,comp,440,.00032)
for r,z,w,m in [(.053,.003,.00042,gold),(.053,.011,.00034,gold),(.050,.01745,.00016,patina),
                (.0465,.01747,.00015,gold),(.043,.014,.00045,gold),(.043,.009,.0006,patina)]:
    torus('Turned lip',(0,0,z),r,w,m,comp)
disk('Dial bed',(0,0,.00715),.043,.0023,dark,comp)
face('Enamel rose',.00831,.0433,.0433,printed('Printed rose','dial.png',.34),comp,True)
glass=finish('Crown glass',(.965,.99,.985),.055)
bs=glass.node_tree.nodes.get('Principled BSDF')
bs.inputs['Transmission Weight'].default_value=1
bs.inputs['IOR'].default_value=1.46
disk('Optical window',(0,0,.01484),.04298,.00082,glass,comp,.00019)
for k in range(3):
    a=2*pi*k/3+.4
    x,y=.0483*cos(a),.0483*sin(a)
    disk('Slotted fastener',(x,y,.01751),.00104,.00032,patina,comp,.0001,32)
    bar=box('Drive',(x,y,.017685),(.00162,.00023,.000045),dark,comp)
    bar.rotation_euler.z=a
for side,mat in [(1,red),(-1,silver)]:
    needle=mesh('Magnetic needle',[(-.0038,0,.010),(.0038,0,.010),(0,.035*side,.010),(0,0,.012)],
                [(0,3,2),(3,1,2),(0,1,3),(2,1,0)] if side==1 else [(2,3,0),(2,1,3),(3,1,0),(0,1,2)],mat,comp)
    needle.rotation_euler.z=-.66
disk('Pivot',(0,0,.0106),.00445,.0049,gold,comp,.0004)
disk('Ruby jewel',(0,0,.0131),.00248,.0009,dark,comp,.00035)
torus('Key ring',(0,.068,.002),.0125,.002,gold,comp)
stem=disk('Suspension pin',(0,.055,.006),.005,.011,patina,comp,.00068)
stem.rotation_euler.x=pi/2
for j in range(4):
    ring=torus('Collar',(0,.055+.0014*j,.006),.005,.00045,gold,comp)
    ring.rotation_euler.x=pi/2

cup=origin('Morning coffee',-.116,.086,.00032,21)
lathe('Thrown cup',[(.030,0),(.034,0),(.034,.003),(.037,.005),(.039,.011),(.042,.065),
    (.043,.079),(.043,.083),(.0427,.084),(.041,.0845),(.040,.084),(.039,.082),(.039,.074),
    (.036,.015),(.030,.009)],glaze,cup)
disk('Bowl bottom',(0,0,.006),.0305,.006,glaze,cup)
torus('Pale rim',(0,0,.084),.0416,.00094,porcelain,cup)
disk('Coffee',(0,0,.068),.039,.002,coffee,cup,.00045)
torus('Meniscus',(0,0,.069),.0385,.00054,coffee,cup)
line('Pulled handle',[(-.037-.036*cos(i*pi/64),0,.046+.026*sin(i*pi/64)) for i in range(-32,33)],.0057,glaze,cup)

book=origin('Log book',.166,.036,.00032,-19)
box('Book block',(0,0,.013),(.133,.189,.018),edge,book,.002)
for z in [.002,.024]:
    box('Soft calf',(0,0,z),(.142,.199,.004),hide,book,.00185)
box('Spine',(-.069,0,.013),(.008,.197,.025),hide,book,.0036)
for x in [-.063,.065]:
    for i in range(42):
        y=-.092+i*.00445
        line('Saddle stitch',[(x,y,.026),(x+.0003,y+.002,.02617),(x,y+.0036,.026)],.00022,cord,book)
for y in [-.094,.094]:
    for i in range(28):
        x=-.062+i*.0045
        line('Saddle stitch',[(x,y,.026),(x+.0034,y,.02604)],.00020,cord,book)
box('Elastic',(.048,0,.0267),(.009,.198,.0014),dark,book,.0006)
disk('Shared stud',(-.05,-.072,.0264),.004,.0016,plain,book,.00044)
for i,(t,size) in enumerate([('F I E L D    N O T E S',.009),('N O R T H    /    0 7',.004)]):
    bpy.ops.object.text_add(location=(-.006,.040-i*.009,.02604))
    letters=bpy.context.object
    letters.data.body=t
    letters.data.align_x='CENTER'
    letters.data.size=size
    letters.data.extrude=.000035
    add(letters,patina,book)
pencil=origin('Survey pencil',-.016,-.012,.030,32)
pencil.parent=book
for y,r,length,mat,n in [(0,.004,.118,dark,8),(-.064,.0039,.011,gold,64),(.062,.0042,.009,gold,64),(.07,.0037,.007,red,48)]:
    o=disk('Drafting tool',(0,y,0),r,length,mat,pencil,.00035,n)
    o.rotation_euler.x=pi/2
bpy.ops.mesh.primitive_cone_add(vertices=48,radius1=.00055,radius2=.004,depth=.014,location=(0,-.0765,0),rotation=(-pi/2,0,0))
add(bpy.context.object,gold,pencil)
for i in range(8):
    torus('Grip',(0,-.060-.0011*i,0),.00391,.00015,patina,pencil).rotation_euler.x=pi/2
box('Clip',(0,.049,.0044),(.0025,.031,.001),gold,pencil,.00045)

def area(name,pos,aim,scale,watt,color):
    bpy.ops.object.light_add(type='AREA',location=pos)
    o=bpy.context.object
    o.name=name
    o.data.shape='RECTANGLE'
    o.data.energy=watt
    o.data.size,o.data.size_y=scale
    o.data.color=color
    o.rotation_euler=(Vector(aim)-o.location).to_track_quat('-Z','Y').to_euler()
    return o

key=area('Window',(-.32,.22,.36),(0,0,0),(.19,.21),3.8,(1,.81,.59))
area('Cool return',(.27,.23,.22),(0,0,0),(.23,.49),1.3,(.49,.70,1))
area('Warm sliver',(.25,-.12,.17),(-.02,-.03,0),(.043,.27),.49,(1,.62,.36))
area('Skylight',(.245,.10,.47),(0,0,0),(.042,.21),.94,(1,.965,.89))
focus=origin('Rose focus',-.022,-.019,.011)
bpy.ops.object.camera_add()
cam=s.camera=bpy.context.object
cam.data.lens=52
cam.data.clip_start=.01
cam.data.dof.focus_object=focus
cam.data.dof.use_dof=True
cam.data.dof.aperture_fstop=9
def point(pos,aim):
    cam.location=pos
    cam.rotation_euler=(Vector(aim)-cam.location).to_track_quat('-Z','Y').to_euler()
for i in range(1,73):
    t=(i-1)/71
    t=t*t*(3-2*t)
    point((-.088+.172*t,-.316+.07*t,.466-.116*t),(-.007+.012*t,.046-.060*t,.009))
    cam.keyframe_insert(data_path='location',frame=i)
    cam.keyframe_insert(data_path='rotation_euler',frame=i)
s.frame_set(34)
bpy.ops.file.pack_all()
s.render.filepath='//field.png'
bpy.ops.wm.save_as_mainfile(filepath=str(out/'desk.blend'))
def render(name):
    s.render.filepath=str(out/name)
    bpy.ops.render.render(write_still=True)

if 'proof' in args:
    render('preview.png')
else:
    # Artist-authored desired finish in a separate unsaved render state.
    # No target material is saved into the project submitted for correction.
    body.material_slots[0].link='OBJECT'
    body.material_slots[0].material=gold
    for i in [1,20,34,53,72]:
        s.frame_set(i)
        render(f'{i}.png')
        xy=[]
        for radius,z in [(.055,0),(.055,.019),(.040,.016)]:
            ring=[]
            for j in range(96):
                theta=j*pi/48
                p=(radius*cos(theta),radius*sin(theta),z)
                v=world_to_camera_view(s,cam,body.matrix_world @ Vector(p))
                ring.append([v.x*480,320-v.y*320])
            xy.append(ring)
        (out/f'box-{i}.json').write_text(json.dumps(xy))
    (out/'job.json').write_text(json.dumps(dict(object='Bezel',source='desk.blend',train=[1,34],hold=[20,53,72],mask=True,fps=24)))
