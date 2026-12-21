"""Author, reopen and CPU render two bounded native fixture shots."""
import json
import math
from pathlib import Path
import sys
import time

import bpy
from bpy_extras.anim_utils import action_get_channelbag_for_slot
from mathutils import Vector

SPECS={"strike":(24000,1001,28),"gauge":(30000,1001,16)}


def mat(name, color, metal, rough, grain=0):
    m=bpy.data.materials.new(name)
    m.diffuse_color=(*color,1)
    m.use_nodes=True
    n=m.node_tree.nodes
    link=m.node_tree.links.new
    b=n.get("Principled BSDF")
    for label,val in (("Base Color",(*color,1)),("Metallic",metal),("Roughness",rough)):
        b.inputs[label].default_value=val
    if grain:
        tc=n.new("ShaderNodeTexCoord")
        noise=n.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value=grain
        noise.inputs["Detail"].default_value=3
        link(tc.outputs["Object"],noise.inputs["Vector"])
        bump=n.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value=.18
        bump.inputs["Distance"].default_value=.002 if grain<30 else .0008
        link(noise.outputs["Fac"],bump.inputs["Height"])
        link(bump.outputs["Normal"],b.inputs["Normal"])
        rem=n.new("ShaderNodeMapRange")
        rem.inputs["To Min"].default_value=max(rough-.14,0)
        rem.inputs["To Max"].default_value=min(rough+.14,1)
        link(noise.outputs["Fac"],rem.inputs["Value"])
        link(rem.outputs[0],b.inputs["Roughness"])
    return m


def finish(o,name,m,bevel=0,smooth=False):
    o.name=name; o.data.materials.append(m)
    if bevel:
        mod=o.modifiers.new("Tool-radius corners","BEVEL")
        mod.width,mod.segments=bevel,3
    if smooth:
        for p in o.data.polygons:
            p.use_smooth=len(p.vertices)==4
        o.modifiers.new("Face-weighted normals","WEIGHTED_NORMAL")
    return o


def block(name,xyz,dims,m,bevel=0):
    bpy.ops.mesh.primitive_cube_add(size=1,location=xyz)
    o=bpy.context.object
    o.dimensions=dims
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    return finish(o,name,m,bevel)


def cylinder(name,xyz,r,h,m,bevel=.008):
    bpy.ops.mesh.primitive_cylinder_add(vertices=64,radius=r,depth=h,location=xyz)
    return finish(bpy.context.object,name,m,bevel,True)


def aim(o,p):
    o.rotation_euler=(Vector(p)-o.location).to_track_quat("-Z","Y").to_euler()


def key_linear(o):
    a=o.animation_data
    for c in action_get_channelbag_for_slot(a.action,a.action_slot).fcurves:
        for k in c.keyframe_points:
            k.interpolation="LINEAR"


def framing(s):
    with_camera=bpy.data.cameras.new("Locked 55mm Lens")
    cam=bpy.data.objects.new("Hero dolly",with_camera)
    s.collection.objects.link(cam)
    s.camera=cam
    with_camera.lens=55
    for f,xyz,tgt in ((1,(.30,-2.6,1.48),(.25,0,.02)),
                      (s.frame_end,(.50,-2.7,1.45),(.34,.01,.02))):
        cam.location=xyz; aim(cam,tgt)
        cam.keyframe_insert(data_path="location",frame=f)
        cam.keyframe_insert(data_path="rotation_euler",frame=f)
    key_linear(cam)
    colors=[((-.9,-.6,2.0),490,1.45,(1.,.80,.64),"Softbox"),
            ((1.0,.55,1.7),560,1.08,(.55,.69,1.),"Blue rim"),
            ((.25,-1.5,1.6),72,1.5,(.85,.90,1.),"Fill")]
    for loc,watts,size,tint,name in colors:
        l=bpy.data.lights.new(name,"AREA")
        o=bpy.data.objects.new(name,l); s.collection.objects.link(o)
        o.location=loc; aim(o,(.18,0,0)); l.energy=watts; l.size=size; l.color=tint


