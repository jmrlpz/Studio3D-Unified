---
name: character-realism
description: Improve human or creature anatomy, skin, eyes, hair, clothing, animation and character visual fidelity.
---

# Character realism

For feature residuals use `pdev.py inspect` with matched views + paired landmarks. See the coordinator for paths. If unavailable, review anatomy manually.

Use references with appropriate rights; preserve requested character identity. Start with correct proportions, bone landmarks, silhouette and anatomy. Prefer professionally rigged assets or scans to low-quality generated topology. Ensure clean deformation topology and proper skin weights at shoulder, elbow, wrist, hip and face.

Calibrate skin texture and subsurface response; avoid uniform waxiness. Eyes need believable corneal highlights, tear line, iris depth and gaze convergence. Hair needs believable strand or card density and roughness; cloth needs thickness, seams, weave and gravity-driven folds. Avoid excessive smoothing and duplicated texture patterns.

Validate animation in neutral pose and moving shots: foot contacts, center of mass, weight shifts, blink, lip sync and gaze. Use IK/contact corrections and appropriate facial rigs. Preserve readable expression, gameplay hitboxes, performance and accessibility. Evaluate LOD transitions and skin/hair cost on target hardware. Compare actual frames against references, not merely mesh statistics.
