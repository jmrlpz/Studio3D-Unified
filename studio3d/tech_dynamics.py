"""Calibrate and replay periodic, kinematic platform and tracked camera motion.

Stdlib only for the operator. Blender is invoked solely with --native.
"""
from __future__ import annotations

import argparse
from bisect import bisect_right
import hashlib
import json
import math
from pathlib import Path
import sys

NANO = 1_000_000_000
TRACKS = ("platform_m", "camera_m")


def _keys(obj, keys, what):
    if type(obj) is not dict or set(obj) != set(keys):
        raise ValueError(f"{what}: expected only {sorted(keys)}")


def _int(x, lo, hi, name):
    if type(x) is not int or not lo <= x <= hi:
        raise ValueError(f"{name}: expected integer {lo}..{hi}")
    return x


def _vec(v):
    if (type(v) is not list or len(v) != 3 or
            any(type(x) not in (int, float) or not -1000 <= x <= 1000 for x in v)):
        raise ValueError("expected 3 finite XYZ coordinates in meters within +/-1000")


def validate(d):
    """Validate shape and coupled time/source constraints without writing anything."""
    if type(d) is not dict:
        raise ValueError("request must be an object")
    optional = ("limits",) if "limits" in d else ()
    _keys(d, (*optional, "format", "tick_hz", "fps", "period_ticks", "keys", "holdout",
              "holdout_tolerance_m", "events"), "request")
    if d["format"] != "studio3d.kinematic-loop/v1":
        raise ValueError("unknown format")
    hz = _int(d["tick_hz"], 1, 240, "tick_hz")
    fps = _int(d["fps"], 1, 120, "fps")
    period = _int(d["period_ticks"], 3, 3600, "period_ticks")
    count, partial = divmod(period * fps, hz)
    if partial or not 3 <= count <= 3600:
        raise ValueError("period must contain 3..3600 whole presentation frames")
    tol = d["holdout_tolerance_m"]
    if type(tol) not in (int, float) or not 0 < tol <= 1:
        raise ValueError("expected holdout_tolerance_m in (0,1]")
    if "limits" in d:
        _keys(d["limits"], TRACKS, "limits")
        for limit in d["limits"].values():
            _keys(limit, ("max_speed_m_s","max_acceleration_m_s2"), "limit")
            if any(type(v) not in (int,float) or not 0 < v <= 1e8 for v in limit.values()):
                raise ValueError("motion bounds must be finite, positive, <=1e8")
    seen = {}
    for name, lo, hi in (("keys", 3, 32), ("holdout", 1, 128), ("events", 0, 64)):
        rows = d[name]
        if type(rows) is not list or not lo <= len(rows) <= hi:
            raise ValueError(f"{name}: expected {lo}..{hi} entries")
        ticks = []
        for r in rows:
            _keys(r, ("tick", "name") if name == "events" else ("tick", *TRACKS), name)
            ticks.append(_int(r["tick"], 0, period-1, name+".tick"))
            if name == "events":
                n = r["name"]
                if type(n) is not str or not n.isascii() or not n.replace("_", "").isalnum() or len(n) > 40:
                    raise ValueError("event name must be 1..40 alphanumerics/underscore including a letter or digit")
            else:
                for track in TRACKS:
                    _vec(r[track])
        if sorted(set(ticks)) != ticks:
            raise ValueError(f"{name}: ticks must be unique and sorted")
        seen[name] = ticks
    if seen["keys"][0] != 0 or set(seen["keys"]) & set(seen["holdout"]):
        raise ValueError("first key must start at zero; holdout must be disjoint from keys")
    return d


