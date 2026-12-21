# Geometry: local mesh correction from registered landmarks

Use this when a ridge, panel corner or local sculpt feature is in the wrong place in more than one calibrated view. Unlike `fit`, the edit is not an upright radial profile and need not be a closed body. The result is an ordinary Blender shape key on the original topology; set its value to zero to remove the entire correction.

## Run the included case

From the checkout in its prepared Python environment (NumPy and Blender required):

```text
python -B -m studio3d.tech_geometry examples/tech_geometry/request.json --out .work/my-panel-fix
python -B -m unittest discover -s tests -p test_tech_geometry.py -v
```

Open `candidate.blend` in the output folder. Select **Curved panel Ã¢â€ â€™ Mesh Data Ã¢â€ â€™ Shape Keys Ã¢â€ â€™ Studio3D local landmarks**. Compare 0 with 1 from **Witness**, then orbit around the two shells. The source is never saved. The operator does not launch a renderer or modify application settings. Only run trusted, self-contained scenes. Do not autoexecute embedded scripts.

For an authored insert/receiver where visible landmarks are not enough, add optional signed join probes. See [the source-backed geometry study and working peg fixture](tech-geometry-study.md).

## One scene with other tools

Start with the supplied native source or append the local target and its three cameras into your own working file. Add the environment, materials, animation and other project elements **before** running the correction. Point `source` to that combined file. Only the named mesh must be a neutral cage. The output is the whole existing project, not a geometry-only export. The native integration drill verified that an independent collection, mesh, node material, camera, and action with the same evaluated transforms at frames 1, 6 and 12 survived the edit and reopen. Subsequent stages must **open the returned candidate** instead of rebuilding factory defaults; preserve the shape key when handing off to them. For other hybrid scenes repeat project-specific preservation checks, including external asset resolution.

## Prepare a real repair

1. Freeze a neutral working cage, frame, scope, camera calibration, aspect and original images. Make a **single-user, static mesh** with no modifiers, constraints, animation or prior shape keys. Keep the rigged/production original. One world unit is one metre. Perspective and orthographic cameras (including shifted lenses) may be mixed; square pixels are required. Use independent camera eyes, not alternate crops from one camera.
2. Paint a vertex group. Weight **1** at target vertices, **0** on seams, protected landmarks, support contact and parts that must not move. Intermediate weights taper the field. Leave at least one vertex at zero. Retain the same mesh indexing throughout. Tighten the zone if a strongly connected surface should be isolated. A large Euclidean radius is not evidence that two shells are connected.
3. Copy [the request](../examples/tech_geometry/request.json). Point `source` to the trusted blend below the request directory; set the object and group exactly. Supply 1Ã¢â‚¬â€œ16 vertex IDs in `anchors`, then label **where those vertices should project** in every camera, in that same order. Coordinates use the registered image edges (left/top = 0; first pixel center = 0.5); specify uncropped width and height. Targets are *not* input vertex projections unless a vertex should stay locked. The operator neither finds correspondences nor checks occlusion. If landmarks are invisible or only one view is usable, don't infer missing depth.
4. Put **2Ã¢â‚¬â€œ8** cameras in `fit` and **1Ã¢â‚¬â€œ4** separately registered cameras in `holdout`. Choose the tolerance and treated region *before* looking at held-out results. Use a surface-distance `radius_m` for falloff and a physical `max_move_m` for refusal, not clipping. A bad calibration or illegal request is not a reason to increase the budget.
5. Run once into a fresh folder. Read `report.json` and `measurements.json` when produced. Accepted output is reopened and checked, including the evaluated mesh at slider 0 and 1. On contradiction the CLI returns 2; no accepted candidate is published. Preserve the refusal, fix the labeled cause, and choose a new output folder. Inspect oblique/wire views, surfaces between anchors, collisions and neighboring parts before promotion.

### What is constrained

Only training pixels are back-projected into native camera rays and intersected by least squares. Poor angular separation is rejected. A geodesic **edge-graph** distance (not a continuous-surface geodesic) drives compact Wendland basis functions. A small interpolation solve honors multiple simultaneous anchors. Zero-weight vertices block propagation; nearby disconnected geometry cannot receive influence. This works on calibrated non-upright, open or closed cages with stable topology.

Training improvement must average at least 0.25 px. No fit/held landmark may get worse by more than 0.05 px or miss the specified absolute bound. Held eyes need at least 8 degrees of angular separation from every training eye at each original feature. Affected local edges must remain within 55Ã¢â‚¬â€œ160% of original length, with no degenerate triangle, severe collapse or local normal reversal. File input, request and output are hashed; checked coordinates and connectivity also have separate digests. These checks are not a collision/intersection, anatomy, visibility, texture, or photographic-realism test. Retopology or a better authored sculpt may be appropriate instead.

### Included evidence

[Before](../examples/tech_geometry/before.png) / [after](../examples/tech_geometry/after.png) are actual 256Ãƒâ€”192, 8-sample, fixed-seed CPU Cycles renders of the same witness view. Both native [source](../examples/tech_geometry/panel.blend) and [editable correction](../examples/tech_geometry/candidate.blend) are included. Original synthetic fixture; no third-party geometry, textures, reference photographs or model run. See the [evidence record](../examples/tech_geometry/evidence.json) and [fixture builder](../examples/tech_geometry/fixture.py).

The two-feature change moved 81 of 338 vertices, left all 169 vertices of the adjacent disconnected shell unchanged, and kept all 96 zero-weight vertices exact. Exact synthetic labels gave near-zero held-out residual; adding 0.24 and 0.18 px noise on two training observations yielded 0.113 and 0.076 px at the untouched witness (before: 4.156 and 4.043 px). Offsetting just one witness label by 9 px rejected the same training solution. Repeated exact runs compared identically by vertex-coordinate hash, not by promising identical serialized Blender bytes. This establishes a usable localized edit under calibrated input, not mesh recovery from arbitrary photographs.

To regenerate the inputs in an empty folder and render either native scene, using the installed Blender executable:
```text
blender -b --factory-startup --disable-autoexec -t 2 --python-exit-code 1 --python examples/tech_geometry/fixture.py -- fixture NEW_INPUT_FOLDER
blender -b --factory-startup --disable-autoexec -t 2 --python-exit-code 1 --python examples/tech_geometry/fixture.py -- capture NATIVE.blend OUTPUT.png
```
