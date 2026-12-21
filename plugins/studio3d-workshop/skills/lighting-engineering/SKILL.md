---
name: lighting-engineering
description: Improve global illumination, shadows, reflections, exposure and realistic indoor or outdoor lighting.
---

# Lighting engineering

For controlled exposure sweep use `pdev.py native cycle` with scene and one exposure target. See the coordinator for paths. If unavailable, lock display transform and bracket manually.

Match reference light direction, softness, color temperature, contrast and bounce. Work in scene-linear space with a consistent display transform. Lock exposure, white balance, camera and time for comparisons. Establish a key light and environment, then add motivated practical sources rather than arbitrary fill lights.

Select engine-native GI (dynamic, baked, probes or hybrid) based on movement, hardware and scene. For dynamic GI inspect light leaks, thin walls, coverage and temporal response; for baked GI verify UVs, density, bake convergence and dynamic object probe coverage. Use actual shadow maps/ray tracing or contact techniques for grounded objects; tune bias and resolution to avoid acne, peter-panning and aliasing. Do not multiply AO excessively into direct light. Reflections must include off-screen information where needed (probe, planar, ray traced); SSR alone cannot reflect invisible objects.

Validate with neutral diffuse and chrome reference objects, shadowed corners, grazing highlights, exposure changes and moving light tests. Inspect diffuse/specular/GI debug views if available. Compare representative dark and bright frames without hiding faults behind grading. Measure GPU passes and select a supported fallback before scaling quality.
