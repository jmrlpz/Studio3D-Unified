---
name: studio3d-surfaces
description: Diagnose UV baking, PBR material channels, shader math and plastic-looking stone.
---

Check scale, bevels and normal strength before roughness noise. For glTF ORM use linear occlusion R, roughness G and metallic B. Compare the same material under broad and grazing light at two distances.

## Inputs and limits

UV scale, map semantics, author rights, normal orientation, target mip and exporter settings. Skip ORM assumptions on custom shaders until channel semantics are known.

## Procedure

Measure texels per metre as texture width times UV length over world length along each principal direction. Mark seams on hidden or sharp edges. For a required two-texel margin at mip 3 reserve sixteen base texels. Bake from a tested cage with matched triangles and tangent basis. Decode base color as sRGB, data as linear. Clamp square-root inputs and protect near-zero divisions with signed epsilon. Inspect real shader outputs before display encoding. Use explicit thickness for transmissive edges. Compare seams in the GLB and distant LOD.

| Symptom | Discriminating test | Next move |
|---|---|---|
| Stone looks plastic | Roughness reads like metal | Decode G as data and verify packing |
| Hard black points | Probe NaN and infinity before color conversion | Bound domain before adding light |
| Detail crawls | Compare mip and UV derivatives | Back off normal amplitude and restore filtered mip chain |

## Failure drill and recovery

For missing moving reflections try studio3d finish --request Finish.v1.json --out NEW --dry-run. Use numbered RGBA images or aligned masks. With no trusted project, omit source and hold to measure only. For an editable local slot, keep independent frames for veto and check selected.blend against comparison strips. A material change cannot recover incorrect lighting geometry. See docs/FINISH.md.

Run from a provisioned Studio3D source directory. Choose a fresh output folder on repeat runs.

```powershell
.\studio3d.ps1 benchmark --suite visual --out "projects\surfaces drill"
```

Swapped G/B and negative square root. Compare visual/difference.png and both repaired light angles. Recover original material if microdetail shimmers or masks a scale error.

glTF 2.0 metallic-roughness. GPU sample fixture tests channel and finite probes. UV baking remains manual.
