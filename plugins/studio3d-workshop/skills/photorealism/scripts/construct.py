"""Optional data-driven entry point. Authors can instead call studio.py or bpy."""
import bpy, math
from mathutils import Vector
import studio

def branch(name,points,radius):
    curve=bpy.data.curves.new(name,"CURVE")
    curve.dimensions="3D"
    curve.bevel_depth=radius
    curve.bevel_resolution=4
    curve.resolution_u=12
    curve.use_fill_caps=True
    spline=curve.splines.new("BEZIER")
    spline.bezier_points.add(len(points)-1)
    for p,coords in zip(spline.bezier_points,points):
        p.co=coords[:3]
        p.radius=coords[3] if len(coords)>3 else 1
        p.handle_left_type=p.handle_right_type="AUTO"
    obj=bpy.data.objects.new(name,curve)
    bpy.context.collection.objects.link(obj)
    return obj

def build(spec):
    scene=bpy.context.scene
    scene.world=bpy.data.worlds.new("Sky")
    scene.world.color=spec.get("ambient",[.12,.14,.18])
    scene.view_settings.exposure=spec.get("exposure",0)
    materials={k:studio.material(name=k,**v) for k,v in spec.get("materials",{}).items()}
    objects={}
    if spec.get("terrain"): studio.landscape(**spec["terrain"])
    for row in spec.get("objects",[]):
        name=row["name"]
        if name in objects: raise ValueError("duplicate object "+name)
        if "profile" in row:
            obj=studio.form(name,row["profile"],**row.get("form",{}))
        elif "points" in row:
            obj=branch(name,row["points"],row["radius"])
        elif "box" in row:
            if min(row["box"])<=0: raise ValueError("box dimensions must be positive")
            bpy.ops.mesh.primitive_cube_add(size=1)
            obj=bpy.context.object
            obj.name=name
            obj.dimensions=row["box"]
            bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
            if row.get("bevel",0)>0:
                mod=obj.modifiers.new("Edge radius","BEVEL")
                mod.width=row["bevel"]
                mod.segments=4
                mod.harden_normals=True
        else: raise ValueError("object needs profile, box or points")
        objects[name]=obj
        obj.location=row.get("at",[0,0,0])
        obj.rotation_euler=[math.radians(a) for a in row.get("degrees",[0,0,0])]
        if "material" in row: obj.data.materials.append(materials[row["material"]])
        if "seat" in row: studio.settle(obj,float(row["seat"]))
        if "motion" in row:
            for frame,xyz,angles in row["motion"]:
                obj.location=xyz
                obj.rotation_euler=[math.radians(a) for a in angles]
                obj.keyframe_insert(data_path="location",frame=frame)
                obj.keyframe_insert(data_path="rotation_euler",frame=frame)
        if "physics" in row: studio.simulate(obj,**row["physics"])
    for light in spec.get("lights",[]): studio.area(**light)
    studio.camera(**spec["camera"])
    scene.frame_set(spec.get("frame",1))
    return objects
