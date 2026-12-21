---
name: environment-design
description: Construct realistic architecture, terrain, foliage, weathered environments, scale, composition and scene dressing.
---

# Environment design

For bounds and support use `pdev.py native audit` with trusted scene in metres. See the coordinator for paths. If unavailable, measure footprints and sightlines.

Establish scale with real-world measurements and reference plans, then block spatial layout, light paths and traversal. Design hero sightlines and material transitions before detail. Use scanned or authored high-quality modular assets with coherent texel density; avoid repeating recognizable objects at fixed intervals.

Distribute detail causally: dirt collects in recesses, wear follows traffic, moisture follows drainage, vegetation responds to substrate, climate and light. Add silhouette variation and secondary dressing, not random clutter. Build foreground/midground/background hierarchy and keep gameplay readability. Terrain needs plausible slope, drainage and erosion; vegetation needs species-specific forms, translucency and appropriate motion. Validate ground contact, intersections, scale consistency and repetition from player height and cinematic views.

Optimize via instancing, occlusion, HLOD/LOD, streaming, impostors and appropriate collision. Preserve navigation and performance. Compare reference framing and walk through representative areas; inspect transition seams, pop-in, long sightlines and close surface detail.