class Cycle:
    """Periodic, nonuniform cubic interpolant. Second derivatives in m/tick?."""
    def __init__(self, rows, period):
        self.period = period
        self.t = [r["tick"] for r in rows]
        self.y = [r[TRACKS[0]] + r[TRACKS[1]] for r in rows]
        n = len(rows)
        self.h = [b-a for a, b in zip(self.t, self.t[1:]+[period])]
        # Solve one cyclic system with six right hand sides. Bounded n<=32,
        # strict diagonal dominance and positive spacings ensure nonsingularity.
        a = [[0.]*(n+6) for _ in range(n)]
        for i in range(n):
            l, r = (i-1)%n, (i+1)%n
            u, v = self.h[l], self.h[i]
            a[i][l], a[i][i], a[i][r] = u, 2*(u+v), v
            for k in range(6):
                a[i][n+k] = 6*((self.y[r][k]-self.y[i][k])/v -
                               (self.y[i][k]-self.y[l][k])/u)
        for i in range(n):
            div = a[i][i]
            a[i] = [x/div for x in a[i]]
            for j in range(n):
                if i != j and a[j][i]:
                    f = a[j][i]
                    a[j] = [x-f*y for x, y in zip(a[j], a[i])]
        self.m = [r[n:] for r in a]

    def segment(self, i, fraction, mode="cubic"):
        """Unwrapped segment endpoint evaluation; also returns first/second derivatives."""
        j = (i+1)%len(self.t)
        h, b = self.h[i], fraction
        a = 1-b
        pos, vel, acc = [], [], []
        for y, z, m, n in zip(self.y[i], self.y[j], self.m[i], self.m[j]):
            if mode == "linear":
                m = n = 0.
            pos.append(a*y+b*z+((a**3-a)*m+(b**3-b)*n)*h*h/6)
            vel.append((z-y)/h+((1-3*a*a)*m+(3*b*b-1)*n)*h/6)
            acc.append(a*m+b*n)
        return pos, vel, acc

    def at(self, tick, mode="cubic"):
        t = tick%self.period
        i = bisect_right(self.t, t)-1
        return self.segment(i, (t-self.t[i])/self.h[i], mode)[0]

    def controls(self):
        """Exact third-interval Bezier handles. Ordinates in meters, abscissas in ticks."""
        out = []
        for i, (t, h) in enumerate(zip(self.t, self.h)):
            p, v, _ = self.segment(i, 0.)
            q, w, _ = self.segment(i, 1.)
            out.append({"ticks": [t, t+h/3, t+2*h/3, t+h],
                        "m": [p, [x+y*h/3 for x,y in zip(p,v)],
                              [x-y*h/3 for x,y in zip(q,w)], q]})
        return out


def _joints(c, hz, mode):
    # Compare opposite polynomial pieces, including LHS of virtual end, not t%period to itself.
    deltas = [[], [], []]
    for j in range(len(c.t)):
        left = c.segment((j-1)%len(c.t), 1., mode)
        right = c.segment(j, 0., mode)
        for order, values in enumerate(deltas):
            x,y = left[order],right[order]
            values.append(max(math.dist(x[s:s+3], y[s:s+3])*hz**order for s in (0,3)))
    return {key: {"wrap": a[0], "max_any_knot": max(a)} for key,a in
            zip(("position_m", "velocity_m_s", "acceleration_m_s2"), deltas)}


def _roots_unit(coeff):
    """Isolate real polynomial roots in [0,1] on monotone pieces; degree<=3."""
    scale = max(map(abs,coeff))
    if not scale:
        return []
    a = [v/scale for v in coeff]
    while len(a)>1 and abs(a[-1]) < 1e-14:
        a.pop()
    if len(a) == 1:
        return []
    if len(a) == 2:
        t = -a[0]/a[1]
        return [t] if 0 <= t <= 1 else []
    def value(t):
        return sum(k*t**i for i,k in enumerate(a))
    splits = [0., *_roots_unit([i*a[i] for i in range(1,len(a))]), 1.]
    roots = [t for t in splits if abs(value(t)) < 1e-13]
    for l,r in zip(splits,splits[1:]):
        f = value(l)
        if f*value(r) >= 0:
            continue
        for _ in range(52):
            mid = (l+r)/2
            if value(mid)*f > 0:
                l = mid
            else:
                r = mid
        roots.append((l+r)/2)
    return sorted(set(roots))