def configure(job):
    numerator,denominator,count=SPECS[job]
    s=bpy.context.scene
    s.render.fps=numerator//1000
    s.render.fps_base=denominator/1000
    s.frame_start=1; s.frame_end=count
    s.unit_settings.system="METRIC"
    s.render.engine="CYCLES"
    s.cycles.device="CPU"
    s.cycles.samples=10
    s.cycles.use_denoising=True
    s.cycles.use_adaptive_sampling=False
    s.cycles.seed=71
    s.cycles.use_animated_seed=False
    s.render.threads_mode="FIXED"; s.render.threads=2
    r=s.render
    r.resolution_x,r.resolution_y,r.resolution_percentage=384,216,100
    r.image_settings.file_format="PNG"
    r.image_settings.color_mode="RGB"
    r.use_sequencer=False; r.use_compositing=False
    s.view_settings.view_transform="AgX"
    s.world=bpy.data.worlds.new("Dim workshop")
    s.world.use_nodes=True
    s.world.node_tree.nodes["Background"].inputs["Color"].default_value=(.13,.15,.19,1)
    s.world.node_tree.nodes["Background"].inputs["Strength"].default_value=.23
    return s


def gauge_position(t):
    # Dynamically plausible ideal spring response used only as a separate authored transfer case.
    return .29*math.exp(-4.2*t)*(math.cos(20*t)+.21*math.sin(20*t))


def build(job, root, out):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=configure(job)
    bronze=mat("Turned bronze",(.55,.25,.07),.88,.34,84)
    steel=mat("Bead-blasted steel",(.18,.21,.24),.74,.34,120)
    blue=mat("Glazed petrol ceramic",(.019,.20,.25),.05,.25,95)
    rubber=mat("Carbon elastomer",(.022,.025,.029),0,.65,45)
    deck=mat("Soapstone bench",(.065,.080,.079),.06,.51,24)
    white=mat("Off-white calibrated inlay",(.49,.56,.55),.11,.46)
    floor=mat("Charcoal studio",(.027,.029,.031),0,.74)
    block("Studio floor",(0,0,-.17),(200,200,.10),floor)
    block("Lapped bench slab",(.20,0,-.06),(2.65,1.38,.12),deck,.028)
    framing(s)
    count=SPECS[job][2]
    if job=="strike":
        tr=json.loads((root/"rapier-impact-nosleep.json").read_text())
        if not all(tr["tests"].values()):
            raise ValueError("unverified physical transfer")
        names=("Brass striker","Ceramic slider")
        for i,name in enumerate(names):
            radius,height=tr["radii"][i],tr["heights"][i]
            o=cylinder(name,(0,0,height),radius,height*2,bronze if i==0 else blue,.009)
            ring=cylinder(name+" | inset",(0,0,height-.002),radius*.82,.010,steel if i==0 else rubber,.003)
            ring.parent=o
            for j in range(6):
                a=math.tau*j/6
                bolt=cylinder(name+" | pin",(radius*.60*math.cos(a),radius*.60*math.sin(a),height+.004),
                              .010,.005,rubber if i==0 else bronze,.002)
                bolt.parent=o
            for row in tr["trace"]["rows"]:
                o.location=row["blender_xyz"][i]
                f=1+row["tick"]*SPECS[job][0]/(SPECS[job][1]*tr["hz"])
                o.keyframe_insert(data_path="location",frame=f)
            key_linear(o)
        for j in range(21):
            x=(j-8)*.10
            block(f"Datum {j:02}",(x,-.29,.001),(.006,.035 if j%5 else .066,.002),white,.0004)
        for y in (-.43,.43):
            block("Steel guide / outside travel",(.25,y,.014),(2.32,.035,.028),steel,.006)
        s.timeline_markers.new("Rapier impact @ tick 32",frame=1+round(tr["trace"]["hit"]*24/120))
        s["Motion provenance"]="Rapier 120 Hz; presentation frames at 24000/1001"
    else:
        cylinder("Gauge flange",(.33,0,.044),.31,.088,bronze,.010)
        cylinder("Porcelain scale",(.33,0,.092),.256,.012,blue,.004)
        for j in range(25):
            a=math.tau*j/25
            z=block("Gauge graduation",(.33+.227*math.cos(a),.227*math.sin(a),.100),
                    (.03,.007,.003),white,.001)
            z.rotation_euler.z=a
        needle=block("Gauge needle",(0.14,0,0),(.28,.013,.012),white,.003)
        pivot=cylinder("Spring-loaded pointer",(.33,0,.114),.042,.024,bronze,.006)
        needle.parent=pivot
        fps=SPECS[job][0]/SPECS[job][1]
        for i in range((count+1)*6):
            f=1+i/6
            pivot.rotation_euler.z=-.5+gauge_position(i/(6*fps))
            pivot.keyframe_insert(data_path="rotation_euler",frame=f)
        key_linear(pivot)
        s["Motion provenance"]="Analytic damped spring response; separate timing transfer fixture"
    s.frame_set(1)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"Editable.blend"),compress=True)


