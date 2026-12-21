# Whole-footprint support and soil cover

This native Blender tool distinguishes a rigid foot that must **rest on top** of its substrate from a grade surface that deliberately **covers** a low plinth. A center snap or a good-looking orthographic view is not proof of either. The implementation measures the complete projected footprint against clipped terrain triangles (not sampled center/corners). Triangle planes are affine after projection, so extrema occur at exact clipped polygon vertices. Reports include signed min/max, locations on edge or interior, overlap/missing support, threshold area, and diagnostic center, corner, and origin offsets. All distances are metres and areas square metres unless noted otherwise.

```python
from studio3d.tech_support import audit_planar_support, correct_planar_support
from studio3d.tech_support import audit_graded_bed, correct_graded_bed

foot = {"base_vertices": [0, 1, 2, 3], "max_float_m": .005,
        "max_embed_m": .001, "max_translation_m": .05}
report = audit_planar_support(terrain, prop, foot)

bed = {"min_cover_m": .02, "embed_m": .001, "max_lower_m": .20, "max_fill_m": .30}
report = audit_graded_bed(soil, plinth, bed)
verified = correct_graded_bed(soil, plinth, bed, attached=(brass_reveal,))
```

Run inside a trusted Blender scene or through the integration specimen's fixed support mode. When using these functions directly, run from source and save to a fresh derivation if you want to preserve the current state. Camera/render settings and any unrelated objects are left untouched. Corrections are explicitly requested and verified after native reevaluation; unsuitable geometry is reported or refused, not silently adjusted.

## Fit policy

- **Rigid foot:** Select ordered native vertex indices defining a convex planar load-bearing base. Positive gap means the bottom is above supporting terrain; negative means penetration. The algorithm finds a bounded vertical-only correction when all XY is supported and raising/lowering to contact does not exceed the allowed air gap across the footprint. It does not move, tilt, or deform a foot to hide an interior ridge. A noncentral object origin is recorded separately from the physical base; no need to change it. Static single-layer upward surfaces only.
- **Graded cover:** Inspect cover as soil top **minus** flat plate top; negative means the solid plinth pokes above the terrain grade. A suitable open grade may be patched by lowering the plate as little as needed for specified minimum cover, then making an editable soil volume using the unchanged top and vertical perimeter. The new bottom intentionally penetrates the support by the measured embed, with no basal air gap. Selected attached objects move along with the plinth; unrelated objects are protected. The soil base report reverses sign: positive `soil_base.min_gap_m` is the overlap of plinth top above soil bottom. Closed beds are audited, not automatically reshaped, and repeated successful correction is a no-op.
- **A real flat plate is required:** The plinth support is measured from the evaluated native geometry, including bevels, not the nominal box extents. The convex soil must be fully over its flat highest plateau. By default the top is the unique evaluated horizontal top face; explicitly specify `plinth_top_indices` (ordered evaluated vertex indices) for split coplanar plate tops. Large setbacks or overhangs, clipped/coplanar layers, unsupported holes, incomplete coverage, positive gaps after correction, or requests outside the bounded translation/fill depth are not covered.
- **Limits:** One layer of consistently wound upward triangles; horizontal load-bearing plate; open top disk with a single convex boundary (up to 256 footprint vertices); correction of undeformed, unconstrained, unparented assemblies only. A graded top can be non-planar. The rigid-foot comparison plane can incline; vertical traces cannot check undercuts or arbitrary collisions. Layered roofs, rocks embedded in soil by art direction, volume friction, drainage, live physics and subsurface morphology are outside the operator. Micrometric geometry should be rescaled, given the 2 µm native positional tolerance and bounded area checks.

## Pre-study verification

The actual original native specimen had 6.603 m² of visible graded surface, but a bevelled plinth cut across it. A measurement of the saved geometry found signed cover from **−71.700 mm to +113.080 mm**, with **30.224%** of the bed exposed and **49.296%** below 20 mm prescribed cover. The operator lowered the plinth and the explicitly named front brass reveal **91.702 mm**, left all four original grade vertices and 15 other object transforms unchanged, and converted the open plane to a manifold soil volume. In the derivative, minimum cover is **20.002 mm**, exposed area is **zero**, and the uniform intentional overlap is **1.000 mm**. No render or photographic judgment follows from this test.

The native controls additionally demonstrated that a 100 mm interior ridge can be invisible to all four corners and the center. The operator identified the interior conflict and refused to raise the foot over it, since doing so would suspend the outer footprint. The separate rigid flat control verified a 40 mm drop onto support.

```powershell
python -B -m unittest discover -s tests -p test_tech_support.py -v
blender --factory-startup --disable-autoexec --background --threads 2 --python-exit-code 1 --python examples/tech_environment/test_support_native.py -- --out NEW_CONTROLS
blender --factory-startup --disable-autoexec --background TRUSTED-ORIGINAL.blend --threads 2 --python-exit-code 1 --python examples/tech_environment/check_support_native.py -- --out NEW_DERIVATIVE --attachment "Front brass reveal"
```
