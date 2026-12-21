# Calibrate depth of field from measured points

Use this diagnostic when focus or aperture, rather than exposure or material response, is the suspected error. It fits **focus distance** and **f-number** jointly without changing a scene. It does not determine where a cinematographer should focus from an uncalibrated beauty image.

## Run a saved observation packet

From a provisioned checkout, using its Python environment:

~~~powershell
python -B -m studio3d.tech_optics examples/tech_optics/native-request.json
python -B -m unittest discover -s tests -p test_tech_optics.py -v
~~~

The callable is `studio3d.tech_optics.diagnose(request: dict) -> dict`; the Draft 2020-12 contract is `schemas/tech-optics.v1.json`. It consumes values, not paths; no Blender, file writes, network access or optional dependencies are needed for inference. The direct module prints JSON; exit 2 means malformed input. A valid but unsuitable observation set yields a decision, not an exception.

1. Lock camera pose, focal length, active sensor fit, pixel aspect, render resolution/crop, shutter, lens shift, geometry, seed policy and color pipeline. Use perspective projection, square pixels, a circular isotropic aperture and no motion blur, bloom, denoising, cat-eye vignetting, sensor clipping or pixel resampling. See the fixture for specific settings.
2. Supply optical focal length in mm and calibrated focal length in pixels at **the measurement resolution**. For a horizontal-fit unscaled square-pixel camera, `focal_px = width_px * focal_mm / sensor_width_mm`. Depths and focus are **camera-axis metres**, not Euclidean range to an off-axis emitter.
3. Use isolated, bright, planar pin targets on an otherwise black background. Record a registered pinhole control (DOF off) to subtract the finite target radius and pixel-filter spread. Read unclipped scene-linear luminance, not sRGB/AgX preview values. `measure_psf(sharp_patch, blurred_patch)` returns a disk-equivalent pixel diameter using the change in second central moments. Its border-energy, centroid-shift and anisotropy checks can reject incompatible patches. They do not prove background subtraction, absence of aberrations, true pupil shape or lack of tone mapping.
4. Preregister training and hold-out IDs/depths and choose an uncertainty tolerance in pixels from detector repeatability. Provide at least two distinct **resolved** training depths on each side of the estimated focus. On each side the fitted blur must vary by at least twice the tolerance. Hold out at least one resolved depth on either side. Use independent observations, not copies or extra crops of one target. IDs and depths must not repeat. Four training observations leaves no outlier allowance.
5. Inspect each held-out result, not just its mean. Only `recommended` has non-null `recommended_settings`. Apply those two values to a copy in native units and rerender separate validation probes, preferably with a second sample seed. Preserve the original. `unchanged` means insufficient improvement; `rejected` means a protected target missed tolerance; `insufficient_evidence` means the observations cannot support the decision. No outcome is artistic approval.

## Measurement model

For axial depth z, focus distance s, pupil diameter f/N and intrinsics fx, a thin ray camera predicts blur diameter `(f_mm/1000)*fx/N * abs(1/z - 1/s)` pixels. Unlike a physical lens extension model, this assumes fixed intrinsics and no focus breathing. It is not suitable for macro photography, lens distortion estimation, unknown real-world camera intrinsics, anamorphic bokeh, nonuniform or polygonal pupils or arbitrary textured images. Under a uniform disk the covariance trace is diameter squared divided by eight; independent image-filter and pin-target variance cancel in registered sharp/blurred differences. All metrics are conditional on that model.

Training searches signed two-depth slope/intercept hypotheses, then refits consensus in reciprocal depth. At least 75% of training observations must agree within tolerance. Held-out data is **not** used to estimate the parameters. A recommendation requires a two-sided protected set, every protected error within tolerance, and mean gain above tolerance; it is not a universal optical model or proof of improved realism.

## Apply in an editable Blender derivative

Open a trusted source with automatic script execution disabled. Inside Blender's Python runtime:

~~~python
from studio3d.tech_optics import apply_native_dof, diagnose

report = diagnose(request)
change = apply_native_dof(scene, scene.camera, request, report)
# Only after reviewing the readback: save to a new path, never the source path.
~~~

The helper recomputes the report against its original request, including the held-out result. It checks the live lens against the calibrated intrinsics and the original focus and f-number. The supported native profile is one local, single-user perspective camera with explicit horizontal or vertical sensor fit; fixed manual DOF; circular aperture; one metre per Blender unit; Cycles at 100% square-pixel resolution; no lens shift, render border, multiview or motion blur. For vertical fit use height and sensor height in the focal-pixel calculation. Default `AUTO` sensor fit is intentionally refused; the helper never changes it or the camera pose.

`apply_native_dof` modifies only `dof.focus_distance` and `dof.aperture_fstop`, reads back both values, and restores both if the application or readback fails. It does not save, open or overwrite files, and `persisted` is always false. The caller must verify the camera, geometry, frame and measurement provenance, save a **fresh** derivative, and reopen/render that file before claiming a result. A numerical recommendation cannot establish that the inputs came from the selected camera.

~~~powershell
blender -b --factory-startup --disable-autoexec -t 2 --python-exit-code 1 -P examples/tech_optics/native_apply_check.py -- .work/optics-apply-check
~~~

The zero-render regression saves and reopens separate source and corrected Blender files. It checks the source hash, the native DOF readback and protected scene state. Stale baseline, mismatched intrinsics, camera animation, tampered report and held-out failure are rejected; a forced post-write verification error tests restoration of both properties.

## Reproduce the native evidence

In a **new** output directory, from a shell with Blender on PATH:

~~~powershell
blender -b --factory-startup --disable-autoexec -t 2 --python-exit-code 1 -P examples/tech_optics/native_probe.py -- .work/optics-reproduction
~~~

The drill creates a synthetic nine-dot scene. It renders a pinhole control, a target, the original settings and the proposed settings as linear OpenEXR plates (256 x 144, Cycles CPU, two threads, 192 samples). It saves the measured request, diagnostic report, native application readback and actual capture-to-capture validation. The proposed render uses the guarded helper above and a new sample seed. This drill refuses an existing output directory and never opens or saves a .blend. No images, assets, models or packages are downloaded.

On Blender 5.2.2 LTS, the recovered values were **1.24075 m / f1.71491** vs a native target of **1.24 m / f1.70**. Baseline was 2.4 m / f3.6. Actual held-out diameter MAE (three distinct depths) dropped from **3.87539 px to 0.04385 px**; maximum corrected error was 0.12288 px against a 0.60 px acceptance tolerance. These are errors on synthetic calibration pins, not a beauty score, generalization to a real lens, or GPU timing. The original trial refused the factory world's nonblack floor instead of returning a spurious measurement; the tested generator explicitly sets world emission strength to zero. See `examples/tech_optics/native-validation.json` for individual native measurements and seeds.

Definitions, source and scene geometry in this drill are first-party synthetic; no third-party textures or photographs.
