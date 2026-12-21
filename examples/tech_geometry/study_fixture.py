"""Original non-apple calibration fixture for axial engagement; no historical input."""
import json
import math
import sys
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector


def build(out):
    out.mkdir(parents=True,exist_ok=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.unit_settings.system="METRIC"
    scene.render.resolution_x,scene.render.resolution_y=432,324
    scene.render.resolution_percentage=100
    segments=12
    heights=(.003,.027,.050,.080,.112)
    radii=(.028,.028,.026,.025,.032)
    verts=[(r*math.cos(i*math.tau/segments),r*math.sin(i*math.tau/segments),z)
           for z,r in zip(heights,radii) for i in range(segments)]
    faces=[tuple(reversed(range(segments)))]
    for j in range(len(heights)-1):
        for i in range(segments):
            k=(i+1)%segments
            faces.append((j*segments+i,j*segments+k,(j+1)*segments+k,(j+1)*segments+i))
    faces.append(tuple(range(segments*(len(heights)-1),len(verts))))
    data=bpy.data.meshes.new("Machined locating peg");data.from_pydata(verts,[],faces);data.update()
    peg=bpy.data.objects.new("Locating peg",data);scene.collection.objects.link(peg)
    edit=peg.vertex_groups.new(name="Lower machining zone")
    edit.add(list(range(2*segments)),1.,"REPLACE")
    edit.add(list(range(2*segments,3*segments)),.25,"REPLACE")
    bpy.ops.mesh.primitive_cube_add(size=1,location=(0,0,-.04))
    block=bpy.context.object;block.name="Seat block";block.scale=(.13,.09,.08)
    for n,xyz,persp in [("Fit L",(-.33,-.36,.12),False),("Fit R",(.40,-.19,.15),True),
                        ("Witness",(.18,.41,.20),True)]:
        d=bpy.data.cameras.new(n);c=bpy.data.objects.new(n,d);scene.collection.objects.link(c);c.location=xyz
        c.rotation_euler=(Vector((0,0,.04))-c.location).to_track_quat("-Z","Y").to_euler()
        d.type="PERSP" if persp else "ORTHO";d.ortho_scale=.26;d.lens=47
    scene.camera=scene.objects["Witness"]
    bpy.context.view_layer.update()
    joins=[dict(id="peg center "+str(i),other=block.name,moving_role="insert",start_m=[x,y,.14],
                end_m=[x,y,-.10],engagement_m=[.002,.010])
           for i,(x,y) in enumerate(((.004,.002),(-.013,.005),(.012,-.009)))]
    def request(target):
        proposed=[Vector((x,y,target)) for x,y,z in verts[:segments]]
        def obs(n):
            ps=[world_to_camera_view(scene,scene.objects[n],p) for p in proposed]
            return [[p.x*432,(1-p.y)*324] for p in ps]
        return dict(schema="studio3d.local-landmarks.v1",source="peg.blend",object=peg.name,group=edit.name,
                    width=432,height=324,radius_m=.063,max_move_m=.023,tolerance_px=.6,
                    anchors=list(range(segments)),fit={n:obs(n) for n in ("Fit L","Fit R")},holdout={"Witness":obs("Witness")})
    good=request(-.006)
    bad=request(-.013)
    ambiguous=[dict(v) for v in joins]
    ambiguous[0].update(start_m=[.15,.002,.14],end_m=[.15,.002,-.10])
    for name,spec in (("safe.json",good|dict(joins=joins)),("unguarded.json",bad),
                      ("overembedded.json",bad|dict(joins=joins)),("miss.json",good|dict(joins=ambiguous))):
        (out/name).write_text(json.dumps(spec,indent=2)+"\n",encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"peg.blend"),compress=True)


def native_check(scene_path):
    bpy.ops.wm.open_mainfile(filepath=str(scene_path),load_ui=False,use_scripts=False)
    scene=bpy.context.scene
    peg=scene.objects["Locating peg"].evaluated_get(bpy.context.evaluated_depsgraph_get())
    block=scene.objects["Seat block"]
    z0=min((peg.matrix_world@v.co).z for v in peg.data.vertices)
    z1=max((block.matrix_world@v.co).z for v in block.data.vertices)
    print("INDEPENDENT AXIAL ENGAGEMENT MM:",round((z1-z0)*1000,5))


if __name__=="__main__":
    action,arg=sys.argv[sys.argv.index("--")+1:]
    if action=="fixture": build(Path(arg).resolve())
    elif action=="check": native_check(Path(arg).resolve())
    else: raise ValueError("Use fixture NEW or check NATIVE.blend")
