"""Generate a small, original, trusted editable calibration rig; optional real CPU renders."""
import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

def fixture(out):
    out.mkdir(parents=True,exist_ok=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    size = 13
    vert=[]; faces=[]
    # A curved stamped panel and a second, nearly touching shell. Surface distances,
    # not world distance, must determine which shell moves.
    for shell in range(2):
        for j in range(size):
            for i in range(size):
                x,z=(i-6)*.1,(j-6)*.1
                y=.16*x*x + .10*z*z + shell*.045
                vert.append((x,y,z))
        start=shell*size*size
        for j in range(size-1):
            for i in range(size-1):
                k=start+j*size+i
                faces.append((k,k+1,k+size+1,k+size))
    m=bpy.data.meshes.new("Quad shells"); m.from_pydata(vert,[],faces); m.update()
    obj=bpy.data.objects.new("Curved panel",m); sc.collection.objects.link(obj)
    obj.scale=(1.18,.93,.81); obj.rotation_euler=(.11,.16,-.09); obj.location=(.18,.22,.12)
    grp=obj.vertex_groups.new(name="Repair zone")
    for shell in range(2):
        for j in range(1,size-1):
            for i in range(1,size-1):
                grp.add([shell*size*size + j*size+i], min(1,min(i,j,12-i,12-j)/2),"REPLACE")
    mat=bpy.data.materials.new("Matte clay"); mat.diffuse_color=(.46,.22,.08,1)
    mat.use_nodes=True
    principled=mat.node_tree.nodes.get("Principled BSDF")
    principled.inputs["Base Color"].default_value=(.35,.14,.05,1)
    principled.inputs["Roughness"].default_value=.74
    m.materials.append(mat)
    for poly in m.polygons: poly.use_smooth=True
    target=Vector(obj.location)
    for name,offset,persp in [("Registration L",(-1.4,-2.6,.7),True),("Registration R",(1.5,-2.1,.45),False),
                              ("Witness",(.55,-2.8,1.25),True)]:
        d=bpy.data.cameras.new(name); c=bpy.data.objects.new(name,d); sc.collection.objects.link(c)
        c.location=target+Vector(offset); c.rotation_euler=(target-c.location).to_track_quat("-Z","Y").to_euler()
        d.type="PERSP" if persp else "ORTHO"; d.lens=47; d.ortho_scale=2.05; d.shift_x=.035; d.shift_y=-.013
    sc.camera=sc.objects["Witness"]
    sc.render.resolution_x=256; sc.render.resolution_y=192; sc.render.resolution_percentage=100
    sc.render.engine="CYCLES"; sc.cycles.device="CPU"; sc.cycles.samples=8; sc.cycles.seed=6
    sc.render.threads_mode="FIXED"; sc.render.threads=2; sc.cycles.use_denoising=False
    sc.world=bpy.data.worlds.new("Quiet room"); sc.world.use_nodes=True
    sc.world.node_tree.nodes.get("Background").inputs[0].default_value=(.15,.16,.17,1)
    ld=bpy.data.lights.new("Rake","AREA"); lo=bpy.data.objects.new("Rake",ld); sc.collection.objects.link(lo)
    lo.location=(-1.4,-.9,1.6); lo.rotation_euler=(target-lo.location).to_track_quat("-Z","Y").to_euler()
    ld.energy=70; ld.shape="DISK"; ld.size=.85
    bpy.context.view_layer.update()
    ids=[5*size+5,7*size+8]
    correction=[Vector((-.018,-.072,.010)),Vector((.011,-.057,-.014))]
    targets=[obj.matrix_world @ m.vertices[i].co + d for i,d in zip(ids,correction)]
    def obs(name):
        points=[world_to_camera_view(sc,sc.objects[name],p) for p in targets]
        return [[p.x*256,(1-p.y)*192] for p in points]
    req=dict(schema="studio3d.local-landmarks.v1",source="panel.blend",object=obj.name,group=grp.name,
             width=256,height=192,radius_m=.49,max_move_m=.10,tolerance_px=.6,anchors=ids,
             fit={n:obs(n) for n in ("Registration L","Registration R")},holdout={"Witness":obs("Witness")})
    (out/"request.json").write_text(json.dumps(req,indent=2),encoding="utf8")
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"panel.blend"),compress=True)