def envelope(c, hz):
    """Find continuous segment speed maxima, not only maxima at emitted ticks."""
    out = {}
    for j,track in enumerate(TRACKS):
        start = 3*j
        hi_v = hi_a = 0.
        for i,h in enumerate(c.h):
            _, v, a = c.segment(i,0.)
            _, _, b = c.segment(i,1.)
            # Velocity in meters per tick is A + B*u + C*u?. For speed?,
            # inspect endpoints and internal roots of the cubic v dot dv/du.
            A = v[start:start+3]
            B = [x*h for x in a[start:start+3]]
            C = [(y-x)*h/2 for x,y in zip(a[start:start+3],b[start:start+3])]
            def dot(x,y):
                return sum(u*v for u,v in zip(x,y))
            roots = _roots_unit([dot(A,B), 2*dot(A,C)+dot(B,B), 3*dot(B,C), 2*dot(C,C)])
            for f in [0.,1.,*roots]:
                hi_v = max(hi_v, math.hypot(*(x+y*f+z*f*f for x,y,z in zip(A,B,C)))*hz)
            # Acceleration is affine, so its norm is convex on the interval.
            hi_a = max(hi_a, *(math.hypot(*v[start:start+3])*hz*hz for v in (a,b)))
        out[track] = dict(max_speed_m_s=hi_v,max_acceleration_m_s2=hi_a)
    return out


def _holdout(c, rows, mode):
    errors = {k: [] for k in TRACKS}
    for r in rows:
        p = c.at(r["tick"], mode)
        for i, k in enumerate(TRACKS):
            errors[k].append(math.dist(p[i*3:i*3+3], r[k]))
    return {k: {"max_m": max(a), "rms_m": math.sqrt(sum(x*x for x in a)/len(a))}
            for k,a in errors.items()}


class Clock:
    """Exact integer fixed-step clock. Edges in (old_tick,new_tick]; startup emits none."""
    def __init__(self, hz, period, events, snapshot=(0, 0)):
        self.hz, self.period = hz, period
        self.events = {r["tick"]: r["name"] for r in events}
        self.tick, self.rem = snapshot
        _int(self.tick, 0, 2**53-1, "snapshot.tick")
        _int(self.rem, 0, NANO-1, "snapshot.remainder")

    def advance(self, ns, *, paused=False):
        if type(ns) is not int or ns < 0 or (not paused and ns > NANO):
            raise ValueError("invalid elapsed nanoseconds; declare suspension as paused")
        if paused:
            return []
        steps, self.rem = divmod(ns*self.hz+self.rem, NANO)
        old = self.tick
        self.tick += steps
        return [(t,self.events.get(t%self.period)) for t in range(old+1,self.tick+1)]

    def save(self):
        return self.tick, self.rem