def render(job, root, out):
    s=bpy.context.scene
    numerator,denominator,count=SPECS[job]
    assert abs(s.render.fps/s.render.fps_base-numerator/denominator)<2e-6
    assert (s.frame_start,s.frame_end,s.cycles.device,s.render.threads)==(1,count,"CPU",2)
    (out/"frames").mkdir()
    states=[]
    errors=[]
    times=[]
    src=None
    if job=="strike":
        data=json.loads((root/"rapier-impact-nosleep.json").read_text())
        src=data["trace"]["rows"]
        targets=[bpy.data.objects[n] for n in ("Brass striker","Ceramic slider")]
    else:
        pivot=bpy.data.objects["Spring-loaded pointer"]
    for f in range(count):
        s.frame_set(f+1)
        t=f*denominator/numerator
        if job=="strike":
            i=math.floor(t*data["hz"])
            a=t*data["hz"]-i
            measured=[list(o.matrix_world.translation) for o in targets]
            ref=[[x+a*(y-x) for x,y in zip(p,q)]
                 for p,q in zip(src[i]["blender_xyz"],src[i+1]["blender_xyz"])]
            errors.append(max(math.dist(p,q) for p,q in zip(measured,ref)))
        else:
            measured=pivot.rotation_euler.z
            errors.append(abs(measured-(-.5+gauge_position(t))))
        states.append({"frame":f,"t_s":t,"evaluated":measured})
        s.render.filepath=str(out/"frames"/f"frame-{f:04}.png")
        now=time.perf_counter()
        bpy.ops.render.render(write_still=True)
        times.append(time.perf_counter()-now)
    assert max(errors)<.0001
    # One full-resolution alternate evidence still, not included in delivery.
    if job=="strike":
        s.frame_set(11)
        cam=s.camera
        cam.animation_data_clear()
        cam.location=(.62,-1.52,2.0); aim(cam,(.22,0,.02))
        s.render.filepath=str(out/"alternate.png")
        bpy.ops.render.render(write_still=True)
    (out/"native.json").write_text(json.dumps(
        dict(fps=[numerator,denominator],frames=count,blender=bpy.app.version_string,engine="Cycles CPU",
             max_native_error=max(errors),error_unit="m" if src else "rad",native_states=states,
             render_seconds=times,render_total_s=sum(times)),indent=2)+"\n")


if __name__=="__main__":
    stage,job,root,out=sys.argv[sys.argv.index("--")+1:]
    args=(job,Path(root),Path(out))
    {"build":build,"render":render}[stage](*args)
