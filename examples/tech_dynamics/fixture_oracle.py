"""Independent analytic oracles, never imported by the solver. Reprint either fixture as JSON."""
import json
import math
import sys


def build(name):
    if name == "lift":
        hz, period, fps = 120, 480, 30
        keys = [0, 43, 111, 165, 224, 286, 352, 411]
        held = [11, 70, 139, 187, 246, 304, 373, 451, 478]
        events = [(0,"home"), (126,"dock_enter"), (277,"dock_exit")]
        def positions(t):
            s, c = math.sin(t), math.cos(t)
            return ([.9*s, .55*(c-1), 1.1+.6*(1-c)],
                    [3+.8*c, -5+.6*s, 1.7+.3*math.cos(t-.7)])
    elif name == "gantry":
        hz, period, fps = 100, 300, 25
        keys = [0, 21, 56, 81, 110, 133, 167, 199, 227, 248, 275]
        held = [3, 39, 65, 103, 121, 148, 177, 215, 239, 260, 291, 299]
        events = [(15,"latch"),(159,"release")]
        def positions(t):
            return ([.8*math.cos(t+.32), .39*math.sin(2*t-.21), 1.7+.12*math.sin(t)],
                    [-3+.6*math.sin(t), 2.7+.78*math.cos(t-.35), 3+.14*math.cos(2*t)])
    else:
        raise ValueError("lift or gantry")
    def rows(ticks):
        result = []
        for tick in ticks:
            p,c = positions(tick*math.tau/period)
            result.append(dict(tick=tick, platform_m=[round(x,9) for x in p],
                               camera_m=[round(x,9) for x in c]))
        return result
    return dict(format="studio3d.kinematic-loop/v1", tick_hz=hz, fps=fps, period_ticks=period,
                holdout_tolerance_m=.012, keys=rows(keys), holdout=rows(held),
                limits={k:dict(max_speed_m_s=3.0,max_acceleration_m_s2=10.0) for k in ("platform_m","camera_m")},
                events=[dict(tick=t,name=n) for t,n in events])


if __name__ == "__main__":
    print(json.dumps(build(sys.argv[1]), indent=2))