def _replay(c, d):
    end = 2*c.period
    total = (end*NANO+d["tick_hz"]-1)//d["tick_hz"]
    def execute(partition, recover):
        clock = Clock(d["tick_hz"], c.period, d["events"])
        log = hashlib.sha256()
        emitted = []
        elapsed = i = 0
        recovered = False
        while elapsed < total:
            if recover and not recovered and elapsed >= total//2:
                before = clock.save()
                if clock.advance(7*NANO, paused=True) or clock.save() != before:
                    raise RuntimeError("pause drift")
                clock = Clock(d["tick_hz"], c.period, d["events"], json.loads(json.dumps(before)))
                recovered = True
            dt = min(total-elapsed, partition[i%len(partition)])
            for tick, event in clock.advance(dt):
                # Hash every exact emitted state, never the variable presentation timestamps.
                line = [tick, c.at(tick), event]
                log.update((json.dumps(line, separators=(",", ":"))+"\n").encode())
                if event is not None:
                    emitted.append([tick,event])
            elapsed += dt
            i += 1
        return {"tick": clock.tick, "remainder": clock.rem, "state_sha256": log.hexdigest(),
                "events": emitted, "pause_and_restore_tested": recovered}
    expected = sorted([[k*c.period+r["tick"], r["name"]] for k in range(3)
                       for r in d["events"] if 0 < k*c.period+r["tick"] <= end])
    regular = execute((13_888_889,), False)
    jitter = execute((6_999_983, 41_100_023, 2_001_013, 19_999_999), True)
    ok = (regular["state_sha256"] == jitter["state_sha256"] and
          jitter["tick"] == regular["tick"] == end and jitter["remainder"] == regular["remainder"] and
          expected == regular["events"] == jitter["events"] and jitter["pause_and_restore_tested"])
    return {"regular": regular, "jittered_pause_restore": jitter, "passed": ok}


def run(request: Path, out: Path, *, native: bool = False) -> dict:
    from .base import Missing, Exhausted, blender, digest, invoke, read, root_dir, write
    if type(native) is not bool:
        raise ValueError("native must be Boolean")
    d = validate(read(Path(request)))
    out = root_dir(out)
    out.mkdir(parents=True, exist_ok=False)
    c = Cycle(d["keys"], d["period_ticks"])
    modes = {mode: {"joints": _joints(c,d["tick_hz"],mode), "holdout":
             _holdout(c,d["holdout"],mode)} for mode in ("linear","cubic")}
    fit = modes["cubic"]
    replay = _replay(c,d)
    tests = {"all_knot_c2": all(v["max_any_knot"] < e for v,e in
             zip(fit["joints"].values(), (1e-8,1e-7,1e-6))),
             "heldout_position": all(v["max_m"] <= d["holdout_tolerance_m"] for v in fit["holdout"].values()),
             "fixed_step_replay": replay["passed"]}
    envelope_m = envelope(c,d["tick_hz"])
    if "limits" in d:
        tests["motion_limits"] = all(x <= d["limits"][track][k]+1e-10
                                     for track,vals in envelope_m.items() for k,x in vals.items())
    report = {"format": d["format"], "status": "pending", "units": "meters, seconds",
              "request_sha256": digest(Path(request)), "key_count": len(c.t),
              "holdout_count": len(d["holdout"]), "holdout_tolerance_m": d["holdout_tolerance_m"],
              "period_seconds": c.period/d["tick_hz"], "encoded_frame_count": 0,
              "presentation_frame_count": c.period*d["fps"]//d["tick_hz"],
              "comparison": modes, "continuous_motion_envelope": envelope_m,
              "requested_motion_limits": d.get("limits"), "replay": replay, "tests": tests,
              "native": {"requested": native, "verified": False}}
    controls = {"format":"studio3d.cubic-tracks/v1", "length_unit":"m", "space":"world", "up_axis":"Z",
                "component_order":["platform_x","platform_y","platform_z","camera_x","camera_y","camera_z"],
                "tick_hz": d["tick_hz"], "fps": d["fps"], "period_ticks": c.period,
                "segments": c.controls(), "events":d["events"], "holdout_ticks": [r["tick"] for r in d["holdout"]]}
    write(out/"controls.json", controls)
    report["controls_sha256"] = digest(out/"controls.json")
    if native:
        # Run Blender in two distinct factory-startup sessions. No external .blend or script inputs.
        exe = blender()
        for op in ("build", "probe"):
            cmd = [exe, "--background", "--factory-startup", "--disable-autoexec", "-noaudio",
                   "--threads", "2", "--python-exit-code", "1", "--python", Path(__file__).resolve(),
                   "--", op, out]
            try:
                invoke(cmd, limit=90)
            except (Missing, Exhausted, RuntimeError) as exc:
                tests["native_playback"] = False
                report["status"] = "fail"
                report["native"]["failed_stage"] = op
                report["native"]["error"] = str(exc)[-1800:]
                write(out/"report.json",report)
                raise
        actual = read(out/"native-samples.json")
        expected_frames = sorted(set([float(i) for i in range(report["presentation_frame_count"]+1)] +
            [float(i+.5) for i in range(report["presentation_frame_count"])] +
            [t*d["fps"]/d["tick_hz"] for t in controls["holdout_ticks"]]))
        samples = actual["samples"]
        if [r["frame0"] for r in samples] != expected_frames:
            raise RuntimeError("native time sample coverage mismatch")
        def peak(k,index):
            return max(math.dist(r[k], c.at(r["frame0"]*d["tick_hz"]/d["fps"])[index:index+3])
                       for r in samples)
        p_err, c_err = peak("platform_m",0), peak("camera_m",3)
        center = max(math.dist(row["uvz"][:2],(.5,.5)) for row in samples)
        min_z = min(row["uvz"][2] for row in samples)
        min_xy = min(math.dist(row["platform_m"][:2], row["camera_m"][:2]) for row in samples)
        from0, to0 = samples[0]["orientation"], samples[-1]["orientation"]
        rotation_gap = 2*math.acos(min(1., abs(sum(x*y for x,y in zip(from0,to0)))/
                                    (math.hypot(*from0)*math.hypot(*to0))))
        plate = actual["cpu_plates"]
        clip_near, clip_far = actual["clip_m"]
        native_ok = (max(p_err,c_err) < .0002 and center < .0002 and min_z > clip_near and
                     max(row["uvz"][2] for row in samples) < clip_far and
                     plate["first_mean_linear_rgb"] > .002 and plate["wrap_mae_linear_rgb"] < .006 and
                     min_xy > .02 and rotation_gap < .0002 and actual["fcurve_count"] == 6)
        tests["native_playback"] = native_ok
        report["native"] = {"requested":True, "verified": native_ok, "blender": actual["blender"],
                            "samples":len(samples), "fcurves":actual["fcurve_count"], "cpu_plates":plate,
                            "max_platform_error_m":p_err, "max_camera_error_m":c_err,
                            "max_center_error_uv":center, "min_camera_depth_m":min_z,
                            "min_horizontal_separation_m":min_xy, "orientation_wrap_rad":rotation_gap,
                            "blend_sha256":digest(out/"Kinematic-loop.blend")}
    report["status"] = "pass" if all(tests.values()) else "fail"
    write(out/"report.json", report)
    return report


