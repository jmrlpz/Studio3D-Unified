"""Guarded image-sequence delivery: exact CFR, decoded PTS and lossless content proof."""
from __future__ import annotations

import argparse
from fractions import Fraction
import json
from pathlib import Path
import re
import struct
import time

from .base import Exhausted, Missing, Quality, digest, invoke, parse, root_dir, write

NAME = re.compile(r"frame-[0-9]{4}\.png\Z",re.ASCII)
FORMAT = "studio3d.frame-delivery/v1"


def cadence(value):
    if not isinstance(value,str) or not re.fullmatch(r"[1-9][0-9]{0,4}(?:/[1-9][0-9]{0,4})?",value):
        raise ValueError("fps must be an integer or integer fraction")
    rate=Fraction(value)
    if not 1 <= rate <= 120 or rate.numerator>60000 or rate.denominator>1001:
        raise ValueError("unsupported frame rate")
    return rate


def manifest(frames, count):
    path=root_dir(frames)
    if type(count) is not int or not 3<=count<=240 or not path.is_dir():
        raise ValueError("expected a directory and explicit 3..240 frame count")
    expected=[f"frame-{i:04}.png" for i in range(count)]
    entries=sorted(p.name for p in path.iterdir() if NAME.fullmatch(p.name))
    if entries!=expected:
        raise ValueError("missing, extra, or nonzero-index numbered PNGs (virtual endpoint belongs outside sequence)")
    result=[]
    shape=None
    for n in expected:
        f=root_dir(path/n)
        if not f.is_file() or not 33<=f.stat().st_size<=16*1024*1024:
            raise ValueError("invalid frame file "+n)
        with f.open("rb") as fp:
            header=fp.read(29)
        if header[:16]!=b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR":
            raise ValueError("not a PNG frame "+n)
        wh=struct.unpack(">II",header[16:24])
        if not 2<=wh[0]<=1920 or not 2<=wh[1]<=1080 or any(x%2 for x in wh) or (
                shape is not None and shape!=(wh,header[24:29])):
            raise ValueError("PNG frames must have same format and even dimensions up to 1920x1080")
        shape=(wh,header[24:29])
        result.append({"name":n,"sha256":digest(f)})
    return {"size":list(shape[0]),"frames":result}


def _input(folder,rate):
    return ["-framerate",str(rate),"-start_number","0","-i",folder/"frame-%04d.png"]


def _ff(command, *, limit=90):
    return invoke(["ffmpeg","-hide_banner","-loglevel","error","-xerror","-nostdin",
                   "-filter_threads","2","-threads","2",*command],limit=limit)


def _hashes(inputs,count):
    txt=_ff([*inputs,"-an","-map","0:v:0","-vf","format=yuv420p","-frames:v",count,
             "-threads","2","-f","framehash","-hash","sha256","-"])
    return [line.rsplit(",",1)[-1].strip() for line in txt.splitlines()
            if line.strip() and not line.startswith("#")]


def encode_frames(folder, rate, count, dest):
    """CPU encode only. Caller is responsible for validation and promotion."""
    _ff([*_input(folder,rate),"-an","-map","0:v:0","-frames:v",count,
         "-pix_fmt","yuv420p","-c:v","libx264","-crf","0","-preset","veryfast","-threads","2",
         "-video_track_timescale",rate.numerator,"-map_metadata","-1","-movflags","+faststart","-n",dest])


def audit_frames(folder, rate, count, size, clip):
    fields=("stream=codec_name,codec_type,width,height,pix_fmt,avg_frame_rate,r_frame_rate,"
            "time_base,start_pts,duration_ts:frame=best_effort_timestamp,duration")
    p=parse(invoke(["ffprobe","-v","error","-show_frames","-show_streams","-show_entries",fields,
                    "-of","json",clip],limit=45))
    ss=p.get("streams",[])
    s=ss[0] if len(ss)==1 else {}
    frames=p.get("frames",[])
    stamped=[int(f["best_effort_timestamp"]) for f in frames if "best_effort_timestamp" in f]
    tb=Fraction(s.get("time_base","0"))
    expected=[Fraction(i,1)/rate for i in range(count)]
    actual=[i*tb for i in stamped]
    original=_hashes(_input(folder,rate),count)
    decoded=_hashes(["-i",clip],count+1)
    tests={
        "exact_display_pts":actual==expected,
        "exact_stream_rate":Fraction(s.get("avg_frame_rate","0/1"))==rate,
        "exact_duration":int(s.get("duration_ts",-1))*tb==count/rate,
        "codec_and_size":s.get("codec_name")=="h264" and s.get("codec_type")=="video" and
            s.get("pix_fmt")=="yuv420p" and [s.get("width"),s.get("height")]==size,
        "decoded_content":len(original)==count and decoded==original,
    }
    return {"passed":all(tests.values()),"tests":tests,"frame_count":len(frames),"time_base":str(tb),
            "avg_frame_rate":s.get("avg_frame_rate"),"effective_duration_s":float(int(s.get("duration_ts",0))*tb),
            "pts_ticks":stamped,"source_yuv420p_sha256":original,"decoded_yuv420p_sha256":decoded}


def run(frames: Path, out: Path, *, rate: str, count: int):
    t=time.perf_counter()
    hz=cadence(rate)
    frames=root_dir(frames)
    out=root_dir(out)
    out.mkdir(parents=True,exist_ok=False)
    r={"format":FORMAT,"status":"fail","requested_fps":str(hz),"requested_frames":count,"wall_s":{}}
    a=t
    try:
        first=manifest(frames,count)
        r["manifest"]=first
        r["wall_s"]["preflight"]=time.perf_counter()-a
        p=out/"unverified.mp4"
        a=time.perf_counter()
        encode_frames(frames,hz,count,p)
        r["wall_s"]["encode"]=time.perf_counter()-a
        a=time.perf_counter()
        r["audit"]=audit_frames(frames,hz,count,first["size"],p)
        r["inputs_unchanged"]=manifest(frames,count)==first
        r["wall_s"]["decode_audit"]=time.perf_counter()-a
        if not r["audit"]["passed"] or not r["inputs_unchanged"]:
            raise Quality("decoded audit failed or inputs changed")
        final=out/"verified.mp4"
        p.replace(final)
        r["clip_sha256"]=digest(final)
        r["status"]="pass"
    except (ValueError, OSError, Missing, Exhausted, Quality, RuntimeError) as e:
        r["error"]=str(e)[-1200:]
        raise
    finally:
        r["wall_s"]["total"]=time.perf_counter()-t
        write(out/"report.json",r)
    return r


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--frames",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--fps",required=True,help="exact rational, e.g. 24000/1001")
    p.add_argument("--count",type=int,required=True)
    a=p.parse_args(argv)
    try:
        r=run(a.frames,a.out,rate=a.fps,count=a.count)
    except (Quality,ValueError,OSError,Missing,Exhausted,RuntimeError) as e:
        code=next(c for cls,c in ((Quality,1),(ValueError,2),(OSError,2),(Missing,3),(Exhausted,4),
                                  (RuntimeError,5)) if isinstance(e,cls))
        p.exit(code,str(e)+"\n")
    print(json.dumps({"status":r["status"],"frames":r["requested_frames"],
                      "report":str(a.out/"report.json")}))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
