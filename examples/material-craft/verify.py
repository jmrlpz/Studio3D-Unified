"""Native verification: locked matched pairs, editable masks/BSDF, and standalone append.

Usage: blender -b --factory-startup --disable-autoexec --python-exit-code 3
       --python verify.py -- /path/to/final/pairs
"""
import bpy, sys, math, json, hashlib
from pathlib import Path
from array import array

def signature():
    """Ignore surface assignment; include geometry, witness masks and camera/light controls."""
    h=hashlib.sha256();s=bpy.context.scene
    def put(x):
        h.update(repr(x).encode());h.update(b"\0")
    attrs = {}
    for ob in sorted(s.objects,key=lambda o:o.name):
        d=ob.data
        put((ob.name,ob.type,tuple(tuple(m) for m in ob.matrix_world)))
        if ob.type=="MESH":
            xyz=array("f",[0])*(len(d.vertices)*3);d.vertices.foreach_get("co",xyz);h.update(xyz.tobytes())
            put([tuple(p.vertices) for p in d.polygons]);put([(m.type,m.name) for m in ob.modifiers])
            aa=[a for a in d.attributes if a.name.startswith("sd_copper_")]; r={}
            for a in sorted(aa,key=lambda a:a.name):
                attr = "value" if a.data_type=="FLOAT" else "vector"
                b=array("f",[0])*(len(a.data)*(1 if attr=="value" else 3));a.data.foreach_get(attr,b);h.update(b.tobytes())
                assert b and all(math.isfinite(x) for x in b), a.name
                if attr=="value":assert 0<=min(b)<=max(b)<=1
                r[a.name]={"domain":a.domain,"range":[min(b),max(b)]}
            if aa: attrs[ob.name]=r
        elif ob.type=="LIGHT":
            put((d.type,d.energy,tuple(d.color),d.shape,d.size,d.size_y))
        elif ob.type=="CAMERA":
            put((d.type,d.lens,d.sensor_width,d.clip_start,d.clip_end,d.dof.use_dof))
        elif ob.type=="FONT":
            put((d.body,d.size,d.extrude,d.bevel_depth))
        elif ob.type=="CURVE":
            put((d.bevel_depth,[(sp.type,[tuple(p.co) for p in sp.points]) for sp in d.splines]))
    put((s.unit_settings.system,s.unit_settings.scale_length,s.camera.name,s.render.engine,s.cycles.device,
         s.cycles.samples,s.cycles.use_denoising,s.cycles.seed,s.render.resolution_x,s.render.resolution_y,
         s.render.resolution_percentage,s.render.film_transparent,s.render.use_compositing,s.view_settings.view_transform,
         list(s.world.node_tree.nodes["Background"].inputs[0].default_value),s.world.node_tree.nodes["Background"].inputs[1].default_value))
    assert not [i for i in bpy.data.images if i.source=="FILE" and i.filepath and not i.packed_file]
    return h.hexdigest(),attrs

def test_group(g):
    assert g.get("studio3d_material_contract")==1
    p=[n for n in g.nodes if n.type=="BSDF_PRINCIPLED"];assert sorted(n.inputs["Metallic"].default_value for n in p)==[0,0,1]
    assert all(n.inputs["Roughness"].is_linked and n.inputs["Normal"].is_linked for n in p)
    m=[n.label for n in g.nodes if n.type=="MIX_SHADER"]
    assert m==["Oxide covers copper","Porous mineral crust covers oxide"]
    o=next(n for n in g.nodes if n.type=="GROUP_OUTPUT")
    assert all(o.inputs[k].is_linked for k in ("Surface","Oxide Mask","Patina Mask"))
    return {"closures":len(p),"mixers":m,"diagnostic_sockets":["Oxide Mask","Patina Mask"]}

root=Path(sys.argv[-1]).resolve()
report={}
for case in ["housing","transfer"]:
    ids={};local={}
    snapshots={}
    for arm in ["A","B"]:
        f=root/f"{case}-{arm}.blend";bpy.ops.wm.open_mainfile(filepath=str(f),use_scripts=False)
        bpy.context.view_layer.update()
        h,attrs=signature();ids[arm]=h
        snapshots[arm]={o.name:[m.name for m in o.data.materials] for o in bpy.context.scene.objects if o.type=="MESH"}
        if arm=="B":
            local=test_group(bpy.data.node_groups["Studio3D | Copper weathering v1"])
            subjects={ob for ob,slots in snapshots["A"].items() if "A | Studio procedural copper" in slots}
            assert subjects and subjects <= set(attrs)
            assert all(any(m.startswith("Weathered copper |") for m in snapshots[arm][ob]) for ob in subjects)
    assert ids["A"]==ids["B"],"Geometry/attributes/shot mismatch"
    assert {ob for ob in snapshots["A"] if snapshots["A"][ob]!=snapshots["B"][ob]}==subjects
    report[case]={"same_shot_and_geometry_sha256":ids["A"],"attributes":attrs,"paired_shader":snapshots,"group":local}

# Simulate use outside the repo: append only the material and its native dependencies.
bpy.ops.wm.read_factory_settings(use_empty=True)
f=root/"housing-B.blend";name="Weathered copper | causal layers"
with bpy.data.libraries.load(str(f),link=False) as (src,dst):
    assert name in src.materials
    dst.materials=[name]
bpy.ops.mesh.primitive_uv_sphere_add(radius=.065)
sph=bpy.context.object;sph.data.materials.append(bpy.data.materials[name])
assert not [a for a in sph.data.attributes if a.name.startswith("sd_copper_")]
# Blender may keep an Asset Browser provenance/weak-reference Library record for
# appended data. Require no active linked IDs; verify by removing only the local
# ephemeral provenance record and reopening a standalone derivative.
assert all(x.library is None for x in list(bpy.data.materials)+list(bpy.data.node_groups)+list(bpy.data.meshes))
weak_records=len(bpy.data.libraries)
for lib in list(bpy.data.libraries):bpy.data.libraries.remove(lib)
asset=root/"standalone-append.blend"
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(asset),compress=True)
bpy.ops.wm.open_mainfile(filepath=str(asset),use_scripts=False)
assert not bpy.data.libraries and name in bpy.data.materials
app=test_group(next(n.node_tree for n in bpy.data.materials[name].node_tree.nodes if n.type=="GROUP"))
report["standalone_append"]={"no_addon":True,"no_external_link":True,"optional_input_attrs_absent":True,"removed_weak_provenance_records":weak_records,**app}
out=root/"verified.json";out.write_text(json.dumps(report,indent=2))
print("VERIFIED",list(report),flush=True)