def _checked_controls(ctl):
    if (ctl.get("format"), ctl.get("length_unit"), ctl.get("space"), ctl.get("up_axis")) != (
            "studio3d.cubic-tracks/v1","m","world","Z") or ctl.get("component_order") != [
                "platform_x","platform_y","platform_z","camera_x","camera_y","camera_z"]:
        raise ValueError("unrecognized control-space contract")
    hz = _int(ctl.get("tick_hz"),1,240,"tick_hz")
    fps = _int(ctl.get("fps"),1,120,"fps")
    period = _int(ctl.get("period_ticks"),3,3600,"period_ticks")
    if period*fps%hz or not 3 <= period*fps//hz <= 3600:
        raise ValueError("invalid loop frame count")
    segs = ctl.get("segments")
    if type(segs) is not list or not 3 <= len(segs) <= 32:
        raise ValueError("invalid Bezier segment count")
    end = 0
    for s in segs:
        _keys(s,("ticks","m"),"Bezier segment")
        t,y = s["ticks"],s["m"]
        if (type(t) is not list or len(t)!=4 or any(type(x) not in (int,float) or not 0<=x<=period for x in t)
                or t[0] != end or t[3] <= end or not all(
                    math.isclose(t[i], end+(t[3]-end)*i/3,abs_tol=1e-10) for i in (1,2))):
            raise ValueError("expected contiguous, affine-time Bezier cubics")
        if type(y) is not list or len(y)!=4 or any(type(r) is not list or len(r)!=6 or any(
                type(x) not in (int,float) or not -1e8<=x<=1e8 for x in r) for r in y):
            raise ValueError("invalid XYZ Bezier controls")
        end=t[3]
    if end != period:
        raise ValueError("expected one complete period")
    for i,s in enumerate(segs):
        p = segs[i-1]
        h = (s["ticks"][-1]-s["ticks"][0])/hz
        g = (p["ticks"][-1]-p["ticks"][0])/hz
        for old, new in zip(zip(*p["m"]),zip(*s["m"])):
            l = (old[3],3*(old[3]-old[2])/g,6*(old[3]-2*old[2]+old[1])/g**2)
            r = (new[0],3*(new[1]-new[0])/h,6*(new[2]-2*new[1]+new[0])/h**2)
            if any(not math.isclose(a,b,rel_tol=1e-8,abs_tol=e)
                   for a,b,e in zip(l,r,(1e-8,1e-7,1e-5))):
                raise ValueError("control data not C2-continuous")
    return segs,fps,hz,period


