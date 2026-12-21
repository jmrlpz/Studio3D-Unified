"""Create new authored fixtures and independently audit them in background Blender.

Run as ordinary Python. Historical contents are opened without scripts or render/write.
"""
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from studio3d.base import blender, digest, invoke, root_dir, write


def normalized(p):
    return [x/math.hypot(*p) for x in p]


def positions(tick):
    a=math.tau*(tick%192)/192
    # Independent analytic scanner path, including a 2nd harmonic on azimuth/object motion.
    p=[.58*math.cos(a), .24*math.sin(2*a), 1.3+.22*math.sin(a)]
    v=[p[0]+3.5+.4*math.cos(2*a), p[1]-4+.3*math.sin(a), p[2]+1.05]
    return p,v


def oracle(tick):
    p,v = positions(tick)
    forward=normalized([x-y for x,y in zip(p,v)])
    z=forward[2]
    up=normalized([-z*forward[0],-z*forward[1],1-z*z])
    return dict(tick=tick,camera="Scanner survey",actor_m=p,camera_m=v,forward=forward,up=up,lens_mm=41.)


def make_contract():
    return dict(format="studio3d.timeline-audit/v1",fps=[24,1],frame_start=1,clock_hz=96,period_ticks=192,
                actor="Scanner carriage", samples=[oracle(i) for i in (0,33,65,95,96,97,134,171,191,192)],
                limits=dict(position_m=.008,orientation_deg=.15,lens_mm=.01))


def build(directory):
    import bpy
    from bpy_extras.anim_utils import action_get_channelbag_for_slot
    from studio3d.tech_dynamics import Cycle, apply_track, validate

    s=bpy.context.scene
    s.render.fps=24; s.frame_start=1; s.frame_end=48
    # The fit sees 16 integral-frame training keys; the audit oracle also uses off-grid ticks.
    rows=[]
    for tick in range(0,192,12):
        p,v=positions(tick)
        rows.append(dict(tick=tick,platform_m=p,camera_m=v))
    c=dict(format="studio3d.kinematic-loop/v1",tick_hz=96,fps=24,period_ticks=192,keys=rows,
           holdout=[dict(tick=r["tick"],platform_m=r["actor_m"],camera_m=r["camera_m"])
                    for r in make_contract()["samples"] if 0<r["tick"]<192 and r["tick"]%12],
           holdout_tolerance_m=.008,events=[])
    validate(c)
    controls=dict(format="studio3d.cubic-tracks/v1",length_unit="m",space="world",up_axis="Z",
                  component_order=["platform_x","platform_y","platform_z","camera_x","camera_y","camera_z"],
                  tick_hz=96,fps=24,period_ticks=192,segments=Cycle(rows,192).controls())
    p=s.objects["Cube"]
    p.name="Scanner carriage"
    p.scale=(.28,.15,.12)
    cam=s.camera
    cam.name="Scanner survey"
    cam.data.lens=41
    apply_track(p,controls,relative=False)
    apply_track(cam,controls,"camera_m",relative=False)
    con=cam.constraints.new(type="TRACK_TO")
    con.target,con.track_axis,con.up_axis=p,"TRACK_NEGATIVE_Z","UP_Y"
    cam2=cam.copy()
    cam2.data=cam.data.copy()
    cam2.name="Service camera"
    s.collection.objects.link(cam2)
    s.render.use_sequencer=False
    s.render.use_compositing=False
    # Four fresh native files with one purposeful change each, no historical dependencies.
    bpy.context.preferences.filepaths.save_version=0
    def save(name):
        s.frame_set(1)
        bpy.ops.wm.save_as_mainfile(filepath=str(directory/(name+".blend")),compress=True)
    save("correct")
    s.render.fps_base=1.001
    save("retimed")
    s.render.fps_base=1
    start=s.timeline_markers.new("survey",frame=1)
    start.camera=cam
    wrong=s.timeline_markers.new("unapproved cut",frame=25)
    wrong.camera=cam2
    save("switched")
    s.timeline_markers.remove(wrong)
    s.timeline_markers.remove(start)
    s.camera=cam
    for frame,lens in ((1,41.),(17,41.),(25,45.),(33,41.),(49,41.)):
        cam.data.lens=lens
        cam.data.keyframe_insert(data_path="lens", frame=frame)
    animation=cam.data.animation_data
    for curve in action_get_channelbag_for_slot(animation.action,animation.action_slot).fcurves:
        for key in curve.keyframe_points:
            key.interpolation="LINEAR"
    save("lens-drift")


def probe(directory, name):
    import bpy
    from examples.tech_dynamics.audit_timeline import readback

    ctl=json.loads((directory/"timeline-contract.json").read_text())
    s=bpy.context.scene
    state=(s.frame_current,s.frame_subframe,s.camera)
    res=dict(sha256=digest(directory/(name+".blend")),blender=bpy.app.version_string,
             hero_only=readback(s,ctl,hero_only=True), timeline=readback(s,ctl))
    assert state==(s.frame_current,s.frame_subframe,s.camera)
    write(directory/(name+".json"),res)