def capture(source, dest):
    bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False,use_scripts=False)
    sc=bpy.context.scene
    sc.render.filepath=str(dest)
    bpy.ops.render.render(write_still=True)

def check(source,candidate,request):
    # Independent native fixture check: no adapter projections or field code imported.
    sc_open=lambda f:bpy.ops.wm.open_mainfile(filepath=str(f),load_ui=False,use_scripts=False)
    sc_open(source)
    original=[v.co.copy() for v in bpy.context.scene.objects["Curved panel"].data.vertices]
    sc_open(candidate)
    sc=bpy.context.scene; obj=sc.objects["Curved panel"]; key=obj.data.shape_keys.key_blocks["Studio3D local landmarks"]
    assert len(key.data)==338 and all(original[i]==key.data[i].co for i in range(169,338)), "Nearby second shell drift"
    s=json.loads(request.read_text()); witnesses={}
    for camera,uvs in s["holdout"].items():
        residual=[]
        for i,uv in zip(s["anchors"],uvs):
            pt=world_to_camera_view(sc,sc.objects[camera],obj.matrix_world @ key.data[i].co)
            residual.append(((pt.x*s["width"]-uv[0])**2+((1-pt.y)*s["height"]-uv[1])**2)**.5)
        assert max(residual)<s["tolerance_px"], "Native witness misses target"
        witnesses[camera]=residual
    print("INDEPENDENT_CHECK "+json.dumps(dict(unchanged_second_shell=169,holdout_px=witnesses)))

def enrich(source,dest):
    # Optional integration drill: an unrelated animated prop, its collection and
    # node material deliberately coexist with the editable target in one file.
    bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False,use_scripts=False)
    sc=bpy.context.scene
    collection=bpy.data.collections.new("Unrelated animation"); sc.collection.children.link(collection)
    mesh=bpy.data.meshes.new("Flag plane"); mesh.from_pydata([(0,0,0),(.2,0,0),(0,0,.3)],[],[(0,1,2)])
    prop=bpy.data.objects.new("Independent flag",mesh); collection.objects.link(prop)
    mat=bpy.data.materials.new("Indigo flag"); mat.use_nodes=True
    mat.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value=(.06,.15,.7,1)
    prop.data.materials.append(mat)
    for frame,at in [(1,(3,2,1)),(12,(3,2,1.5))]:
        prop.location=at; prop.keyframe_insert(data_path="location",frame=frame)
    sc.frame_set(1); sc["fixture control"]="unrelated scene content"
    bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=True,copy=True)

def preserved(source,candidate):
    def signature(f):
        bpy.ops.wm.open_mainfile(filepath=str(f),load_ui=False,use_scripts=False)
        sc=bpy.context.scene; obj=sc.objects["Independent flag"]; mat=obj.data.materials[0]
        animated=[]
        for frame in (1,6,12):
            sc.frame_set(frame)
            animated.append(tuple(obj.matrix_world.translation))
        return (sc["fixture control"],tuple(sorted(sc.objects.keys())),tuple(obj.users_collection[0].objects.keys()),
                obj.animation_data.action.name,mat.name,tuple(mat.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value),
                tuple(animated),tuple(sc.camera.matrix_world.translation))
    a,b=signature(source),signature(candidate)
    assert a==b and a[-2][0]!=a[-2][-1], "Unrelated collection/action/material/camera changed"
    print("PRESERVED unrelated named collection, mesh, material node color, action and evaluated frames 1/6/12, witness camera")

if __name__=="__main__":
    args=sys.argv[sys.argv.index("--")+1:]
    if len(args)==2 and args[0]=="fixture": fixture(Path(args[1]).resolve())
    elif len(args)==3 and args[0]=="capture": capture(Path(args[1]).resolve(),Path(args[2]).resolve())
    elif len(args)==3 and args[0]=="enrich": enrich(*(Path(p).resolve() for p in args[1:]))
    elif len(args)==3 and args[0]=="preserved": preserved(*(Path(p).resolve() for p in args[1:]))
    elif len(args)==4 and args[0]=="check": check(*(Path(p).resolve() for p in args[1:]))
    else: raise ValueError("Use fixture NEW; capture NATIVE.blend OUTPUT.png; or check SOURCE CANDIDATE REQUEST")
