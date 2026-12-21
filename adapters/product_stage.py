"""Height-relative display furniture for a measured solid."""
import bpy
import math
import json
from mathutils import Vector

bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
h=data['height']
dial=data['style']=='dial'
obj=envelope(scene,data)
r=max(math.hypot(x,y) for ring in data['rings'] for x,y,z in ring)/h
span=max(1,r)
x=-.72*span if dial else 0
obj.location.x=x*h


def material(name,color,metal,rough):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    set_surface(m,color,metal,rough)
    return m


def set_surface(m,color,metal,rough):
    inputs=m.node_tree.nodes.get('Principled BSDF').inputs
    inputs['Base Color'].default_value=(*color,1)
    inputs['Metallic'].default_value=metal
    inputs['Roughness'].default_value=rough


def box(name,loc,size,mat,bevel=0):
    bpy.ops.mesh.primitive_cube_add(size=1,location=Vector(loc)*h)
    o=bpy.context.object
    o.name=name
    o.dimensions=Vector(size)*h
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    o.data.materials.append(mat)
    if bevel:
        b=o.modifiers.new('Edge radius','BEVEL')
        b.width=h*bevel
        b.segments=5
        o.modifiers.new('Planar normals','WEIGHTED_NORMAL')
    return o


ink=material('Midnight enamel',(.015,.045,.064),.22,.31)
brass=material('Champagne trim',(.69,.386,.138),.88,.26)
ivory=material('Bone lacquer',(.72,.61,.44),.08,.34)
ground=material('Slate',(.036,.046,.064),0,.67)
box('Desk',(0,0,-.65),(80,80,.2),ground)
w=(4.55 if dial else 2.9)*span
box('Chassis',(0,0,-.36),(w,3*span,.38),ink,.1)
box('Reveal',(0,0,-.155),(w-.08,3*span-.08,.03),brass,.012)
box('Face',(0,0,-.07),(w,3*span,.14),ivory,.045)
if dial:
    set_surface(obj.data.materials[0],(.23,.29,.32),.68,.38)
    twin=obj.copy()
    scene.collection.objects.link(twin)
    twin.name='Linked control'
    twin.location.x=1.22*span*h
    twin.scale=(.58,)*3
    for cx,scale in [(x,1),(1.22*span,.58)]:
        for i in range(31):
            a=math.radians(-140+i*280/30)
            d=(r+.165)*scale
            length=(.135 if i%5==0 else .063)*scale
            tick=box('Index', (cx+d*math.sin(a),d*math.cos(a),.004),
                     (.025*scale,length,.008),ink)
            tick.rotation_euler.z=-a
        top=max(math.hypot(v[0],v[1]) for v in data['rings'][-1])/h
        box('Needle',(cx,top*.64*scale,scale+.006),(.045*scale,top*.55*scale,.012),brass,.005)
        bpy.ops.mesh.primitive_torus_add(major_radius=(r+.035)*scale*h,minor_radius=.018*h,
                                        major_segments=128,location=(cx*h,0,.018*h))
        bpy.context.object.data.materials.append(brass)
scene.world=bpy.data.worlds.new('Ambient')
scene.world.color=(.22,.24,.3)
for name,pos,power,size,color in [
    ('Softbox',(-3,-3,5),490,4,(1,.84,.67)),
    ('Strip',(2,2,3),330,3,(.68,.85,1)),
    ('Return',(4,-1,2),110,2,(1,.8,.55))]:
    bpy.ops.object.light_add(type='AREA',location=Vector(pos)*h*span)
    lamp=bpy.context.object
    lamp.name=name
    lamp.rotation_euler=(-lamp.location).to_track_quat('-Z','Y').to_euler()
    lamp.data.energy=power*(h*span)**2
    lamp.data.color=color
    lamp.data.shape='RECTANGLE'
    lamp.data.size=size*h*span
    lamp.data.size_y=lamp.data.size*(.23 if name=='Strip' else .7)
bpy.ops.object.camera_add()
cam=scene.camera=bpy.context.object
cam.data.lens=52
cam.data.clip_start=.02*h
cam.data.clip_end=100*h*span
scene.frame_end=8
scene.render.fps=12
for i in range(1,9):
    a=.14+.055*(i-1)
    cam.location=Vector((6*math.sin(a),-6*math.cos(a),5.6))*h*span
    cam.rotation_euler=(Vector((0,0,.18*h))-cam.location).to_track_quat('-Z','Y').to_euler()
    for prop in ('location','rotation_euler'):
        cam.keyframe_insert(data_path=prop,frame=i)
scene.render.engine='CYCLES'
scene.cycles.samples=8
scene.cycles.seed=31
scene.cycles.use_denoising=True
scene.render.resolution_x=384
scene.render.resolution_y=320
scene.render.resolution_percentage=100
scene.view_settings.view_transform='AgX'
scene.view_settings.exposure=-.65
scene.frame_set(1)
scene.render.filepath='//preview.png'
check()
bpy.ops.wm.save_as_mainfile(filepath=str(out/'source.blend'))