def history(scene_info, output):
    import bpy
    s=bpy.context.scene
    ed=s.sequence_editor
    act_names=[o.name for o in s.objects if o.animation_data is not None]
    pose_names=[(o.name,float(o.data.lens)) for o in s.objects if o.type=="CAMERA"]
    # This is inventory only: no frame stepping or motion conclusion, and no custom script execution.
    details=dict(blender=bpy.app.version_string, sha256=digest(scene_info), scene_count=len(bpy.data.scenes),
                 stored_frame=s.frame_current, active_camera=s.camera.name if s.camera else None,
                 fps=s.render.fps, fps_base=s.render.fps_base, named_cameras=pose_names,
                 object_animation_data=act_names, actions=len(bpy.data.actions),
                 camera_markers=sum(1 for m in s.timeline_markers if m.camera),
                 sequence_enabled=s.render.use_sequencer, sequence_strip_count=len(ed.strips_all) if ed else 0,
                 compositor_tree=bool(getattr(s,"compositing_node_group",None)),
                 linked_libraries=len(bpy.data.libraries))
    write(output,details)


def dispatch(args):
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--historical-controller",type=Path)
    opts=p.parse_args(args)
    out=root_dir(opts.out)
    out.mkdir(parents=True,exist_ok=False)
    write(out/"timeline-contract.json",make_contract())
    exe=blender()
    root=[exe,"--background","--factory-startup","--disable-autoexec","-noaudio","--threads","2"]
    script=["--python-exit-code","1","--python",Path(__file__).resolve(),"--"]
    invoke(root+script+["build",out],limit=60)
    basenames=("correct","retimed","switched","lens-drift")
    for n in basenames:
        f=out/(n+".blend")
        invoke(root+[f]+script+["probe",out,n],limit=60)
    res={n:json.loads((out/(n+".json")).read_text()) for n in basenames}
    found={n:sorted({e for row in r["timeline"]["samples"] for e in row["failures"]})
           for n,r in res.items()}
    ok=(all(x["hero_only"]["passed"] for x in res.values()) and res["correct"]["timeline"]["passed"]
        and all(not res[n]["timeline"]["passed"] for n in basenames[1:])
        and found==dict(correct=[],retimed=[],switched=["camera_identity"],**{"lens-drift":["camera_lens"]})
        and not res["retimed"]["timeline"]["checks"]["rate"])
    summaries = {n:dict(hero=res[n]["hero_only"]["passed"], full=res[n]["timeline"]["passed"],
                        checks=res[n]["timeline"]["checks"], causes=found[n]) for n in basenames}
    report=dict(status="pass" if ok else "fail", contract_sha256=digest(out/"timeline-contract.json"),
                candidates=summaries)
    if opts.historical_controller:
        ctrl=root_dir(opts.historical_controller)
        key_file=ctrl/"OPERATOR-KEY.json"
        key=json.loads(key_file.read_text(encoding="utf-8-sig"))
        desired={
          "View-2c933c":("paired-assisted-measured.json","reopened-evidence.json","final-wall.json"),
          "View-56a271":("paired-native-measured.json","scene-evidence.json","final-beauty-matched-alternate.run.json"),
          "View-220393":("legacy-C-measured.json","reopening.json","times.jsonl"),
        }
        if set(key)!=set(desired):
            raise ValueError("unexpected historical controller key")
        receipts={}
        for tag,(measurement,reopen,timing) in desired.items():
            seal=root_dir(key[tag])
            original=json.loads(seal.read_text(encoding="utf-8-sig"))
            folder=root_dir(original["path"])
            sealed={}
            for k in ("scene.blend","matched.png","alternate.png","beauty.png",reopen,timing):
                f=root_dir(folder/k)
                h=digest(f)
                if h != original["sha256"][k]:
                    raise ValueError("changed original receipt "+tag+" "+k)
                sealed[k]=h
            scene=(folder/"scene.blend")
            measured=ctrl/"technical"/measurement
            m=json.loads(measured.read_text(encoding="utf-8-sig"))
            if m["scene_sha256"]!=sealed["scene.blend"]:
                raise ValueError("native measurement doesn't match sealed scene")
            native=out/(tag+"-historical-state.json")
            invoke(root+[scene]+script+["history",scene,native],limit=60)
            receipts[tag]=dict(seal_sha256=digest(seal), verified_sealed_files=sealed,
                independent_measurement_file="technical/"+measurement, measurement_sha256=digest(measured),
                native_inventory_sha256=digest(native), original_unchanged=digest(scene)==sealed["scene.blend"])
            if not receipts[tag]["original_unchanged"]:
                raise RuntimeError("historical source changed")
        write(out/"historical-receipts.json",dict(controller_key_sha256=digest(key_file),by_view=receipts))
    write(out/"summary.json",report)
    print(json.dumps(report))
    return 0 if ok else 1


if __name__=="__main__":
    if "--" in sys.argv and "bpy" in sys.modules:
        action,*args=sys.argv[sys.argv.index("--")+1:]
        if action=="build":
            build(Path(args[0]))
        elif action=="probe":
            probe(Path(args[0]),args[1])
        elif action=="history":
            history(*map(Path,args))
        else:
            raise ValueError("unhandled study stage")
    else:
        raise SystemExit(dispatch(sys.argv[1:]))
