# Material craft: weathering a copper object

This optional asset is useful for copper conductor under brown oxide and rough gray-green mineral crust. It uses native Cycles-compatible shader nodes only. It does not need a plugin, package, API, training data, scan or generated texture. It is a starting point for authored surfaces, not a generic magic photorealism effect.

## 1. Use the fewest appropriate operations

1. Decide what the substrate is, then why any coating can form where you see it. Establish the material, probable process, real feature scales and expected reflection width. This fixture takes its mechanism from the [Copper Development Association roofing primer](https://www.copper.org/publications/pub_list/pdf/a4037.pdf#page=2) and [architectural copper handbook](https://www.copper.org/publications/pub_list/pdf/A4050-Architectural-Handbook.pdf#page=21); this is qualitative, not spectral or chemical calibration.
2. Start with the direct native shader when you have no observed material fault. Add the layered asset when apparent substrate/overlayer distinction and localized weathering matter. Wrong scalar color space or packed ORM is a different defect: use a channel diagnostic or typed repair, not this asset.
3. Match artwork under useful lighting, then inspect the same geometry under a changed view and at close range. Save modest previews first. Repair the mechanism that explains a visible defect; don't add nodes because a metric went up.

## 2. Apply to a native scene

Prefer **File > Append > Material > Weathered copper | causal layers** from a B .blend. The node group is appended with it. Marked Blender asset can be placed in the user's asset catalog by them if desired. Alternately, inside trusted Blender Python with this directory on sys.path:

~~~python
from layered_copper import make_layered_copper
material = make_layered_copper(aging=.62, detail_scale=1.0, relief=1.0)
# Assign material to the intended mesh slot using local authoring practice.
~~~

| Control | Practical starting point |
|---|---|
| Position in meters | 3D object-local meters with applied object scale and Z along gravity; rotated pieces can use authored gravity-aligned points via position_attribute; use the same length unit as mesh. |
| sd_copper_seam | Optional POINT/FACE Float in [0,1]; high inside actual water traps and joints, low at exposed lips. |
| sd_copper_wear | Optional POINT/FACE Float; high on contact patches, rolled edges or wire-brushed marks, not a global edge detector. |
| sd_copper_exposure | Optional POINT/FACE Float; positive local accumulation/condensation bias, asymmetric if justified. |
| Aging | Coating area threshold, .50–.70 to start; does not alter IOR. |
| Scale / Relief | Tune feature frequency independently from bump amplitude; start at 1.0. |
| Oxide Mask / Patina Mask sockets | Optional scalar review passes; temporarily route to emission or compare a screenshot within the same locked camera. They don't need to be connected in production. |

Baking a layered Blender graph into runtime PBR channels is **not** verified. The file is native editable, not a claim of GLB material parity or temporal stability. Use real displacement or geometry for defects affecting silhouette; neither an attribute nor a bump map changes silhouette. The masks are deliberately authorable; forcing green or brown everywhere without evidence defeats the point.

## 3. Repeat the engineering experiment

From repository root, PowerShell; put all outputs in a new directory outside frozen evidence:

~~~powershell
$blender = 'C:Program FilesBlender FoundationBlender 5.2lender.exe'
$job = 'C:\absolute\path\copper-new'
& $blender -b --factory-startup --disable-autoexec --threads 3 --python-exit-code 3 --python examples/material-craft/experiment.py -- --out "$job\preview" --stage preview
& $blender -b --factory-startup --disable-autoexec --threads 3 --python-exit-code 3 --python examples/material-craft/experiment.py -- --out "$jobinal" --stage final
& $blender -b --factory-startup --disable-autoexec --threads 3 --python-exit-code 3 --python examples/material-craft/experiment.py -- --out "$jobinal" --stage final --transfer
& $blender -b --factory-startup --disable-autoexec --threads 3 --python-exit-code 3 --python examples/material-craft/verify.py -- "$jobinal"
~~~

Both arms were authored by one agent. A is a functional native noise-driven material with three physically meaningful closures; B applies the causal asset through the same three base closure roles with directional structure, artist controls, bounded independent relief, etc. This is a multi-change lookdev comparison; it neither isolates a single knob nor measures an unrestricted person's best native work. See protocol.json for exact controls and assessment. No test file is overwritten by the production recipe.

Native authoring is not a workaround: it owns geometry, light and shader branches. Unified's native audit is optional afterward; it can independently flag mesh integrity and file-map mistakes, but is not a visual judge or a substitute for reading the actual shading graph.