---
name: studio3d-illumination
description: Diagnose lighting, color management, fog, foliage and atmospheric depth.
---

Lock exposure and the view transform. Test gray, highlight clipping and key direction before grading. Compare depth ordering with extinction, then animate foliage to separate overdraw from unstable shading.

## Inputs and limits

Scene units, camera, gray reference and light directions. Exclude intentional graphic flattening from physical extinction checks.

## Procedure

Set a broad key, plausible bounce and contact. Double source diameter at fixed distance for a softer penumbra. Compare direct and indirect passes when available. Evaluate luminance in linear light. For homogeneous fog with distance d, blend surface radiance with airlight at transmittance exp(−density·d). Apply once before tone mapping. Scatter plants by slope, root depth, moisture and exclusion bands. Vary age and local density. Pin roots and apply phase-coherent gusts along height. Inspect sky holes at distance.

| Symptom | Discriminating test | Next move |
|---|---|---|
| Farther surface clearer | Compare equal-density ray lengths | Remove duplicate fog or depth reversal |
| Chalky highlights | Inspect linear gray and clipped fraction | Correct source energy or exposure |
| Leaves swim | Freeze wind, then freeze camera | Check root weights or alpha mip coverage |

## Failure drill and recovery

Run from a provisioned Studio3D source directory. Choose a fresh output folder on repeat runs.

```powershell
.\studio3d.ps1 benchmark --suite knowledge --out "projects\illumination drill"
```

Reversed fog ordering, clipped highlights, floating roots. Check knowledge.json. Restore exposure and scattering seed together before evaluating changes.

Studio3D analytic probes. No volumetric solver or plant generator.
