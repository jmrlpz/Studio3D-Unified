# Calibrate an editable periodic camera and kinematic platform

Use this when you know sparse world-space positions, need a smooth periodic return, and must replay events independently of frame timing. The operator corrects the velocity jump of piecewise-linear playback by fitting a periodic cubic through the supplied keys. It does not estimate unknown motion from footage, solve contacts, or reconstruct an environment.

## Run and inspect

From a provisioned checkout, run through the project's Python. Choose a **new** output directory.

~~~powershell
.\.venv\Scripts\python.exe -B -m studio3d.tech_dynamics --request examples/tech_dynamics/lift.json --out projects/lift-check --native
~~~

Without `--native`, only the numerical/clock gates run; no Blender or third-party Python package is needed. With the flag, two bounded factory-startup Blender sessions create and reopen an editable scene. The reopened file supplies the state measurements and five small Cycles CPU plates at up to two render threads. Blender 5.2.2 LTS was tested; a command that fails its native stage is not a verified result. The module refuses an existing output directory. No network or installation is used.

- `report.json`: inspect `status`, individual gates, linear vs corrected held-out errors, continuous speed and acceleration, event schedule and native status. A successful process exit is 0; a measured quality failure is 1. Input, capability, budget and native runtime errors are distinct.
- `controls.json`: portable cubic coefficients in Bezier control-point form, frame units and exact event ticks; bind to the report using `controls_sha256`.
- `Kinematic-loop.blend`: editable location curves and a camera tracking the platform; passive floor, markers and a light give the motion a frame of reference. The timeline excludes the virtual duplicate endpoint.
- `native-samples.json`, `plates/`: reopened evaluated object/camera transforms, orientation and projected target center at whole/half frames plus held-out times; five small decoded diagnostic images. Gray calibration geometry is intentional; this is not a production scene or a rendered movie.

## Inputs and mathematics

See the [strict request schema](../schemas/tech-dynamics.v1.json), [lift request](../examples/tech_dynamics/lift.json) and [independent analytic oracles](../examples/tech_dynamics/fixture_oracle.py). XYZ is right-handed, world-space, Z-up, meters. Each row contains `tick`, `platform_m` and `camera_m`. The camera position is observed; looking at the platform with local -Z forward and Y up is **authored**, not recovered.

Provide 3–32 strictly ordered, unique key ticks starting at zero, all less than `period_ticks`. Supply separately observed `holdout` rows at different ticks. The solver only receives training keys; changing a holdout coordinate changes acceptance, not the controls. The requested period must correspond to 3–3600 whole presentation frames. `tick_hz` and `fps` are deliberately separate. `limits` optionally gates maximum speed and acceleration of BOTH tracks; use physically meaningful limits for your machinery. Unspecified limits are reported as not requested.

The six coordinates share a nonuniform periodic spline system enforcing position, velocity and acceleration agreement at every knot. Cubics may **overshoot** the observed envelope, unlike linear segments. For each segment, speed extrema are evaluated at endpoints and internal roots of the cubic derivative of squared speed. Acceleration's norm is convex on each segment and peaks at an endpoint. These are kinematic bounds, not collision clearance or force limits. The reported linear acceleration jump compares one-sided segment accelerations only; velocity jumps mean the linear curve still has impulses at those knots.

The clock carries an integer remainder of nanoseconds × tick frequency; replay checks every emitted tick over two cycles. Trigger edges are in `(old_tick, new_tick]`; a zero-phase event occurs on wrap, never at startup. Jittered playback includes explicit suspension and restoring a serialized tick/remainder into the **same** timeline. Delays above one second must be declared paused or split by the host; there is no silent debt truncation. Hash equality compares runs on the same runtime, not different architectures.

## Apply one verified track to an existing scene

