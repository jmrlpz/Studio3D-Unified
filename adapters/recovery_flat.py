"""Planar relief from a checked foreground with preserved cutouts and a calibrated thickness."""
import bpy,bmesh
import math
from mathutils import Vector
from studio3d.base import require


def build_flat(scene,spec,material,light,aim):
    rings=spec['rings']
    w,t=spec['width'],spec['thickness']
    xs,ys=zip(*rings[0])
    cx,cy=(min(xs)+max(xs))/2,(min(ys)+max(ys))/2
    scale=w/(max(xs)-min(xs))
    h=(max(ys)-min(ys))*scale
    extent=max(w,h)
    curve=bpy.data.curves.new('Editable perimeter and cutouts','CURVE')
    curve.dimensions='2D'
    curve.fill_mode='BOTH'
    curve.extrude=t/2
    for ring in rings:
        spline=curve.splines.new('POLY')
        spline.points.add(len(ring)-1)
        for point,(x,y) in zip(spline.points,ring):
            point.co=((x-cx)*scale,(cy-y)*scale,0,1)
        spline.use_cyclic_u=True
    guide=bpy.data.objects.new('Contour source',curve)
    scene.collection.objects.link(guide)
    guide.location.z=t/2
    bpy.context.view_layer.update()
    mesh=bpy.data.meshes.new_from_object(guide.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    guide.hide_render=True
    guide.hide_set(True)
    bm=bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=scale*.001)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    require(all(e.is_manifold for e in bm.edges),'Intersecting or touching contours. Reacquire the part.')
    bm.to_mesh(mesh)
    bm.free()
    obj=bpy.data.objects.new('Measured silhouette',mesh)
    scene.collection.objects.link(obj)
    obj.location.z=t/2
    obj['expected_holes']=len(rings)-1
    obj['expected_width']=w
    obj['expected_thickness']=t
    bevel=obj.modifiers.new('Edge catch','BEVEL')
    bevel.width=min(.10*t,.002*w)
    bevel.segments=3
    bevel.harden_normals=True
    # Acute tips can shrink during beveling. Re-evaluate actual extents and
    # reduce only the edge treatment before saving, never the calibrated outline.
    for _ in range(8):
        bpy.context.view_layer.update()
        if abs(obj.dimensions.x-w)<8e-6 and abs(obj.dimensions.z-t)<8e-6:break
        bevel.width*=.5
    else:
        obj.modifiers.remove(bevel)
    obj['edge_width_m']=obj.modifiers[0].width if obj.modifiers else 0.
    mesh.materials.append(material('Diffuse estimate',spec['color'],.43))
    bpy.ops.mesh.primitive_plane_add(size=extent*15)
    base=bpy.context.object
    base.name='Studio support'
    base.data.materials.append(material('Support',(.28,.28,.28)))
    lx,ly=spec['direction']
    light('Key',(lx*extent,-ly*extent,1.6*extent),(0,0,0),62*extent**2,.78*extent,extent)
    light('Edge',(-.65*extent,.7*extent,.5*extent),(0,0,0),12*extent**2,.2*extent,.8*extent)
    bpy.ops.object.camera_add(location=(0,0,3*extent))
    cam=scene.camera=bpy.context.object
    cam.rotation_euler=(0,0,0)
    cam.data.type='ORTHO'
    cam.data.ortho_scale=1.3*max(w,h*4/3)
    cam.data.clip_start=.001*extent
    cam.data.clip_end=30*extent
    for frame,tilt in [(1,0),(25,.91),(49,0)]:
        cam.location=(0,-3*extent*math.sin(tilt),3*extent*math.cos(tilt))
        cam.rotation_euler=(tilt,0,0)
        cam.keyframe_insert(data_path='location',frame=frame)
        cam.keyframe_insert(data_path='rotation_euler',frame=frame)
    scene.frame_set(1)


def verify_flat(s,objects,capture):
    obj=s.objects['Measured silhouette']
    bm=bmesh.new()
    bm.from_mesh(obj.data)
    require(all(e.is_manifold and e.is_contiguous for e in bm.edges) and bm.calc_volume(signed=True)>0,
            'Inconsistent extrusion on reopen')
    require(len(bm.verts)-len(bm.edges)+len(bm.faces)==2-2*obj['expected_holes'],'Hole count changed')
    require(abs(obj.dimensions.x-obj['expected_width'])<1e-5 and
            abs(obj.dimensions.z-obj['expected_thickness'])<1e-5,'Reopened size changed')
    bm.free()
    from studio3d.base import write
    from pathlib import Path
    write(Path(bpy.data.filepath).parent/'dimensions.json',dict(width_m=obj.dimensions.x,
          thickness_m=obj.dimensions.z,edge_width_m=obj['edge_width_m'],holes=obj['expected_holes']))
    capture(s,'front')
    s.frame_set(25)
    capture(s,'detail')
