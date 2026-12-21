# Photographic lighting: put the reflection where it describes the form

An editable native light and a matched crop are the default. Use the reflection-strip calculation only after choosing a photographically meaningful surface: a satin shoulder to describe curvature, a worn rim to reveal tooling, or a glass label that must stay readable. A lower radiometric error or brighter beauty image does not establish that the landmark is visible.

## Transfer from prior work

The prior strongest native bridge was inspected in its sealed Blender file with script execution disabled. The file (SHA-256 665bf1cb19897ef55a15520b6b06c0b394cf0cdd638380e48ee3055054cd5fda) reopened in AgX at EV 0 with one directed Sun named "Daylight over left shoulder," 2.92 power, plus a neutral world. The source (SHA-256 0ff357a123d3bac088bffbb72b8a40c49b66e50205a984b3c0fc38d79298e723) declares an 8.2-degree disc and describes grazing the front and left spring. Its authored arch barrel, silhouette and chipped joints make the soft directional transition useful; brightness alone did not create them. Prior blinded readers still saw coarse joints and a failed common held-out composition. This is an observational transfer from one historical native file, not evidence of an optimal sun value or transferable headline winner.

The historical 6.3-associated A/B packet was examined as visual evidence, not model attribution. In Studio3D-Benchmarks/controller/AB/review, the stem board (SHA-256 7f2ae6205d2ad96251c98c79740d3527e0b0a87c8dccb9652807941ffd7b97f) shows a broad source reflection separating an identity-defining valley from the bright shoulder; the skin crop shows the trade-off between bright white source shape and the lenticels it covers; the contact crop anchors the subject with coherent shaded support. There is no defensible global photography score from those crops, nor a reason to copy a material graph. The actionable lesson is to inspect whether a particular reflection obscures an identifying mark or describes a surface and retain the support shadow.

## One small advisory

Use studio3d.reflection_strip.plan or the equally shaped module CLI. The request is a version-1 JSON object: surface_point, surface_normal, eye, major_axis are finite world-space 3-vectors; distance_m is the chosen source-center standoff; short_deg and long_deg describe the rectangle's angular extents at the witness. The result is position, local XYZ basis, and source dimensions. In Blender turn the basis columns into a matrix and aim local -Z at the witness; set the size and size_y on a native area lamp. Artist controls watts, color, placement alternatives and grade. The helper doesn't open a project, constrain native authoring, set exposure, or decide a lighting rig.

An optional --protect array contains rows of id, eye, surface_point and surface_normal. These are known or authored protected mirror samples, one or more for each camera. A finite center ray inside the calculated source rectangle is a warning that a mark may fall under glare. In the new fixture we also evaluated existing native lamps with their live transforms. A missed center ray is not proof of legibility: roughness, secondary interreflection, lens flare, coating, glass transmission, shadowing, nonplanarity and actual exposure still require inspection. Multiple layers can add another offset image. Closest-grazing or extreme back-facing samples refuse. The workflow leaves every authored surface and other scene setting editable and calls no outside package.

~~~powershell
python -B -m studio3d.reflection_strip REQUEST.json --protect WITNESSES.json
python -B -m unittest discover -s tests -p test_reflection_strip.py
blender -b --factory-startup --disable-autoexec -t 2 --python-exit-code 1 -P examples/tech_optics/compass_lighting.py -- NEW-TRIAL
python -B examples/tech_optics/compass_review.py NEW-TRIAL
blender -b --factory-startup --disable-autoexec -t 2 --python-exit-code 1 -P examples/tech_optics/compass_readback.py -- NEW-TRIAL
blender -b --factory-startup --disable-autoexec -t 2 --python-exit-code 1 -P examples/tech_optics/compass_refine.py -- NEW-TRIAL NEW-REFINEMENT
~~~

