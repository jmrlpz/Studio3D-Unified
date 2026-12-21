---
name: studio3d-identity
description: Match art direction, signed gaze, camera projection and 3D identity to a registered reference.
---

Lock projection, handedness and intent before shape fitting. For identity or gaze drift, compare an unlit silhouette, then signed facial anchors, then a withheld oblique view. Preserve text and the control lighting.

## Inputs and limits

An approved front view, native dimensions, mask, normalized landmarks and protected regions. Mark unknown depth inferred. Separate mood and palette preferences from identity locks. Skip numeric scoring for ambiguous alignment.

## Procedure

Mark the horizon from two line families. Extend parallel edges to vanishing points. With square pixels and known principal point c, perpendicular vanishing points u and v imply f² = −(u−c)·(v−c). Reject nonpositive solutions. Record field of view and camera height. Use orthographic projection only when parallelism is intended. Freeze one registration for every revision. Record screen right as +x and image down as +y. Character right can project left. Measure each landmark against target bounding-box diagonal.

| Symptom | Discriminating test | Next move |
|---|---|---|
| Mask misses brow or beard | Camera locked and parallax consistent | Move primary form before shading |
| Mask passes but expression changes | Compare brow slope, lens spacing, grin endpoints and smoke curl | Adjust internal occlusion or value contrast |
| Companion alone faces out | Nose minus head centre has wrong sign | Rotate its parent only, recheck gaze, cord and mouth |

## Failure drill and recovery

Run from a provisioned Studio3D source directory. Choose a fresh output folder on repeat runs.

```powershell
.\studio3d.ps1 benchmark --suite visual --out "projects\identity drill"
```

Shifted owl ear and reversed companion. Check visual/failed/overlay.png and visual/fixed-oblique.png. Restore the previous transform on any protected drift.

The owl exercise uses three orthographic cameras.

For an open vessel on a plain background use `studio3d trace --image FRONT --height-m METRES --out NEW --dry-run`. Omit the last flag to create an editable shell. Use a right view with --side when available. Treat the hidden depth, wall and material as hypotheses. Use native construction for lids, handles or asymmetric forms.

Fit a single closed upright surface with studio3d fit. Start with --dry-run and a request matching schemas/Fit.v1.json. Use only calibrated level orthographic views for deformation. Reserve another camera in controls, inspect the full scene afterward and preserve the source. For masks without calibrated cameras use register for measurement only.
