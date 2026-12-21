---
name: studio3d-movement
description: Check rigging, characters, deformation, gaze and prop contact.
---

Lock rest matrices, joint limits, foot contacts and prop sockets. Audit normalized weights, then inspect extreme poses and planted intervals in world coordinates. Use signed eye-to-target direction.

## Inputs and limits

Rest and evaluated poses, skin weights, contact intervals, target transform and timebase. Exclude deliberate slides and free-flight phases.

## Procedure

Normalize nonnegative influences per vertex. Isolate twist into distributed forearm joints. Inspect shoulder volume in a raised pose and add corrective shapes driven by joint angle. Compare lip and eyelid landmarks across blinking. For planted samples project foot displacement onto the tangent plane. Compare world socket times local attachment against the prop world matrix. Check fast wrist rotation for interpolation errors.

| Symptom | Discriminating test | Next move |
|---|---|---|
| Foot skates | Compare planted world displacement to root motion | Re-solve IK target in world space |
| Elbow collapses | Check weights then bend limit | Repaint and drive corrective shape |
| Prop jumps | Compare socket relative pose across parenting change | Preserve inverse transform |

## Failure drill and recovery

For a short rendered clip with flicker try studio3d continuity --clip PREVIEW.mp4 --out NEW. Inspect events.png and the zero-based peak in timeline.json. A high local impulse can come from occlusion or highlights. Use --basic for the raw comparison without OpenCV.

Run from a provisioned Studio3D source directory. Choose a fresh output folder on repeat runs.

```powershell
.\studio3d.ps1 benchmark --suite knowledge --out "projects\movement drill"
```

Unnormalized weights, excessive joint rotation and moving planted foot. Inspect knowledge.json and restore rest transforms before changing constraints.

Analytic pose checks in metres and degrees. No automatic character rigging.
