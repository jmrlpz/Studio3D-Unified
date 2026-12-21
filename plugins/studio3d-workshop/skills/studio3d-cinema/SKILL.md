---
name: studio3d-cinema
description: Design camera animation, loop seams, synchronized sound and encoded delivery.
---

Sample N frames from 0 through N−1. Compare virtual N with 0 and both adjacent velocity vectors across the wrap. Inspect two decoded cycles and measure audio onset against the visible event.

## Inputs and limits

Frame rate, shot beats, focus distance, lens, shutter, prop trajectory and event clock. Exclude intended cuts from continuous-motion thresholds.

## Procedure

Stage entry, reveal and settle against silhouette and occlusion tests. Track anchor projection and headroom at every sample. Check velocity and acceleration in world space before adding blur. Exposure time equals shutter angle divided by 360 times frame rate. Tie spatial attenuation to a bounded distance and smooth gain changes. Map events to round(t·sample_rate). Check peak and loop phase after decoding. Allow silence only when requested. For visible seams inspect particles, simulation history, auto exposure and audio phase even when the endpoint images match.

| Symptom | Discriminating test | Next move |
|---|---|---|
| One-frame pause | Last frame equals first | Remove duplicate endpoint and export again |
| Pose matches but motion kicks | Compare wrap velocities | Refit cyclic tangents |
| Cue late | Decode and measure onset | Correct timestamp mapping before trimming |

## Failure drill and recovery

Run from a provisioned Studio3D source directory. Choose a fresh output folder on repeat runs.

```powershell
.\studio3d.ps1 benchmark --suite film --out "projects\cinema drill"
```

Duplicated endpoint, reversed tangent, late and missing cues. Inspect film/film.json, film/seam.png and film/two-cycles.mp4. Restore last locked path on protected framing loss.

Studio3D 30 Hz sample fixture, FFmpeg, 48 kHz mono. No spatial mixer or simulated motion blur in this fixture.

For known intrinsics and 3D landmarks use python -B pdev.py pose FILE --out NEW, then native align on a trusted copy. Hold out landmarks. Excursions above 3 pixels block camera creation. Use clip for uncalibrated motion hypotheses.
