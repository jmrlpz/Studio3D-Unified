"""Evaluated Blender diagnostics. No scene mutations."""
from bpy_extras.object_utils import world_to_camera_view
from mathutils.bvhtree import BVHTree
import bpy, bmesh, math

def rounded(v): return [round(n,7) for n in v]

def audit(spec):
    scene=bpy.context.scene
    bpy.context.view_layer.update()
    dg=bpy.context.evaluated_depsgraph_get()
    objs={}
    trees={}
    warnings=[]
    relations=[]
    scale=scene.unit_settings.scale_length
    cam=scene.camera
    report={"units_m_per_bu":scale,"frame":scene.frame_current,"objects":objs,"warnings":warnings,
            "relations":relations,"limitations":["evaluated viewport meshes, no instances or render-only displacement",
            "surface overlap tests can miss containment, tangency and coplanar penetration",
            "world bounds give a support estimate for level surfaces only"]}
    if cam:
        c=cam.data
        report["camera"]={"location":rounded(cam.matrix_world.translation),"lens_mm":c.lens,"sensor_mm":c.sensor_width,
                          "type":c.type,"focus_bu":c.dof.focus_distance if c.dof.use_dof else None,
                          "fstop":c.dof.aperture_fstop if c.dof.use_dof else None}
    limit=min(max(1,int(spec.get("face_limit",60000))),250000)
    remaining=250000
    subject=spec.get("subject")
    for o in sorted(scene.objects,key=lambda obj:obj.name!=subject):
        ev=o.evaluated_get(dg)
        row=objs[o.name]={"type":o.type,"parent":o.parent.name if o.parent else None,
                         "xyz_m":rounded(ev.matrix_world.translation*scale),
                         "orientation_xyz_rad":rounded(ev.matrix_world.to_euler()),
                         "hidden_render":o.hide_render}
        if o.type=="LIGHT":
            row.update(energy=o.data.energy,shape=o.data.type)
        if o.type!="MESH": continue
        row["materials"]=[m.name for m in ev.data.materials if m]
        bm=bmesh.new()
        bm.from_mesh(ev.data)
        bm.transform(ev.matrix_world)
        bm.normal_update()
        if not bm.verts:
            warnings.append(o.name+" is empty")
            bm.free()
            continue
        lo=[min(v.co[i] for v in bm.verts) for i in range(3)]
        hi=[max(v.co[i] for v in bm.verts) for i in range(3)]
        row.update(bounds_m=[rounded([x*scale for x in b]) for b in (lo,hi)],
                   size_m=rounded([(hi[i]-lo[i])*scale for i in range(3)]),
                   faces=len(bm.faces),vertices=len(bm.verts),
                   boundary=sum(e.is_boundary for e in bm.edges),
                   nonmanifold=sum(not e.is_manifold for e in bm.edges),
                   mixed_winding=sum(e.is_manifold and not e.is_contiguous for e in bm.edges),
                   zero_area=sum(f.calc_area()*scale**2<1e-14 for f in bm.faces),
                   loose=sum(not v.link_edges for v in bm.verts))
        if row["nonmanifold"]==0 and bm.faces:
            row["signed_volume_m3"]=bm.calc_volume(signed=True)*scale**3
        if o.name==subject and cam:
            step=max(1,len(bm.verts)//2500)
            uv=[world_to_camera_view(scene,cam,v.co) for i,v in enumerate(bm.verts) if i%step==0]
            row["frame_xy_bottom_left"]=[rounded([fn(p[i] for p in uv) for i in (0,1)]) for fn in (min,max)]
            row["behind_camera_samples"]=sum(p.z<=0 for p in uv)
        if 0<len(bm.faces)<=min(limit,remaining):
            remaining-=len(bm.faces)
            bm.faces.ensure_lookup_table()
            tree=BVHTree.FromBMesh(bm)
            trees[o.name]=tree
            row["self_crossing_pairs"]=sum(i<j and not set(bm.faces[i].verts).intersection(bm.faces[j].verts)
                                            for i,j in tree.overlap(tree))
        else:
            row["self_crossing_pairs"]=None
            warnings.append(o.name+" overlap not evaluated (face budget or empty mesh)")
        bm.free()
    if subject:
        one=objs[subject]
        lo,hi=one["bounds_m"]
        for key,other in objs.items():
            if key==subject or "bounds_m" not in other: continue
            a,b=other["bounds_m"]
            overlap=[min(hi[i],b[i])-max(lo[i],a[i]) for i in range(3)]
            pairs=None
            if min(overlap)>=0 and subject in trees and key in trees:
                pairs=len(trees[subject].overlap(trees[key]))
            relations.append({"subject":subject,"other":key,"axis_overlap_m":rounded(overlap),
                              "gap_above_m":round(lo[2]-b[2],7),"surface_hits":pairs})
        if "support" in spec or "support_z" in spec:
            plane=float(spec.get("support_z",0))
            if "support" in spec:
                plane=objs[spec["support"]]["bounds_m"][1][2]
                rel=next(row for row in relations if row["other"]==spec["support"])
                if min(rel["axis_overlap_m"][:2])<=0: raise ValueError("No XY support overlap")
            report["gap_m"]=round(lo[2]-plane,7)
            report["support_z"]=plane
    return report
