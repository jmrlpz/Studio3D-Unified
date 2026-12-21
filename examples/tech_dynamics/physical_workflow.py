"""Reproduce supplemental offline CPU engineering comparison on existing tools."""
from fractions import Fraction
import json
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))

from studio3d.base import blender,digest,invoke,root_dir,write
from studio3d.tech_delivery import audit_frames,cadence,encode_frames,manifest

HERE=Path(__file__).resolve().parent
SPECS={"strike":("24000/1001",28),"gauge":("30000/1001",16)}


def confirm_manual_exact(work, fps, count, clip):
    """Same explicit FFmpeg arguments without the guard; separately compare final files."""
    start=time.perf_counter()
    encode_frames(work/"frames",cadence(fps),count,clip)
    manual,guarded=digest(clip),digest(work/"guarded"/"verified.mp4")
    return {"fps":fps,"wall_s":time.perf_counter()-start,"manual_sha256":manual,
            "guarded_sha256":guarded,"mp4_bytes_identical":manual==guarded,
            "condition":"same explicit FFmpeg settings, no guard"}

def main(argv=None):
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",required=True,type=Path)
    p.add_argument("--rapier-project",required=True,type=Path)
    a=p.parse_args(argv)
    root=root_dir(a.out)
    root.mkdir(parents=True,exist_ok=False)
    trace=root/"rapier-impact-nosleep.json"
    log=invoke(["node",HERE/"impact_trace.mjs",trace,root_dir(a.rapier_project)],limit=60)
    (root/"rapier.log").write_text(log,encoding="utf-8")
    trans=root_dir(HERE/"render_physical_shots.py")
    b=[blender(),"--background","--factory-startup","--disable-autoexec","-noaudio","--threads","2"]
    text=["--python-exit-code","1","--python",trans,"--"]
    meta={}
    for job,(fps,count) in SPECS.items():
        work=root/job; work.mkdir()
        start=time.perf_counter()
        (work/"author.log").write_text(invoke(b+text+["build",job,root,work],limit=60),encoding="utf-8")
        saved=work/"Editable.blend"
        source_hash=digest(saved)
        author_s=time.perf_counter()-start
        start=time.perf_counter()
        (work/"render.log").write_text(invoke(b+[saved]+text+["render",job,root,work],limit=180),encoding="utf-8")
        render_s=time.perf_counter()-start
        assert digest(saved)==source_hash
        folders=work/"frames"
        want=cadence(fps)
        bound=manifest(folders,count)
        coarse=Fraction(round(want))
        start=time.perf_counter()
        baseline=work/"manual-rounded.mp4"
        encode_frames(folders,coarse,count,baseline)
        direct_s=time.perf_counter()-start
        start=time.perf_counter()
        direct=audit_frames(folders,want,count,bound["size"],baseline)
        late_s=time.perf_counter()-start
        write(work/"manual-rounded-postcheck.json",direct)
        start=time.perf_counter()
        # Actual reusable CLI plus a new output path, not direct internal glue call.
        publ=work/"guarded"
        receipt=invoke([sys.executable,"-B","-m","studio3d.tech_delivery","--frames",folders,
                        "--fps",fps,"--count",count,"--out",publ],limit=150)
        guarded_s=time.perf_counter()-start
        after=json.loads((publ/"report.json").read_text())
        (work/"guarded-cli.log").write_text(receipt,encoding="utf-8")
        assert not direct["passed"] and direct["tests"]["decoded_content"]
        assert all(not direct["tests"][k] for k in ("exact_duration","exact_stream_rate","exact_display_pts"))
        assert after["status"]=="pass" and after["audit"]["decoded_yuv420p_sha256"]==direct["decoded_yuv420p_sha256"]
        manual=confirm_manual_exact(work,fps,count,work/"manual-exact.mp4")
        write(work/"manual-exact-control.json",manual)
        assert manual["mp4_bytes_identical"]
        native=json.loads((work/"native.json").read_text())
        meta[job]={"source_blend_sha256":source_hash,"fps":fps,"frames":count,"pix_size":bound["size"],
            "condition_manual_fps_sent":str(coarse),"condition_manual_pass":direct["passed"],
            "condition_manual_decoded_content_correct":direct["tests"]["decoded_content"],
            "condition_guarded_pass":True,"decoded_frame_hashes_equal_between_conditions":True,
            "duration_error_manual_s":abs(direct["effective_duration_s"]-float(count/want)),
            "native_motion_error":native["max_native_error"],"native_motion_error_unit":native["error_unit"],
            "wall_s":{"native_author":author_s,"native_reopen_render":render_s,"native_render_ops":native["render_total_s"],
                      "manual_encode":direct_s,"manual_late_audit":late_s,"manual_exact":manual["wall_s"],
                      "guarded_cli":guarded_s},
            "ram_peak_mib":None,"vram_peak_mib":None,"operator_model_tokens":None}
        args=["ffmpeg","-hide_banner","-loglevel","error","-xerror","-nostdin","-threads","2","-filter_threads","2",
              "-framerate",fps,"-start_number","0","-i",folders/"frame-%04d.png","-vf"]
        # Labels and timings stay in the report; sheet pixels come only from native renders.
        ix=(0,6,11,count-1) if job=="strike" else (0,3,8,count-1)
        selected="+".join(f"eq(n\\,{i})" for i in ix)
        invoke([*args,f"select={selected},tile=2x2:padding=4:margin=4:color=black",
                "-frames:v","1","-threads","2","-n",work/"native-storyboard.png"],limit=45)
    write(root/"comparison.json",{"status":"pass","version":1,"note":
        "Same locked CPU images. Rounded delivery is a planted manual failure, not Blender or FFmpeg default.",
        "tools":{"ffmpeg":invoke(["ffmpeg","-version"],limit=10).splitlines()[0],
                 "ffprobe":invoke(["ffprobe","-version"],limit=10).splitlines()[0],
                 "node":invoke(["node","--version"],limit=10).strip(),
                 "blender":native["blender"],"rapier":json.loads(trace.read_text())["version"]},
        "subjects":meta})
    print(json.dumps(meta))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
