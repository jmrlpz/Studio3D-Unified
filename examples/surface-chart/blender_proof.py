"""Disposable native proof using already-built surface charts, not a scene generator."""
import json
import sys
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from studio3d.surface_blender import new_material
from studio3d.formed_surround import new_blender_surround
import bmesh

root = Path(sys.argv[sys.argv.index("--")+1]).resolve()
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = 18
sc.cycles.seed = 33
sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = 800, 520
sc.render.resolution_percentage = 100
sc.view_settings.view_transform = "AgX"
sc.world = bpy.data.worlds.new("Cool bounce")
sc.world.color = (.20,.23,.28)


def aim(obj, point):
    obj.rotation_euler = (Vector(point)-obj.location).to_track_quat("-Z", "Y").to_euler()


def cube(name, loc, size, mat=None, radius=.0015):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o=bpy.context.object
    o.name=name
    o.dimensions=size
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    m=o.modifiers.new("Physical edge radius","BEVEL")
    m.width=radius
    m.segments=3
    o.modifiers.new("Face-weighted normals","WEIGHTED_NORMAL")
    if mat: o.data.materials.append(mat)
    return o


def simple(name, color, rough, metal=0):
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    node=mat.node_tree.nodes.get("Principled BSDF")
    node.inputs["Base Color"].default_value=(*color,1)
    node.inputs["Roughness"].default_value=rough
    node.inputs["Metallic"].default_value=metal
    return mat


def linear(x):
    return x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4


def area(name,loc, target, power,size,color):
    bpy.ops.object.light_add(type="AREA",location=loc)
    o=bpy.context.object
    o.name=name; o.data.energy=power; o.data.shape="DISK"; o.data.size=size
    o.data.color=color
    aim(o,target)
    return o


def make(kind):
    spec=json.loads((root/kind/"surface.json").read_text())
    w,h=spec["size_m"]
    cx,cz=(.19,.143) if kind=="cover" else (.84,.248)
    x=cx-w/2
    z=cz-h/2
    base=spec["base"]
    control=simple(kind+" / unworn",list(map(linear,base["base_color_srgb"])),
                   base["roughness"],base["metalness"])
    zoned=new_material(kind+" / localized",root/kind)
    retainer=simple(kind+" / sides",(.13,.135,.115),.56)
    body=cube(kind+" / main stock",(cx,.032,cz),(w+.012,.065,h+.013),retainer)
    foot_height=cz-h/2-.0065
    for sign in (-1,1):
        cube(kind+" / mount foot", (cx+sign*w*.25,.037,foot_height/2),
             (w*.16,.10,foot_height),retainer)
    me=bpy.data.meshes.new(kind+" / planar editable UV chart")
    me.from_pydata([(x,-.001,z),(x+w,-.001,z),(x+w,-.001,z+h),(x,-.001,z+h)],[],[(0,1,2,3)])
    me.update()
    layer=me.uv_layers.new(name="Metric chart")
    for loop, uv in zip(layer.data,[(0,0),(1,0),(1,1),(0,1)]):
        loop.uv=uv
    ob=bpy.data.objects.new(kind+" / face layer",me)
    sc.collection.objects.link(ob)
    me.materials.append(control)
    return ob,zoned


rubber=simple("Hardware rubber",(.035,.032,.027),.87)
steel=simple("Hardware steel",(.25,.25,.22),.34,.87)
floor=simple("Sweep",(.095,.094,.088),.79)
cube("Ground",(.45,.20,-.035),(3,3,.05),floor)
cover,cover_finish=make("cover")
stone,stone_finish=make("masonry")
cube("Recessed finger-pull anchor",(.19,-.013,.218),(.154,.035,.013),steel)
cube("Rubber stop",(.30,-.013,.104),(.021,.012,.018),rubber)
cube("Joint cap above damp course",(.682,.030,.432),(.43,.078,.018),steel)
for x,z in [(.048,.085),(.332,.202)]:
    bpy.ops.mesh.primitive_cylinder_add(vertices=20,radius=.0045,depth=.003,
                                        location=(x,-.003,z),rotation=(1.5708,0,0))
    bpy.context.object.name="Recessed socket witness"
    bpy.context.object.data.materials.append(steel)
a=area("Broad exterior",(.28,-.72,.57),(.44,0,.18),38,.58,(1,.88,.72))
b=area("Raking bounce",(.95,-.82,.30),(.60,0,.22),15,.42,(.69,.81,1))
# Two dissimilar applications of the same native geometry operator.
profiles = {
    "Instrument / formed service boss": (
        (.296, -.0015, .172),
        [(0,.027,.023,5,.016,.016,2),(.004,.027,.023,5,.016,.016,2),
         (.010,.023,.020,3.4,.014,.014,2),(.015,.019,.018,2,.012,.012,2),
         (.018,.018,.018,2,.012,.012,2)]),
    "Facade / splayed conduit liner": (
        (1.065, -.0015, .271),
        [(0,.066,.053,6,.045,.035,4),(.009,.066,.053,6,.042,.032,3.7),
         (.023,.056,.046,5,.034,.030,3),(.038,.045,.042,3,.029,.028,2),
         (.043,.043,.041,2.6,.029,.028,2)]),
}
geometry_report={}
for name, (location, profile) in profiles.items():
    obj=new_blender_surround(name,profile)
    sc.collection.objects.link(obj)
    obj.location=location
    obj.rotation_euler.x=1.57079632679
    obj.data.materials.append(steel)
    obj.data.materials.append(rubber)
    for poly, face_role in zip(obj.data.polygons,obj.data.attributes["surface_role"].data):
        if face_role.value==1:
            poly.material_index=1
    mesh=bmesh.new()
    mesh.from_mesh(obj.data)
    report=dict(vertices=len(mesh.verts),faces=len(mesh.faces),
                nonmanifold=sum(not e.is_manifold for e in mesh.edges),
                volume_m3=mesh.calc_volume(signed=True))
    mesh.free()
    assert report["nonmanifold"]==0 and report["volume_m3"]>0, (name,report)
    geometry_report[name]=report
(root/"surrounds.json").write_text(json.dumps(geometry_report,indent=2))

bpy.ops.object.camera_add()
cam=bpy.context.object
cam.data.lens=49
sc.camera=cam
bpy.context.preferences.filepaths.save_version=0

for name,pos,target in [
    ("main",(.84,-2.05,.74),(.65,0,.208)),
    ("rake",(.20,-2.01,.60),(.65,0,.208)),
]:
    cam.location=pos; aim(cam,target)
    if name=="rake":
        a.data.energy=21; b.data.energy=32
    for style in ["control","localized"]:
        if style=="localized":
            cover.data.materials[0]=cover_finish
            stone.data.materials[0]=stone_finish
        sc.render.filepath=str(root/(name+"-"+style+".png"))
        bpy.ops.render.render(write_still=True)
        if style=="localized" and name=="main":
            bpy.ops.wm.save_as_mainfile(filepath=str(root/"Surface-Chart-Proof.blend"))
    cover.data.materials[0]=bpy.data.materials["cover / unworn"]
    stone.data.materials[0]=bpy.data.materials["masonry / unworn"]