def apply_track(obj, controls, track="platform_m", *, relative=True, frame_start=1.0):
    """Blender: key ONLY an existing unanimated, unparented, unconstrained object's location.

    relative=True preserves the current world location and applies only track displacement.
    No tracking constraint, camera, playback range, fps, save, or other object is changed.
    Caller must use a private derivative with fps matching the controls and the PASS report.
    """
    import bpy
    from bpy_extras.anim_utils import action_get_channelbag_for_slot
    segs,fps,hz,period = _checked_controls(controls)
    if track not in TRACKS or type(relative) is not bool or type(frame_start) not in (int,float) or not (
            -100000 <= frame_start <= 100000):
        raise ValueError("invalid track or frame_start")
    scene = bpy.context.scene
    if scene.render.fps != fps or scene.render.fps_base != 1 or scene.unit_settings.scale_length != 1:
        raise ValueError("set active scene fps to the provided integer rate and one meter per Blender unit")
    if (obj is None or scene.objects.get(obj.name) != obj or obj.library or obj.parent or obj.constraints or
            obj.animation_data or obj.delta_location.length>1e-8):
        raise ValueError("expected an editable object in the scene without animation, parent, constraints or delta location")
    offset = TRACKS.index(track)*3
    base = [v-x for v,x in zip(obj.location,segs[0]["m"][0][offset:offset+3])] if relative else [0.]*3
    for i,seg in enumerate(segs):
        obj.location = [x+y for x,y in zip(seg["m"][0][offset:offset+3],base)]
        obj.keyframe_insert(data_path="location",frame=frame_start+seg["ticks"][0]*fps/hz)
    obj.location = [x+y for x,y in zip(segs[-1]["m"][-1][offset:offset+3],base)]
    obj.keyframe_insert(data_path="location",frame=frame_start+period*fps/hz)
    anim = obj.animation_data
    bag = action_get_channelbag_for_slot(anim.action,anim.action_slot)
    for curve in bag.fcurves:
        idx = curve.array_index
        axis = offset+idx
        for i,key in enumerate(curve.keyframe_points):
            key.interpolation = "BEZIER"
            key.handle_left_type = key.handle_right_type = "FREE"
            if i:
                prev = segs[i-1]
                key.handle_left = (frame_start+prev["ticks"][2]*fps/hz, base[idx]+prev["m"][2][axis])
            if i<len(segs):
                nxt=segs[i]
                key.handle_right = (frame_start+nxt["ticks"][1]*fps/hz,base[idx]+nxt["m"][1][axis])
        curve.update()
    scene.frame_set(scene.frame_current,subframe=scene.frame_subframe)
    return {"object":obj.name, "fcurves":len(bag.fcurves), "track":track,"relative":relative,
            "start_frame":frame_start,"virtual_end_frame":frame_start+period*fps/hz}


