# Calibrated edits in Blender

## Fit an upright surface and its material

Use this for an isolated static mesh with a meaningful local vertical axis. Supply level orthographic cameras looking in independent directions, preferably front and side. Apply transforms, remove constraints and turn depth of field off. Use metre scale, one user, an outward closed mesh, a single Principled material and matched subdivision. Geometry can be asymmetric. Other deformers and existing shape keys need a new derivative or manual authoring first.

This included exercise uses a turned vessel. Run from the source directory with a fresh output name. Replace the Blender path if needed.

~~~powershell
rtk proxy "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" -b --factory-startup --disable-autoexec --python-exit-code 3 -P examples/vessel.py -- projects/Calibration
rtk proxy .\studio3d.cmd fit --request projects/Calibration/capture.json --out projects/Calibration/target
rtk proxy .\studio3d.cmd fit --request projects/Calibration/solve.json --out projects/Calibration/fit --dry-run
rtk proxy .\studio3d.cmd fit --request projects/Calibration/solve.json --out projects/Calibration/fit
~~~

For your own work copy the request syntax in audit/vessel/solve.json. Use new project-local files relative to the request directory. The schema is schemas/Fit.v1.json. A capture-only request writes RGBA plates to trial-00. Fitting requires co-registered transparent PNGs with identical framing, optics, light, color management and resolution. The renderer isolates the selected mesh and lights. Transparent materials, shadows from other objects, real photos with unknown camera poses and arbitrary occlusion break these assumptions. If no reliable masks exist, stop and measure the camera or collect more evidence first.

1. Validate inputs and preflight the render cap with --dry-run or MCP fit_plan. The included solve allows twenty renders at 272 square and eight samples. Capture of its three targets is separate. Previews cannot override a production render budget.
2. For each visible height band the solver measures signed center displacement and apparent width in each view. It solves for two lateral shifts from camera right axes, pools radial scale by the median, skips inconsistent bands and smooths between constrained knots. Corrections fade to zero at the chosen region endpoints. It never estimates hidden concavity. An editable shape key keeps the basis. The adapter checks winding, closed edges, evaluated height, gross volume change and nonadjacent face overlaps.
3. Vary roughness on a copied unlinked Principled socket or the labeled microsurface range. Texture frequency edits understand the named Studio3D procedural graph. These are bounded hypotheses. Highlight energy, gradients and interior RGB errors cannot identify a unique BRDF. Check other illumination separately.
4. Reject a per-view silhouette loss over .001, optical loss over .003 or clipping increase above .003. Require mean silhouette gain over .001 or mean optical gain over .0004 for the tested stage. Selection uses the fitting views. A withheld drop above .002 IoU or .003 optical error vetoes the provisional candidate. Inspect control_regression and selected in report.json. When vetoed, after and the comparison sheet still describe the rejected proposal. The original remains unchanged.
5. Repeat the same request to resume. Fingerprints bind source, camera request, references, Blender version and operator code. A changed input or incomplete evidence requires investigation and a new output path. Originals and rejected candidates remain available. Reopen the selected file, inspect lateral contact and run a full-scene test before adoption. The optional Blender sidebar in the photorealism skill's scripts/live.py stores and restores presets A/B and exposes shape keys and applicable scene controls. It registers only in the current session.

## Recover a perspective camera

Use known horizontal focal length in pixels, centered principal point, square pixels and undistorted images. The width and height must be between 64 and 2048. Use a right-handed world in metres and pixel edges from the upper left. Provide at least eight distinct noncoplanar fitting points plus two or more independent checks. See examples/orrery-landmarks.json for the exact structure. Here the known object centers are projected synthetically into the alternate view, rounded to 0.1 px and one tick is displaced 42 px to exercise rejection.

~~~powershell
rtk proxy python -B pdev.py pose examples/orrery-landmarks.json --out projects/Pose
rtk proxy python -B pdev.py native align --scene examples/orrery/workshop.blend --spec projects/Pose/camera.json --out projects/Aligned
~~~

The OpenCV RANSAC and nonlinear refinement stages require at least 70 percent consensus, positive depth and residuals within three pixels on the retained points and held checks. A failed holdout produces no usable camera.json. The independent Blender adapter converts the camera transform to native optics, projects the checks again using Blender and saves a copy plus a diagnostic render. Confirm lens shift, roll, scene scale, relative asset links and visual alignment before production. clip also reports relative two-view hypotheses for textured static scenes. Those hypotheses have no absolute translation scale.
