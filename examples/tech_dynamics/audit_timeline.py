"""Tick-indexed readback of an editable Blender scene, without saving or rendering."""
from fractions import Fraction
import math

from studio3d.tech_dynamics import _int, _keys, _vec


def readback(scene, contract, *, hero_only=False):
    """Compare an active bpy scene against a trusted shot contract. Restore its current frame."""
    import bpy
    from mathutils import Vector

    c = contract
    _keys(c, ("format","fps","frame_start","clock_hz","period_ticks","actor","samples","limits"), "timeline")
    if c["format"] != "studio3d.timeline-audit/v1":
        raise ValueError("unknown timeline audit format")
    if type(c["fps"]) is not list or len(c["fps"]) != 2:
        raise ValueError("fps must be [numerator, denominator]")
    fps = Fraction(_int(c["fps"][0],1,120000,"fps numerator"),_int(c["fps"][1],1,1001,"fps denominator"))
    start = _int(c["frame_start"],1,100000,"start frame")
    hz = _int(c["clock_hz"],1,1000,"clock_hz")
    period = _int(c["period_ticks"],3,3600,"period_ticks")
    n = period*fps/hz
    if n.denominator != 1 or not 3 <= n <= 3600:
        raise ValueError("period must contain 3..3600 whole presentation frames")
    lim = c["limits"]
    _keys(lim, ("position_m","orientation_deg","lens_mm"),"limits")
    if any(type(v) not in (int,float) or not 0 < v <= 1 for v in lim.values()):
        raise ValueError("limits must be finite and in (0,1]")
    if not isinstance(c["actor"],str) or not 1<=len(c["actor"])<=63:
        raise ValueError("invalid actor name")
    exp = c["samples"]
    if type(exp) is not list or not 3 <= len(exp) <= 256:
        raise ValueError("provide 3..256 independent samples")
    ticks = []
    for r in exp:
        _keys(r, ("tick","camera","actor_m","camera_m","forward","up","lens_mm"),"sample")
        ticks.append(_int(r["tick"],0,period,"tick"))
        if not isinstance(r["camera"],str) or not 1<=len(r["camera"])<=63:
            raise ValueError("invalid camera name")
        for key in ("actor_m","camera_m","forward","up"):
            _vec(r[key])
        if (any(abs(math.hypot(*r[k])-1)>1e-5 for k in ("forward","up")) or
                abs(sum(a*b for a,b in zip(r["forward"],r["up"])))>1e-5):
            raise ValueError("expected orthogonal unit forward/up")
        if type(r["lens_mm"]) not in (int,float) or not 1<=r["lens_mm"]<=2000:
            raise ValueError("invalid perspective lens")
    if ticks != sorted(set(ticks)) or ticks[0] != 0 or ticks[-1] != period:
        raise ValueError("require sorted unique samples from hero to virtual end")
    if scene != bpy.context.scene:
        raise ValueError("active evaluated scene required")

    def axis_err(v,x):
        cross = (v[1]*x[2]-v[2]*x[1],v[2]*x[0]-v[0]*x[2],v[0]*x[1]-v[1]*x[0])
        return math.degrees(math.atan2(math.hypot(*cross),sum(a*b for a,b in zip(v,x))))

    actor = scene.objects.get(c["actor"])
    old = scene.frame_current,scene.frame_subframe
    old_camera = scene.camera
    state = []
    try:
        dg = bpy.context.evaluated_depsgraph_get()
        for r in (exp[:1] if hero_only else exp):
            # Do not use the derivative's potentially incorrect fps to place samples.
            f = start+r["tick"]*fps/hz
            fi = f.numerator//f.denominator
            scene.frame_set(fi,subframe=float(f-fi))
            cam = scene.camera.evaluated_get(dg) if scene.camera else None
            act = actor.evaluated_get(dg) if actor else None
            errs = []
            row = dict(tick=r["tick"],frame=[f.numerator,f.denominator],camera=cam.name if cam else None,
                       expected_camera=r["camera"],failures=errs)
            state.append(row)
            if not math.isclose(scene.frame_current_final,float(f),abs_tol=2e-5,rel_tol=0):
                errs.append("frame_mapping")
            if act is None:
                errs.append("actor_missing")
            else:
                row["actor_error_m"]=math.dist(act.matrix_world.translation,r["actor_m"])
                if row["actor_error_m"]>lim["position_m"]:
                    errs.append("actor_position")
            if cam is None or cam.type!="CAMERA" or cam.data.type!="PERSP":
                errs.append("perspective_camera_missing")
                continue
            if cam.name!=r["camera"]:
                errs.append("camera_identity")
            q=cam.matrix_world.to_quaternion()
            axes={key:axis_err(q@Vector(unit),r[key])
                  for key,unit in (("forward",(0,0,-1)),("up",(0,1,0)))}
            row.update(camera_error_m=math.dist(cam.matrix_world.translation,r["camera_m"]),
                       orientation_errors_deg=axes, lens_error_mm=abs(cam.data.lens-r["lens_mm"]),
                       evaluated_lens_mm=cam.data.lens)
            if row["camera_error_m"]>lim["position_m"]:
                errs.append("camera_position")
            if max(axes.values())>lim["orientation_deg"]:
                errs.append("camera_orientation")
            if row["lens_error_mm"]>lim["lens_mm"]:
                errs.append("camera_lens")
    finally:
        scene.frame_set(old[0],subframe=old[1])
        # Frame changes can honor a camera marker. Do not leave a changed active camera after inspection.
        if scene.camera!=old_camera:
            scene.camera=old_camera

    actual=scene.render.fps/scene.render.fps_base
    checks=dict(rate=math.isclose(actual,float(fps),rel_tol=2e-7,abs_tol=1e-7),
                unit_scale=math.isclose(scene.unit_settings.scale_length,1.,abs_tol=1e-7),
                playback_range=(scene.frame_start,scene.frame_end)==(start,start+int(n)-1))
    return dict(passed=all(not r["failures"] for r in state) and (hero_only or all(checks.values())),
                hero_only=hero_only, effective_fps=actual, expected_fps=c["fps"], checks=checks, samples=state)