def _blender_stage(op, out):
    import bpy
    from bpy_extras.object_utils import world_to_camera_view
    from bpy_extras.anim_utils import action_get_channelbag_for_slot
    from mathutils import Vector
    ctl = json.loads((out/"controls.json").read_text(encoding="utf-8-sig"))
    fps, hz = ctl["fps"], ctl["tick_hz"]
    frame_count = ctl["period_ticks"]*fps//hz
    dest = str(out/"Kinematic-loop.blend")
    if op == "build":
        bpy.ops.wm.read_factory_settings(use_empty=True)
        s = bpy.context.scene
        s.unit_settings.system = "METRIC"
        s.render.fps, s.render.fps_base = fps, 1
        s.frame_start, s.frame_end = 1, frame_count
        s.render.resolution_x, s.render.resolution_y = 640, 360
        bpy.ops.mesh.primitive_cube_add()
        p = bpy.context.object
        p.name = "Kinematic platform"
        p.scale = (.8, .6, .12)
        cam = bpy.data.objects.new("Tracking camera", bpy.data.cameras.new("Lens"))
        s.collection.objects.link(cam)
        s.camera = cam
        segs = ctl["segments"]
        p.location = segs[0]["m"][0][:3]
        apply_track(p,ctl,relative=True)
        apply_track(cam,ctl,"camera_m",relative=False)
        con = cam.constraints.new(type="TRACK_TO")
        con.target, con.track_axis, con.up_axis = p, "TRACK_NEGATIVE_Z", "UP_Y"
        for event in ctl["events"]:
            s.timeline_markers.new(f"{event['name']} @tick {event['tick']}",
                                   frame=1+round(event["tick"]*fps/hz))
        # A stationary reference floor, markers and a light make the editable scene
        # inspectable in motion. They are authored aids, not dynamic or fitted geometry.
        anchors = [row["m"][0][:3] for row in segs]
        x,y = (sum(p[i] for p in anchors)/len(anchors) for i in (0,1))
        z = min(p[2] for p in anchors)-.7
        bpy.ops.mesh.primitive_cube_add(size=1,location=(x,y,z-.05))
        ground = bpy.context.object
        ground.name, ground.dimensions = "Calibration deck", (16,16,.1)
        for idx,(dx,dy) in enumerate(((-2,-1.6),(-2,1.6),(2,-1.6),(2,1.6))):
            bpy.ops.mesh.primitive_cube_add(size=1,location=(x+dx,y+dy,z+.55))
            mark = bpy.context.object
            mark.name, mark.dimensions = f"Reference {idx+1}", (.15,.15,1.1)
        bpy.ops.object.light_add(type="POINT",location=(x+1,y-2,z+6))
        lamp = bpy.context.object
        lamp.name, lamp.data.energy, lamp.data.shadow_soft_size = "Reference light", 1800, 1.2
        for o in (ground,p):
            mat = bpy.data.materials.new(o.name+" material")
            mat.diffuse_color = (.09,.13,.16,1) if o == ground else (.12,.55,.9,1)
            o.data.materials.append(mat)
        s.render.engine = "CYCLES"
        s.cycles.device = "CPU"
        s.cycles.samples = 4
        s.cycles.use_denoising = False
        s.cycles.use_animated_seed = False
        s.render.threads_mode = "FIXED"
        s.render.threads = 2
        s.render.use_compositing = s.render.use_sequencer = False
        bpy.context.view_layer.objects.active = p
        s.frame_set(1)
        bpy.ops.wm.save_as_mainfile(filepath=dest,compress=True)
    elif op == "probe":
        bpy.ops.wm.open_mainfile(filepath=dest, load_ui=False, use_scripts=False)
        s = bpy.context.scene
        if (s.frame_start,s.frame_end,s.render.fps,s.render.fps_base) != (1,frame_count,fps,1.0):
            raise ValueError("native playback range or fps changed")
        p, cam = bpy.data.objects["Kinematic platform"], s.camera
        count = 0
        for obj in (p,cam):
            anim = obj.animation_data
            bag = action_get_channelbag_for_slot(anim.action,anim.action_slot)
            count += len(bag.fcurves)
        times = sorted(set([float(i) for i in range(frame_count+1)] +
                           [float(i+.5) for i in range(frame_count)] +
                           [t*fps/hz for t in ctl["holdout_ticks"]]))
        samples = []
        dg = bpy.context.evaluated_depsgraph_get()
        for f in times:
            floor = math.floor(f)
            s.frame_set(1+floor, subframe=f-floor)
            g, view = p.evaluated_get(dg), cam.evaluated_get(dg)
            pos = g.matrix_world.translation
            uvz = world_to_camera_view(s,view,Vector(pos))
            samples.append(dict(frame0=f, platform_m=list(pos), camera_m=list(view.matrix_world.translation),
                                uvz=list(uvz), orientation=list(view.matrix_world.to_quaternion())))
        from array import array
        # Tiny decoded CPU plates diagnose blank output / wrap image mismatch. They
        # do not establish flicker-free footage or mask a failed transform gate.
        s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage = 160,90,100
        s.render.image_settings.file_format = "PNG"
        plate_frames = sorted(set([0,frame_count//4,frame_count//2,frame_count-1,frame_count]))
        first = None
        errors, names = {}, []
        (out/"plates").mkdir()
        for f in plate_frames:
            s.frame_set(1+f)
            path = out/"plates"/f"frame-{f:04}.png"
            s.render.filepath = str(path)
            bpy.ops.render.render(write_still=True)
            im = bpy.data.images.load(str(path),check_existing=False)
            values = array("f",[0])*len(im.pixels)
            im.pixels.foreach_get(values)
            rgb = [x for i,x in enumerate(values) if i%4 != 3]
            bpy.data.images.remove(im)
            if first is None:
                first = rgb
            errors[f] = sum(abs(a-b) for a,b in zip(rgb,first))/len(rgb)
            names.append(path.name)
        plates = dict(engine="CYCLES/CPU", samples_per_pixel=s.cycles.samples, size=[160,90],
                      frames_zero_based=plate_frames, files=names,
                      first_mean_linear_rgb=sum(first)/len(first), wrap_mae_linear_rgb=errors[frame_count],
                      max_sampled_difference_from_start=max(errors.values()))
        data = dict(blender=bpy.app.version_string, fcurve_count=count, samples=samples, cpu_plates=plates,
                    clip_m=[cam.data.clip_start,cam.data.clip_end])
        (out/"native-samples.json").write_text(json.dumps(data,separators=(",",":")), encoding="utf-8")
    else:
        raise ValueError("unexpected Blender stage")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--request", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--native",action="store_true")
    ns = ap.parse_args(argv)
    from .base import Missing, Exhausted
    try:
        result = run(ns.request, ns.out, native=ns.native)
    except (ValueError, OSError) as exc:
        ap.exit(2, str(exc)+"\n")
    except Missing as exc:
        ap.exit(3, str(exc)+"\n")
    except Exhausted as exc:
        ap.exit(4, str(exc)+"\n")
    except RuntimeError as exc:
        ap.exit(5, str(exc)+"\n")
    print(json.dumps({"status":result["status"],"tests":result["tests"],"report":str(ns.out/"report.json")}))
    return 0 if result["status"] == "pass" else 1


if __name__ == "__main__":
    if "--" in sys.argv and "bpy" in sys.modules:
        op, directory = sys.argv[sys.argv.index("--")+1:]
        _blender_stage(op, Path(directory))
    else:
        raise SystemExit(main())