`apply_track(obj, controls, track="platform_m", *, relative=True, frame_start=1.0)` runs inside Blender. Use a private derivative and an existing unparented, unanimated, unconstrained named object with no delta location. In relative mode the object's static starting location is preserved; both absolute and relative modes key only its three location channels. Children follow the object normally. Other transforms, camera, materials, environment and scene playback range are not overwritten. An object with an existing action, drivers or NLA is refused rather than overwritten. The caller chooses whether and where to save. Scene FPS must match and one Blender unit must equal one meter.

~~~python
import bpy, hashlib, json
from pathlib import Path
from studio3d.tech_dynamics import apply_track

job = Path(".../lift-check")  # fresh job made above
report = json.loads((job / "report.json").read_text())
raw = (job / "controls.json").read_bytes()
if report["status"] != "pass" or hashlib.sha256(raw).hexdigest() != report["controls_sha256"]:
    raise ValueError("unverified controls")
controls = json.loads(raw)
result = apply_track(bpy.data.objects["Elevator carriage"], controls)
# Verify evaluated transforms after reopening YOUR derivative; do not reuse the reference scene's result.
~~~

Portable interface: `controls.format == "studio3d.cubic-tracks/v1"`. Each `segments[i]` contains four `ticks` and four 6-component rows in `m`: platform XYZ, then camera XYZ. For each segment the two inner time controls are one-third and two-thirds of the interval, so normalized time and Bezier parameter agree. For absolute playback use the corresponding XYZ as-is. Relative playback subtracts its first XYZ and adds the target's original XYZ to **all** control rows. Frame = `frame_start + tick * fps/tick_hz`; the final curve key is a virtual duplicate. For initial frame 1 and period N presentation frames, play 1..N inclusive, not N+1. Event markers on the Blender timeline are rounded for display; exact ticks are in JSON and in the marker names. This helper adds neither tracking nor a camera lens change.

## Verified evidence and limits

Both synthetic fixtures were generated from independent analytic motions. The gantry has a different path, second harmonic, cadence, knot placement and trigger sequence. Positions between the provided held-out times (including real-world motion) are not ground truth.

| Actual reopened result | [Lift](../examples/tech_dynamics/evidence/lift/report.json) | [Gantry](../examples/tech_dynamics/evidence/gantry/report.json) |
|---|---:|---:|
| Presentation range, seconds | 120 frames, 4 s | 75 frames, 3 s |
| Withheld observation times | 9 | 12 |
| Platform maximum held-out error, linear → cubic | 81.51 → 2.23 mm | 101.53 → 7.69 mm |
| Camera maximum held-out error, linear → cubic | 76.20 → 2.17 mm | 56.18 → 2.54 mm |
| Worst camera/platform seam velocity jump, linear → cubic | 0.906 → <1e-12 m/s | 0.887 → <1e-12 m/s |
| Two-cycle replay ticks, same trace and events | 960 | 600 |
| Reopened transforms sampled | 246 times | 161 times |
| Maximum Blender-vs-solver position error (either track) | <0.0007 mm | <0.0005 mm |
| Platform maximum speed / acceleration | 1.414 m/s / 2.346 m/s² | 2.256 m/s / 7.976 m/s² |
| Start / virtual-end decoded linear RGB MAE | 0 | 0 |

Nine automated tests include perturbed held-out targets, excessively tight motion limits, corrupted Bezier timing/tangents, invalid samples, dense independent extremum checks, event wrap and invalid suspensions. The opt-in Blender test also binds the accepted track to an existing mesh at a different initial world location, checks an interior native pose and unrelated objects, then verifies that a second application refuses the animated target.

~~~powershell
$env:STUDIO3D_DYNAMICS_TEST_NATIVE="1"
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_tech_dynamics.py -v
~~~

No gameplay controller, rigid body, collision, sensor noise model, footage decoding, audio, real-time frame budget, complete encoded loop, artistic acceptance, or general engine parity was tested here. The projected-center and orientation checks apply to the sampled native tracking camera, not to an arbitrary production shot; do not use this particular tracking constraint for a vertical sightline.