Blender 5.2.2 CPU, two threads, 432 x 324, 72 samples, common AgX + EV 0.15, identical three cameras per comparison. Original lighting and geometry are purpose-built native, not an independent author baseline. Brass/chamfer, painted blue dial, glass, leather, thread and scale marks are editable. First draft yields a warm edge in the hero, but no clearing of the bright rectangular glare. Re-aiming the key alone is not enough; the alternative must be judged against all three actual renders and never promote a single matched shot over the alternate.

Scope: one authored material-rich look, not equivalent to independent native-vs-framework model capability, an exposure solver, general ray tracing or empirical camera optics. CPU time taken from native log only; no independent art score, GPU metric, token count, or external MCP execution is claimed. Retain the first trial and negative case rather than replacing their evidence.

## Actual correction and refusal case

The compass's original right/left bright reflection looked like a key-light problem. The key-only strip produced the intended warm metal edge but barely changed the white shape on the hero glass; it also added a solid white slab on the previously readable alternate. Failure preserved. A native source at the wrong angle matters more than a valid local calculation.

We sampled 185 flat-glass points per camera and projected ideal reflected rays onto every actual native area source. The original key and fill did not intersect these rays. The original shoulder light intersected 62 hero, 76 close and zero alternate rays. We chose another bevel target for the strip and re-aimed the shoulder; all three lamps then had zero ideal intersections at the sampled points in every view. No watts, grade, geometry or camera were tuned. Actual renders, not the zero counts, validate the image improvements.

| Camera | Native broad setup | First key-only strip | Refined two-light interpretation |
| --- | ---: | ---: | ---: |
| Hero bright area of glass | 34.86% | 33.63% | 0.13% |
| Close bright area of glass | 43.23% | 42.99% | 0.06% |
| Alternate bright area of glass | 1.12% | 17.67% | 0.44% |

Bright-area fraction is the share of camera-projected glass interior above .78 in fixed encoded AgX luma, a diagnostic chosen to track the visible off-white rectangles. It is not sensor clipping, raw scene luminance, an acceptance threshold or a perceived material score. In the deliberate risk case, aiming the same strip at the glass pushed the hero bright-area fraction to 66.07%, confidently obscuring the dial. The refined hero reveals the W, N and dial markings, and the close view shows index ticks and machining. The subtler alternate retains a metal highlight without the white block. The finish remains synthetic and there is no claim of photograph parity; during review the uniform stitching and stylized type also read as authored. The refined grade and common camera view did not compensate for a problem that needed light placement.

Evidence: Studio3D-Benchmarks/Native-Surpassing-Quality/optics, compass-cycle-01 (7 actual native PNG/EXR renders, editable native/strip/glare and readback) and compass-refinement-01 (3 corrected PNG/EXR, native-strip-refined.png, mirror-risk.json, refinement-comparison.json, and reopened compass-refined.blend). Broader renderer elapsed totals were 219.509 s and 87.314 s summed native capture wall, including save, as a descriptive run not a compute speedup. Original SHA-256 2a7b7986b9045560a5ab038dfbc044458a374608ab24caca117fc7cb26d8e9d2, retained unchanged; corrected native SHA-256 875385978424c415e5b761a9563f6e6960922dbd0487b9d463c9c946b071d227 and matched comparison board SHA-256 c857a97ed92b5df7c6f625823916ba875a6c7ca4d510e83f6f65ee327a23ac86. Combined optics lane evidence is about 22.4 MB, not duplicated in Git.

For a comparable board and metrics after reopening both, run python -B examples/tech_optics/compass_refinement_review.py NEW-TRIAL NEW-REFINEMENT. For a no-Blender smoke, use examples/tech_optics/reflection-strip-request.json and --protect examples/tech_optics/reflection-protected-rays.json: the planned bevel intentionally intersects while the center glass rays in the hero and alternate miss. In prior scene authoring, place/shape/review before broad computational fitting. If geometry or normals aren't known, use native isolated-lamp draft renders and direct visual inspection instead of inventing calibrated witnesses.
